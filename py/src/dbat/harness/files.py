"""The damaged-file driver: every kind of file the game reads, loaded as it is and damaged in a few ways, with what
each load did recorded against Python's own reference, py/tests/reference/files (PORT_HISTORY.md §8.15).

Each kind has a sample: the fixture world's files (libs/dbat/tests/fixtures/world and accounts) or the save/load
samples (py/tests/fixtures/files). A case loads one sample, as it is or with one damage at one line:
  cut   the file ends before the line
  half  the file ends halfway through the line
  drop  the line is gone
  word  the line's first number is a word
into a fresh world, through the kind's own loader, in a directory of its own. Its record is what the loader returned
(or the LoadError it raised, or the kind of exception it crashed with), the log lines, and every field the load
changed: the world's (or a part of it), and the character's or account's it loaded into.

    python -m dbat.harness.files [--record] [ONLY]
"""

from __future__ import annotations

import io
import os
import shutil
import sys
import tempfile
from collections.abc import Callable, Iterator
from dataclasses import dataclass, fields, is_dataclass
from enum import Enum
from pathlib import Path
from typing import Any

from dbat.entities import Shop
from dbat.entities.location import Location
from dbat.harness import th
from dbat.harness.cases import Tally, fork_case, read_transcripts
from dbat.harness.telnet_link import TelnetLink
from dbat.legacy.reset_commands import ResetCommand
from dbat.vnum import room_vnum

__all__ = ["main", "run_shard"]

_ROOT = Path(__file__).resolve().parents[4]
WORLD = _ROOT / "libs/dbat/tests/fixtures/world"
ACCOUNTS = _ROOT / "libs/dbat/tests/fixtures/accounts"
SAMPLES = _ROOT / "py/tests/fixtures/files"
PINNED_TIME = 1800000000
MAX_POINTS = 40  # lines damaged per sample, at most: spread evenly, with the first and last few always


# ---- the snapshot: every field, flattened to "path = value" lines -------------------------------------------------


def _slot_names(cls: type) -> list[str]:
    names: list[str] = []
    for c in reversed(cls.__mro__):
        slots = c.__dict__.get("__slots__", ())
        names += [slots] if isinstance(slots, str) else list(slots)
    return [n for n in dict.fromkeys(names) if not n.startswith("__")]


def _flatten(x: Any, path: str, out: dict[str, str], seen: dict[int, str], depth: int = 0) -> None:
    from dbat.registry import IdList, IdTable, VnumTable
    from dbat.vnum import vnum

    if isinstance(x, Location):
        x = x.vnum
    if x is None or isinstance(x, (bool, int, float, str, bytes, vnum)):
        out[path] = repr(x)
        return
    if isinstance(x, Enum):
        out[path] = f"{type(x).__name__}.{x.name}"
        return
    if isinstance(x, type) or (callable(x) and not hasattr(x, "__slots__") and not is_dataclass(x)):
        out[path] = getattr(x, "__qualname__", type(x).__name__)
        return
    if depth > 14:
        out[path] = "(too deep)"
        return
    if id(x) in seen:
        out[path] = f"-> {seen[id(x)]}"
        return
    seen[id(x)] = path
    if isinstance(x, dict):
        if not x:
            out[path] = "{}"
        for k, v in x.items():  # pyright: ignore[reportUnknownVariableType]
            _flatten(v, f"{path}[{_key(k)}]", out, seen, depth + 1)
        return
    if isinstance(x, (list, tuple)):
        if not x:
            out[path] = "[]"
        for i, v in enumerate(x):  # type: ignore[arg-type]
            _flatten(v, f"{path}[{i}]", out, seen, depth + 1)
        return
    if isinstance(x, (set, frozenset)):
        out[path] = "{" + ", ".join(sorted(_key(v) for v in x)) + "}"  # type: ignore[union-attr]
        return
    if isinstance(x, (IdTable, VnumTable)):
        items: list[tuple[Any, Any]] = list(x.visit())  # pyright: ignore[reportUnknownMemberType, reportUnknownArgumentType]
        if not items:
            out[path] = "(empty)"
        for k, v in items:
            _flatten(v, f"{path}[{_key(k)}]", out, seen, depth + 1)
        return
    if isinstance(x, IdList):
        out[path] = f"ids {x.ids()}"
        return
    names = [f.name for f in fields(x)] if is_dataclass(x) else _slot_names(type(x))  # pyright: ignore[reportUnknownArgumentType]
    if not names:
        out[path] = repr(x) if type(x).__repr__ is not object.__repr__ else type(x).__name__
        return
    for name in names:
        if name in ("world", "room_vnums", "_places", "areas", "next_area", "structure_prototypes",
                    "vehicle_prototypes", "structures", "vehicles", "superuser_level", "changes",
                    "world_store"):  # fmt: skip
            # (a zone's rooms: told with their zones; g.at()'s, a cache; Areas, prototypes, the admin panel's level,
            # the history of changes, which the C++ hasn't, and the database a case's file was imported into)
            continue
        try:
            v = getattr(x, name)
        except AttributeError:
            continue
        if name == "command" and isinstance(x, ResetCommand):
            # recorded when the letter was a Char (a byte): its byte as .code, as the references hold it
            code = ord(v)
            out[f"{path}.command.code"] = str(code - 0xDC00 if 0xDC80 <= code <= 0xDCFF else code)
            continue
        if name == "rooms" and isinstance(x, Shop):  # recorded as in_room
            _flatten([there.vnum for there in x.rooms], f"{path}.in_room", out, seen, depth + 1)
            continue
        if isinstance(v, Location):  # recorded when it was a room's number, 0 for none in some
            none = room_vnum(0) if name in _NONE_WAS_0 else None
            out[f"{path}.{'in_room' if name == 'location' else name}"] = repr(none if v.vnum is None else v.vnum)
            continue
        _flatten(v, f"{path}.{name}", out, seen, depth + 1)


def _key(k: Any) -> str:
    from dbat.vnum import vnum

    if isinstance(k, Enum):
        return f"{type(k).__name__}.{k.name}"
    if isinstance(k, vnum):
        return str(k.value)
    return repr(k)


def snapshot(roots: dict[str, Any]) -> dict[str, str]:
    out: dict[str, str] = {}
    seen: dict[int, str] = {}
    for name, x in roots.items():
        _flatten(x, name, out, seen)
    return out


# The places whose none was room 0 when the references were recorded
_NONE_WAS_0 = ("droom", "hometown", "listenroom")

GROUP_LINES = 40  # a record with more changed fields than this is shown as their count and hash


def _record_of(path: str) -> str:
    """The record a field is in: its path up to the first index ("zones[3]"), or the whole path."""
    end = path.find("]")
    return path[: end + 1] if end != -1 else path


def after_records(after: dict[str, str]) -> set[str]:
    return {_record_of(k) for k in after}


def changes(before: dict[str, str], after: dict[str, str]) -> list[str]:
    """What the load changed: each field set, changed or gone, in the order of after (then of before); a record with
    many changed as one line, their count and an FNV-1a hash of them."""
    lines = [f"  {k} = {v}" for k, v in after.items() if before.get(k) != v]
    lines += [f"  {k} gone (was {v})" for k, v in before.items() if k not in after]
    groups: dict[str, list[str]] = {}
    for line in lines:
        groups.setdefault(_record_of(line.strip().split(" ", 1)[0]), []).append(line)
    out: list[str] = []
    present = after_records(after)
    for record, group in groups.items():
        if all(" gone (was " in line for line in group) and record not in present:
            out.append(f"  {record} gone ({len(group)} fields)")
        elif len(group) > GROUP_LINES:
            h = 0xCBF29CE484222325
            for b in "\n".join(group).encode("utf-8", "surrogateescape"):
                h = ((h ^ b) * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
            out.append(f"  {record}: {len(group)} fields, hash {h:016x}")
        else:
            out += group
    return out


# ---- the worlds a case starts from ------------------------------------------------------------------------------


def _fresh_world() -> Any:
    from dbat.dg import interpreter as dg_run
    from dbat.entities.game_world import game_world_create
    from dbat.entities.objects import init_obj_unique_hash
    from dbat.systems.config import load_default_config
    from dbat.util.rng import circle_srandom

    dg_run.stubbed = True
    g = game_world_create()
    init_obj_unique_hash(g)  # as boot_db() does
    load_default_config(g)
    circle_srandom(g, 12345)
    g.pinned_time = PINNED_TIME
    return g


def _base(kind: str) -> Any:
    """A world for a case to start from: "empty"; "zones", the fixture's zones loaded; "scripts", its zones and
    triggers; or "protos", its zones, triggers, rooms, mobs and objects, but no shops or guilds, which cases load."""
    from dbat.boot import renum_world
    from dbat.consts import BootMode
    from dbat.storage.world import boot_index

    g = _fresh_world()
    if kind == "empty":
        return g
    from dbat.util.log import set_logfile

    here = os.getcwd()
    os.chdir(WORLD)
    set_logfile(io.StringIO())
    try:
        boot_index(g, BootMode.ZON)
        if kind in ("scripts", "protos"):
            boot_index(g, BootMode.TRG)
        if kind == "protos":
            boot_index(g, BootMode.WLD)
            renum_world(g)
            boot_index(g, BootMode.MOB)
            boot_index(g, BootMode.OBJ)
    finally:
        set_logfile(sys.stderr)
        os.chdir(here)
    return g


# ---- the kinds of file -------------------------------------------------------------------------------------------


@dataclass
class case_context:
    g: Any
    path: str  # the damaged file, relative to the case's directory (its working directory)
    out: list[str]
    ch: Any = None
    account: Any = None
    d: Any = None


@dataclass(frozen=True)
class kind:
    name: str
    sample: Path  # the file as it is
    at: str  # where the loader looks for it, relative to the data directory
    base: str  # "empty", "zones", "scripts" or "protos"
    load: Callable[[case_context], object]
    roots: Callable[[case_context], dict[str, Any]]
    player: str = ""  # a player to load into (a Character named so), for the player kinds


def _reader(c: case_context) -> Any:
    from dbat.storage.files import open_text

    return open_text(c.path)


def _world_roots(*names: str) -> Callable[[case_context], dict[str, Any]]:
    return lambda c: {n: getattr(c.g, n) for n in names}


def _whole_world(c: case_context) -> dict[str, Any]:
    return {"g": c.g}


def _player_roots(c: case_context) -> dict[str, Any]:
    return {"ch": c.ch}


def _rent_roots(c: case_context) -> dict[str, Any]:
    return {"ch": c.ch, "objects": c.g.objects}


def _house_roots(c: case_context) -> dict[str, Any]:
    return {"objects": c.g.objects}


def _load_world_file(read: Callable[[Any, Any], None]) -> Callable[[case_context], object]:
    return lambda c: read(c.g, _reader(c))


def _kinds() -> list[kind]:
    from dbat.harness.file_accounts import FileAccounts
    from dbat.legacy import accounts, guilds, help, mobiles, objects, rooms, shops, triggers, zones
    from dbat.net.accounts import Account
    from dbat.storage.boards import load_board
    from dbat.storage.etc import (
        load_assemblies_file,
        load_auction,
        load_bans,
        load_config_file,
        load_disabled,
        load_house_control,
        load_invalid_names,
        load_mail,
        load_toplist,
        read_time,
    )
    from dbat.storage.houses import load_house_file
    from dbat.storage.players import (
        intro_name_file,
        load_player_file,
        locked_out_file,
        read_aliases_file,
        read_variables_file,
        sensed_file,
    )
    from dbat.storage.rent import load_rent_file
    from dbat.storage.text import load_context_help, load_levels, load_socials_file, read_page
    from dbat.storage.world import read_index
    from dbat.vnum import obj_vnum, room_vnum

    w = WORLD
    s = SAMPLES
    a = ACCOUNTS

    def config(c: case_context) -> None:
        c.g.config_info.CONFFILE = c.path
        load_config_file(c.g)

    def socials(c: case_context) -> None:
        c.g.config_info.operation.use_new_socials = True
        load_socials_file(c.g)

    def auction(c: case_context) -> object:
        objs: list[Any] = []
        for k, v in enumerate(list(c.g.object_prototypes.vnums())[:2]):
            o = c.g.read_object(v)
            o.unique_id = 1001 + k
            objs.append(o)
        for o in objs:
            load_auction(o)
        c.account = objs  # (the roots)
        return None

    def board(c: case_context) -> object:
        return load_board(c.g, obj_vnum(3099))

    def house(vnum: int) -> Callable[[case_context], object]:
        return lambda c: load_house_file(c.g, room_vnum(vnum))

    def account_file(c: case_context) -> object:
        c.account = Account()
        return FileAccounts().read_into("zorbexb", c.account)

    def customs(c: case_context) -> object:
        c.d.send("".join(f"{line}\n" for line in accounts.customs(_reader(c))))
        return th.th_sent(c.d).text

    def intros(c: case_context) -> object:
        return [intro_name_file(c.ch, word) for word in ("tallguy", "redhair", "Nobody", "nothing")]

    def lockout(c: case_context) -> object:
        return [locked_out_file(name) for name in ("Badplayer", "cheater", "Kelvarin", "")]

    def senses(c: case_context) -> object:
        from dbat.entities import Character

        found: list[int] = []
        for id_ in (7, 42, 99):
            v = Character(c.g)
            v.id = id_
            found.append(sensed_file(c.ch, v))
        return found

    return [
        kind(
            "zone",
            w / "world/zon/3.zon",
            "world/zon/3.zon",
            "empty",
            _load_world_file(zones.loads),
            _world_roots("zones"),
        ),
        kind(
            "trigger",
            w / "world/trg/3.trg",
            "world/trg/3.trg",
            "zones",
            _load_world_file(triggers.loads),
            _world_roots("trigger_prototypes"),
        ),
        kind(
            "room",
            w / "world/wld/3.wld",
            "world/wld/3.wld",
            "scripts",
            _load_world_file(rooms.loads),
            _world_roots("rooms"),
        ),
        kind(
            "room0",
            w / "world/wld/0.wld",
            "world/wld/0.wld",
            "scripts",
            _load_world_file(rooms.loads),
            _world_roots("rooms"),
        ),
        kind(
            "mob",
            w / "world/mob/3.mob",
            "world/mob/3.mob",
            "scripts",
            _load_world_file(mobiles.loads),
            _world_roots("mob_prototypes"),
        ),
        kind(
            "object",
            w / "world/obj/3.obj",
            "world/obj/3.obj",
            "scripts",
            _load_world_file(objects.loads),
            _world_roots("object_prototypes"),
        ),
        kind(
            "object0",
            w / "world/obj/0.obj",
            "world/obj/0.obj",
            "scripts",
            _load_world_file(objects.loads),
            _world_roots("object_prototypes"),
        ),
        kind(
            "shop",
            w / "world/shp/3.shp",
            "world/shp/3.shp",
            "protos",
            _load_world_file(shops.loads),
            _world_roots("shops"),
        ),
        kind(
            "guild",
            w / "world/gld/3.gld",
            "world/gld/3.gld",
            "protos",
            _load_world_file(guilds.loads),
            _world_roots("guilds"),
        ),
        kind("index", w / "world/obj/index", "world/obj/index", "empty", lambda c: read_index(c.path), lambda c: {}),
        kind("levels", w / "etc/levels", "etc/levels", "empty", lambda c: load_levels(c.g), _whole_world),
        kind("config", w / "etc/config", "etc/config", "empty", config, _world_roots("config_info")),
        kind(
            "assemblies",
            w / "etc/assemblies",
            "etc/assemblies",
            "protos",
            lambda c: load_assemblies_file(c.g),
            _world_roots("assemblies"),
        ),
        kind(
            "socials",
            w / "misc/socials.new",
            "misc/socials.new",
            "empty",
            socials,
            _world_roots("soc_mess_list", "top_of_socialt"),
        ),
        kind(
            "help",
            s / "text/help/extra.hlp",
            "text/help/extra.hlp",
            "empty",
            _load_world_file(help.loads),
            _world_roots("help_table"),
        ),
        kind(
            "context help",
            s / "text/contexthelp",
            "text/contexthelp",
            "empty",
            lambda c: load_context_help(c.g),
            _world_roots("context_help_list"),
        ),
        kind("text page", w / "text/news", "text/news", "empty", lambda c: read_page(c.path), lambda c: {}),
        kind("time", s / "etc/time", "etc/time", "empty", lambda c: read_time(c.g, 0), _whole_world),
        kind(
            "toplist",
            s / "intro/P-T/toplist.itr",
            "intro/P-T/toplist.itr",
            "empty",
            lambda c: load_toplist(c.g),
            _world_roots("topname", "toppoint", "TOPLOADED"),
        ),
        kind("bans", s / "etc/badsites", "etc/badsites", "empty", lambda c: load_bans(c.g), _world_roots("ban_list")),
        kind(
            "xnames",
            s / "misc/xnames",
            "misc/xnames",
            "empty",
            lambda c: load_invalid_names(c.g),
            _world_roots("invalid_list"),
        ),
        kind(
            "disabled",
            s / "disabled.cmds",
            "disabled.cmds",
            "empty",
            lambda c: load_disabled(c.g),
            _world_roots("disabled"),
        ),
        kind("hcontrol", s / "etc/hcontrol", "etc/hcontrol", "empty", lambda c: load_house_control(c.g), lambda c: {}),
        kind("mail", s / "etc/plrmail", "etc/plrmail", "empty", lambda c: load_mail(c.g), _world_roots("mail")),
        kind("board", s / "etc/boards/3099", "etc/boards/3099", "protos", board, lambda c: {}),
        kind("auction", s / "etc/auction", "etc/auction", "protos", auction, lambda c: {"objects": c.account}),
        kind("house", s / "house/303.house", "house/303.house", "protos", house(303), _house_roots),
        kind("house2", s / "house/310.house", "house/310.house", "protos", house(310), _house_roots),
        kind(
            "rent",
            a / "plrobjs/K-O/kelvarin.new",
            "plrobjs/K-O/kelvarin.new",
            "protos",
            lambda c: load_rent_file(c.ch),
            _rent_roots,
            player="Kelvarin",
        ),
        kind(
            "player",
            a / "plrfiles/K-O/kelvarin.plr",
            "plrfiles/K-O/kelvarin.plr",
            "empty",
            lambda c: load_player_file("kelvarin", c.ch),
            _player_roots,
            player="Kelvarin",
        ),
        kind(
            "account",
            a / "user/U-Z/zorbexb.usr",
            "user/U-Z/zorbexb.usr",
            "empty",
            account_file,
            lambda c: {"account": c.account},
        ),
        kind("customs", s / "user/U-Z/zorbexb.cus", "user/U-Z/zorbexb.cus", "empty", customs, lambda c: {}),
        kind(
            "intro",
            s / "intro/K-O/kelvarin.itr",
            "intro/K-O/kelvarin.itr",
            "empty",
            intros,
            lambda c: {},
            player="Kelvarin",
        ),
        kind("lockout", s / "intro/K-O/lockout.itr", "intro/K-O/lockout.itr", "empty", lockout, lambda c: {}),
        kind(
            "sense",
            s / "sense/K-O/kelvarin.sen",
            "sense/K-O/kelvarin.sen",
            "empty",
            senses,
            lambda c: {},
            player="Kelvarin",
        ),
        kind(
            "aliases",
            s / "plralias/K-O/kelvarin.alias",
            "plralias/K-O/kelvarin.alias",
            "empty",
            lambda c: read_aliases_file(c.ch),
            _player_roots,
            player="Kelvarin",
        ),
        kind(
            "variables",
            s / "plrvars/K-O/kelvarin.mem",
            "plrvars/K-O/kelvarin.mem",
            "empty",
            lambda c: read_variables_file(c.ch),
            _player_roots,
            player="Kelvarin",
        ),
    ]


# ---- the damage ----------------------------------------------------------------------------------------------


def _points(n: int) -> list[int]:
    """The lines to damage, of n."""
    if n <= MAX_POINTS:
        return list(range(n))
    edge = list(range(5)) + list(range(n - 5, n))
    middle = [5 + (n - 10) * i // (MAX_POINTS - 10) for i in range(MAX_POINTS - 10)]
    return sorted(set(edge + middle))


def _first_number(line: str) -> tuple[int, int] | None:
    i = 0
    while i < len(line):
        if line[i].isdigit():
            j = i
            while j < len(line) and line[j].isdigit():
                j += 1
            start = i - 1 if i > 0 and line[i - 1] == "-" else i
            return start, j
        i += 1
    return None


def damages(text: str) -> Iterator[tuple[str, str]]:
    """(name, damaged text) for each damage: the file as it is, then each damage at each chosen line."""
    yield "as is", text
    lines = text.splitlines(keepends=True)
    for i in _points(len(lines)):
        line = lines[i]
        yield f"cut {i + 1}", "".join(lines[:i])
        body = line.rstrip("\r\n")
        if len(body) > 1:
            yield f"half {i + 1}", "".join(lines[:i]) + body[: len(body) // 2]
        yield f"drop {i + 1}", "".join(lines[:i] + lines[i + 1 :])
        if (span := _first_number(line)) is not None:
            yield (
                f"word {i + 1}",
                "".join(lines[:i]) + line[: span[0]] + "x" + line[span[1] :] + "".join(lines[i + 1 :]),
            )


# ---- running a case --------------------------------------------------------------------------------------------


class _log_lines(io.StringIO):
    """The log, without the time each line starts with."""

    def __init__(self, out: list[str]) -> None:
        self.out = out

    def write(self, s: str) -> int:
        for line in s.splitlines(keepends=True):
            self.out.append("log: " + (line.split(" :: ", 1)[1] if " :: " in line else line))
        return len(s)


# The kinds kept in the database (M2c): a case's file is imported into a database of its own, as dbat.import_state
# does, and the game reads it from there
_IN_DATABASE = frozenset({"levels", "context help", "time", "toplist", "bans", "xnames", "disabled", "hcontrol",
                          "mail", "board", "auction"})  # fmt: skip
_template: Path | None = None


def _database_template() -> Path:
    """An empty database, made once (before the cases fork), for each case to copy."""
    global _template
    if _template is None:
        from dbat.database.engine import open_database
        from dbat.database.world import SqlWorld

        _template = Path(tempfile.mkdtemp(prefix="dbat-files-db.")) / "dbat.sqlite3"
        engine = open_database(str(_template))
        SqlWorld(engine).close()
        engine.dispose()
    return _template


def _imported(g: Any, work: Path) -> None:
    """The case's etc files in a database in work, as g's."""
    from dbat.database.engine import DATABASE_FILE, open_database
    from dbat.database.world import SqlWorld
    from dbat.storage.state_files import read_etc_files

    shutil.copy(_database_template(), work / DATABASE_FILE)
    g.world_store = SqlWorld(open_database(str(work / DATABASE_FILE)))
    for kind, documents in (read_etc_files(work, state=True) | read_etc_files(work, state=False)).items():
        if documents:
            g.world_store.replace(kind, documents)


def _play(k: kind, text: str, g: Any, out: list[str]) -> dict[str, str]:
    """Loads text as k's file; what it returned or raised, and its log lines, go in out. Returns the snapshot after
    it, and writes in out what changed since before it (the caller replaces that for a damaged file, with what
    differs from the file as it is)."""
    from dbat.entities import Character
    from dbat.entities.character import PlayerSpecials
    from dbat.entities.characters import clear_char
    from dbat.load_error import LoadError
    from dbat.net.session import GameSession
    from dbat.util.encoding import encode
    from dbat.util.log import set_logfile

    work = Path(tempfile.mkdtemp(prefix="dbat-files."))
    os.chdir(work)
    target = work / k.at
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(encode(text))
    if k.name in _IN_DATABASE:
        _imported(g, work)
    for bucket in ("A-E", "F-J", "K-O", "P-T", "U-Z"):  # the player directories, as a data directory has them
        for top in ("plrfiles", "plrobjs", "plralias", "plrvars", "user", "intro", "sense"):
            (work / top / bucket).mkdir(parents=True, exist_ok=True)
    set_logfile(_log_lines(out))  # pyright: ignore[reportArgumentType]
    c = case_context(g, k.at, out)
    if k.player:
        c.ch = Character(g)
        clear_char(c.ch)
        c.ch.player_specials = PlayerSpecials()
        c.ch.name = k.player
        c.ch.id = c.ch.idnum = 7
        if k.name == "player":
            from dbat.systems.player_index import create_entry

            g.top_of_p_table = -1  # an empty index, as build_player_index() leaves one with no players
            g.player_table.clear()
            create_entry(g, k.player.lower())
        if k.base == "protos":
            from dbat.dg.registry import register_character
            from dbat.harness.legacy_api import char_to_room

            register_character(c.ch)
            char_to_room(c.ch, next(iter(g.rooms.vnums())))
    c.d = GameSession(g, TelnetLink())
    before = snapshot(k.roots(c))
    result: object = None
    try:
        result = k.load(c)
        out.append("returned\n")
    except LoadError as e:
        out.append(f"load_error: {e.text()}\n")
    except SystemExit as e:
        out.append(f"exit: {e.code}\n")
    except Exception as e:  # what crashes is recorded by its kind, which survives a rewrite
        out.append(f"crash: {type(e).__name__}\n")
    set_logfile(sys.stderr)
    roots = k.roots(c)
    roots["returned"] = result
    if k.name != "customs":
        roots["sent"] = th.th_sent(c.d).text
    after = snapshot(roots)
    out.append("".join(line + "\n" for line in changes(before, after)))
    shutil.rmtree(work, ignore_errors=True)
    return after


def _as_is(k: kind, text: str, g: Any, out: list[str]) -> None:
    _play(k, text, g, out)


def _damaged(k: kind, text: str, g: Any, intact: dict[str, str], out: list[str]) -> None:
    """A damaged file: what it returned or raised, its log lines, and what differs from the file as it is."""
    mine: list[str] = []
    after = _play(k, text, g, mine)
    out += mine[:-1]  # (the last is what changed since before the load)
    out += [line + "\n" for line in changes(intact, after)]


def _intact(k: kind, g: Any) -> dict[str, str]:
    """The snapshot after loading k's file as it is, made in a process of its own (as the cases are)."""
    import json

    r, w = os.pipe()
    pid = os.fork()
    if pid == 0:
        os.close(r)
        try:
            after = _play(k, k.sample.read_bytes().decode("utf-8", "surrogateescape"), g, [])
        except BaseException:
            after = {}
        with os.fdopen(w, "w", encoding="utf-8", errors="surrogateescape") as f:
            json.dump(after, f)
        os._exit(0)
    os.close(w)
    with os.fdopen(r, encoding="utf-8", errors="surrogateescape") as f:
        data = f.read()
    os.waitpid(pid, 0)
    return json.loads(data) if data else {}


def run_shard(transcript: str, shard: int, shards: int, only: str | None) -> Tally:
    theirs = read_transcripts([transcript]) if os.path.exists(transcript) else {}
    tally = Tally()
    here = os.getcwd()
    _database_template()
    bases: dict[str, Any] = {}
    i = 0
    try:
        for k in _kinds():
            text = k.sample.read_bytes().decode("utf-8", "surrogateescape")
            intact: dict[str, str] | None = None
            for damage, damaged in damages(text):
                name = f"{k.name}: {damage}"
                i += 1
                if i % shards != shard or (only and not name.startswith(only)):
                    continue
                if k.base not in bases:
                    bases[k.base] = _base(k.base)
                g = bases[k.base]
                if damage == "as is":
                    outcome = fork_case(lambda out, k=k, text=text, g=g: _as_is(k, text, g, out))
                else:
                    if intact is None:
                        intact = _intact(k, g)
                    outcome = fork_case(
                        lambda out, k=k, damaged=damaged, g=g, intact=intact: _damaged(k, damaged, g, intact, out)
                    )
                tally.add(name, outcome, theirs.pop(name, None))
    finally:
        os.chdir(here)
        if _template is not None:
            shutil.rmtree(_template.parent, ignore_errors=True)
    if not only:
        tally.note_gone(theirs)
    return tally


def main(argv: list[str] | None = None) -> int:
    from dbat.harness.techniques import main as drive

    return drive(argv, "dbat.harness.files", run_shard)


if __name__ == "__main__":
    sys.exit(main())

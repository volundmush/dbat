"""Checking the Python's loading and saving: the fixture world booted and every file saved back, at three stops
(first-reset: at the first zone reset; boot: after the boot; r2: and every zone reset twice more), compared with
Python's own reference, py/tests/reference/statedump/STOP.txt.zst (each statedump section, each saved file):

    python -m dbat.harness.reference [STOP ...] [--real] [--record]

--record writes what ran as the new reference; --real uses the world DBAT_REAL_DATA names (a copy of the real data),
its reference beside it in DIR.reference, never committed. The C++'s (PYTHON_PORT.md §9.1, P2) can still be compared:

    python -m dbat.harness.reference REF OUT

REF is what tools/py_ref.sh made: REF/orig, the data as it was, and REF/data, after the C++ booted it, wrote
statedump.txt and saved every file back; REF/mode says where it stopped (at the first zone reset, or after the boot
and any further resets), and the port stops there too. This copies REF/orig to OUT, boots it, writes its
statedump.txt and saves the files, then compares: each section of the dump, and each saved file. Exits 0 if all of
it matches.
"""

from __future__ import annotations

import filecmp
import os
import shutil
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path

from dbat.consts import CONFIG_FILE
from dbat.db.boards import save_board
from dbat.db.db import boot_db
from dbat.db.disabled import save_disabled
from dbat.db.etc.auction import auc_save
from dbat.db.etc.bans import save_ban_list
from dbat.db.etc.config_file import load_config
from dbat.db.etc.hcontrol import House_save_control
from dbat.db.etc.mail_file import save_mail_file
from dbat.db.etc.time_file import save_mud_time
from dbat.db.etc.toplist import save_toplist, topLoad
from dbat.db.house import House_save_all
from dbat.db.objsave import Crash_crashsave, Crash_load
from dbat.db.players.aliases import read_aliases, write_aliases
from dbat.db.players.index import save_player_index
from dbat.db.players.pfile import load_char, save_char
from dbat.db.players.script_vars import read_saved_vars, save_char_vars
from dbat.db.text.help import save_help
from dbat.db.text.socials import save_socials
from dbat.db.world.guilds import save_guilds
from dbat.db.world.mobiles import save_mobiles
from dbat.db.world.objects import save_objects
from dbat.db.world.rooms import save_rooms
from dbat.db.world.shops import save_shops
from dbat.db.world.triggers import save_triggers
from dbat.db.world.zones import save_zone
from dbat.dg import interpreter as dg_run
from dbat.entities import Character
from dbat.entities.assemblies import assemblySaveAssemblies
from dbat.entities.characters import clear_char
from dbat.entities.game_world import game_world_create
from dbat.harness import cases as cases_module
from dbat.harness.cases import REFERENCE, Outcome, Tally, read_transcripts, write_transcript
from dbat.harness.statedump import section_of, state_dump
from dbat.io.files import read_text
from dbat.net.accounts import save_account, userLoad
from dbat.olc.cedit import save_config
from dbat.structs import GameWorld, descriptor_data, player_special_data
from dbat.util.log import set_logfile
from dbat.util.rng import circle_srandom
from dbat.vnum import trig_vnum

__all__ = ["main", "run"]

PINNED_TIME = 1800000000  # the clock, from the boot on, as tools/py_ref.sh and tools/roundtrip.cpp pin it

# The saved trees of players' files, compared file by file both ways (a file one side deleted counts), by directory
# and suffix, searched under the directory's buckets
SAVED_TREES = [
    ("plrfiles", ".plr"),
    ("plrvars", ".mem"),
    ("plralias", ".alias"),
    ("user", ".usr"),
    ("etc/boards", ""),
    ("plrobjs", ".new"),
    ("plrobjs", ".bak"),
    ("house", ".house"),
    ("house", ".bak"),
]

# The saved files the port writes so far, by directory and suffix
SAVED = [
    ("world/zon", ".zon"),
    ("world/zon", "index"),
    ("world/mob", ".mob"),
    ("world/mob", "index"),
    ("world/obj", ".obj"),
    ("world/obj", "index"),
    ("world/shp", ".shp"),
    ("world/shp", "index"),
    ("world/gld", ".gld"),
    ("world/gld", "index"),
    ("world/trg", ".trg"),
    ("world/trg", "index"),
    ("world/wld", ".wld"),
    ("world/wld", "index"),
    ("etc", "config"),
    ("etc", "plrmail"),
    ("etc", "hcontrol"),
    ("etc", "hcontrol.bak"),
    ("etc", "time"),
    ("etc", "auction"),
    ("etc", "assemblies"),
    ("plrfiles", "index"),
    ("etc", "badsites"),
    (".", "disabled.cmds"),
    ("text/help", ".hlp"),
    ("misc", "socials.new"),
    ("intro/P-T", "toplist.itr"),
]


# What the port doesn't load yet shows in what it does: until a step is ported, its effects are masked on both sides
# of the comparison, and the report says so. Each is (the step, what it changes, the masking). None are left.
PENDING: dict[str, tuple[str, str, Callable[..., object]]] = {}


def roundtrip(g: GameWorld) -> None:
    """Saves what tools/roundtrip.cpp saves, as far as the savers are ported, in its order."""
    for i in range(g.top_of_p_table + 1):  # every player, with their script variables and aliases
        pc = Character(g)
        clear_char(pc)
        pc.player_specials = player_special_data()
        pos = load_char(g.player_table[i].name, pc)
        if pos < 0:
            continue
        pc.pfilepos = pos  # save_char() skips characters without a player-file position
        save_char(pc)
        read_saved_vars(pc)
        save_char_vars(pc)
        read_aliases(pc)
        write_aliases(pc)
        if Crash_load(pc) >= 0:  # and what they carry, in a file of its own
            Crash_crashsave(pc)
    for _, _, names in os.walk("user"):  # every account, by its file's name
        for name in names:
            if name.endswith(".usr"):
                d = descriptor_data(g)
                userLoad(d, name.removesuffix(".usr"))
                save_account(d)
    for z in g.zones.all():
        save_mobiles(g, z)
        save_objects(g, z)
        save_rooms(g, z)
        save_shops(g, z)
        save_guilds(g, z)
        if g.trigger_prototypes.vnums_in(trig_vnum(z.bot), trig_vnum(z.top)):  # as on disk: no file for a zone without
            save_triggers(z)
        save_zone(g, z)
    save_config(g, None)
    save_mud_time(g, g.time_info)
    auc_save(g)
    assemblySaveAssemblies(g)
    save_player_index(g)
    for b in g.bboards:
        save_board(g, b)
    House_save_all(g)
    House_save_control(g)
    save_mail_file(g)
    save_ban_list(g)
    save_disabled(g)
    save_help(g)
    save_socials(g)
    topLoad(g)  # (the server loads it, not the boot)
    save_toplist(g)


def _mode(ref: Path) -> tuple[str, int]:
    """Where tools/py_ref.sh stopped the C++ (its REF/mode file): "first-reset" (P2) or "boot", and how many times
    every zone was reset again after the boot. A reference from before the file existed stopped at the first reset."""
    try:
        words = read_text(ref / "mode").split()
    except FileNotFoundError:
        return "first-reset", 0
    return words[0], int(words[1])


def reset_every_zone(g: GameWorld, n: int) -> None:
    """tools/statedump.cpp's reset_every_zone(): every zone reset, in order, n times over."""
    for _ in range(n):
        for z in g.zones.all():
            z.reset()


def _boot_and_save(world: Path, out: Path, mode: str, resets: int) -> list[str]:
    """Copies world to out, boots it there (stopping at the first reset, or after the boot and `resets` more rounds),
    writes statedump.txt and saves every file back: the dump's sections."""
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(world, out, symlinks=True)
    here = os.getcwd()
    os.chdir(out)
    try:
        with open("boot.log", "w", encoding="utf-8") as log:
            set_logfile(log)
            dg_run.stubbed = True  # tools/py_ref.sh patches the C++'s run_trigger() to return 1
            g = game_world_create()
            g.config_info.CONFFILE = CONFIG_FILE  # main(): the config, before the boot
            load_config(g)
            circle_srandom(g, 12345)  # as tools/py_ref.sh pins them, when boot_db() starts
            g.pinned_time = PINNED_TIME
            boot_db(g, stop_at_first_reset=mode == "first-reset")
            if resets:
                reset_every_zone(g, resets)
            sections = state_dump(g, "statedump.txt")
            roundtrip(g)
    finally:
        set_logfile(sys.stderr)
        os.chdir(here)
    return sections


# Python's own references: where each stops, as tools/py_ref.sh's modes
STOPS = {"first-reset": ("first-reset", 0), "boot": ("boot", 0), "r2": ("boot", 2)}
FIXTURE = Path(__file__).resolve().parents[4] / "libs/dbat/tests/fixtures/world"


def snapshot(world: Path, out: Path, stop: str) -> list[tuple[str, int, str]]:
    """The cases of a reference: each section of the statedump, then each saved file, whole."""
    mode, resets = STOPS[stop]
    sections = _boot_and_save(world, out, mode, resets)
    dump = section_of((out / "statedump.txt").read_bytes().decode("latin-1"))  # its bytes as they are, as the files
    found: list[tuple[str, int, str]] = [(f"statedump {name}", 0, "".join(dump[name])) for name in sections]
    files: list[str] = []
    for directory, suffix in SAVED:
        if (out / directory).is_dir():
            files += [f"{directory}/{n}" for n in sorted(os.listdir(out / directory)) if n.endswith(suffix)]
    for directory, suffix in SAVED_TREES:
        files += [f"{directory}/{n}" for n in sorted(_tree(out / directory, suffix))]
    found += [(f"saved {name}", 0, (out / name).read_bytes().decode("latin-1")) for name in files]
    return found


def reference_path(stop: str, real: bool) -> Path:
    """Where a stop's reference is: py/tests/reference/statedump for the fixture; for the real data (DBAT_REAL_DATA,
    a copy of it), beside that copy, never committed."""
    if real:
        data = os.environ.get("DBAT_REAL_DATA")
        if not data:
            raise SystemExit("--real needs DBAT_REAL_DATA: a copy of the real data")
        return Path(data + ".reference") / f"statedump-{stop}.txt.zst"
    return REFERENCE / "statedump" / f"{stop}.txt.zst"


def check(stop: str, real: bool, out: Path, record: bool = False) -> tuple[list[str], bool]:
    """A stop's snapshot compared with its reference (and, with record, written as the new one)."""
    world = Path(os.environ["DBAT_REAL_DATA"]) if real else FIXTURE
    path = reference_path(stop, real)
    theirs = read_transcripts([path]) if path.exists() else {}
    cases_module.recording = record
    tally = Tally()
    for what, code, text in snapshot(world, out, stop):
        tally.add(what, Outcome("ok", code, text), theirs.pop(what, None))
    tally.note_gone(theirs)
    if record:
        write_transcript(path, tally.record or [])
    return [f"{stop}: {line}" for line in tally.summary()], tally.ok()


def run(ref: Path, out: Path) -> tuple[list[str], bool]:
    """Boots and saves a copy of ref/orig in out; a report of what matches the C++'s, and whether all of it does."""
    mode, resets = _mode(ref)
    sections = _boot_and_save(ref / "orig", out, mode, resets)

    report: list[str] = []
    ok = True
    theirs = section_of(read_text(ref / "data/statedump.txt"))
    ours = section_of(read_text(out / "statedump.txt"))
    for name in sections:
        pending = PENDING.get(f"statedump {name}")
        if pending is not None and theirs[name] != ours[name]:
            theirs[name], ours[name] = pending[2](theirs[name]), pending[2](ours[name])  # type: ignore[operator]
            report.append(f"statedump {name}: masked until {pending[0]}: {pending[1]}")
        if theirs[name] != ours[name]:
            ok = False
            first = next(
                (i for i, (a, b) in enumerate(zip(theirs[name], ours[name], strict=False)) if a != b),
                min(len(theirs[name]), len(ours[name])),
            )
            report.append(
                f"statedump {name}: differs at its line {first + 1} ({len(theirs[name])} lines, ours {len(ours[name])})"
            )
            report.append(f"  C++:    {theirs[name][first] if first < len(theirs[name]) else '(none)'!r}")
            report.append(f"  Python: {ours[name][first] if first < len(ours[name]) else '(none)'!r}")
        else:
            report.append(f"statedump {name}: same ({len(ours[name])} lines)")
    for directory, suffix in SAVED:
        names = sorted(n for n in os.listdir(ref / "data" / directory) if n.endswith(suffix))
        differ = [n for n in names if not filecmp.cmp(ref / "data" / directory / n, out / directory / n, shallow=False)]
        pending = PENDING.get(directory)
        if pending is not None and differ:
            mask = pending[2]
            report.append(f"{directory}: masked until {pending[0]}: {pending[1]}")
            differ = [
                n
                for n in differ
                if mask(read_text(ref / "data" / directory / n)) != mask(read_text(out / directory / n))  # type: ignore[operator]
            ]
        ok = ok and not differ
        report.append(f"{directory}/*{suffix}: {len(names) - len(differ)} of {len(names)} the same")
        report += [f"  differs: {directory}/{n}" for n in differ[:20]]
    for directory, suffix in SAVED_TREES:
        theirs_files = _tree(ref / "data" / directory, suffix)
        ours_files = _tree(out / directory, suffix)
        only_theirs = sorted(theirs_files - ours_files)
        only_ours = sorted(ours_files - theirs_files)
        differ = [
            n
            for n in sorted(theirs_files & ours_files)
            if not filecmp.cmp(ref / "data" / directory / n, out / directory / n, shallow=False)
        ]
        ok = ok and not (only_theirs or only_ours or differ)
        same = len(theirs_files & ours_files) - len(differ)
        report.append(f"{directory}/**/*{suffix}: {same} of {len(theirs_files)} the same")
        report += [f"  only the C++'s: {directory}/{n}" for n in only_theirs[:10]]
        report += [f"  only ours: {directory}/{n}" for n in only_ours[:10]]
        report += [f"  differs: {directory}/{n}" for n in differ[:20]]
    return report, ok


def _tree(root: Path, suffix: str) -> set[str]:
    """The files under root ending in suffix, by their paths under it."""
    if not root.is_dir():
        return set()
    return {str(p.relative_to(root)) for p in root.rglob(f"*{suffix}") if p.is_file()}


def main() -> int:
    args = sys.argv[1:]
    record = "--record" in args
    real = "--real" in args
    rest = [a for a in args if a not in ("--record", "--real")]
    if all(a in STOPS for a in rest):  # Python's own references
        ok = True
        with tempfile.TemporaryDirectory(prefix="dbat-statedump.") as temp:
            for stop in rest or list(STOPS):
                report, good = check(stop, real, Path(temp) / "data", record)
                print("\n".join(report))
                ok = ok and good
        return 0 if ok or record else 1
    if len(rest) != 2 or record or real:
        print(__doc__, file=sys.stderr)
        return 2
    report, ok = run(Path(rest[0]).resolve(), Path(rest[1]).resolve())
    print("\n".join(report))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

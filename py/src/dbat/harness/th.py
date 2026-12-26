"""The test harness, as libs/dbat/tests/harness.cpp: a whole game run inside a test, with no sockets, on a copy of a
world in a temp directory. The names are the C++'s (th_boot_at(), th_player(), th_type() and the rest), so that the
drivers built on it (dbat.harness.scripts) read as the C++ ones do."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import TextIO, cast

from dbat.boot import boot_db
from dbat.consts import (
    CONFIG_FILE,
    MAP_COLS,
    MAP_ROWS,
    MAX_INPUT_LENGTH,
    MOB_FILES,
    NEW_OBJ_FILES,
    PLR_FILE,
    ZONE_FILES,
    AdminLevel,
    ConnectionState,
)
from dbat.convert_content import convert_content
from dbat.convert_world import convert_world
from dbat.entities import Character
from dbat.entities.character import PlayerSpecials
from dbat.entities.characters import clear_char
from dbat.entities.game_world import game_world_create
from dbat.harness.file_accounts import FileAccounts
from dbat.harness.legacy_api import player_path
from dbat.harness.telnet_link import OutputBuffer, TelnetLink
from dbat.harness.transport import Transport
from dbat.loop.game_loop import GameLoop
from dbat.net.link import Link
from dbat.net.login import enter_player_game
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.storage.etc import load_config, load_toplist
from dbat.storage.files import read as read_text
from dbat.storage.players import save_index, save_player
from dbat.structs import GameWorld
from dbat.systems.class_ import birth_age, do_start
from dbat.systems.player_index import create_entry
from dbat.systems.rent import save_belongings
from dbat.util.log import set_logfile
from dbat.vnum import room_vnum
lazy from dbat.database.engine import DATABASE_FILE, open_database  # lazy: SQLAlchemy
lazy from dbat.database.world import SqlWorld
lazy from dbat.import_state import import_state
lazy from dbat.import_world import import_world
lazy from dbat.net.session import GameSession
lazy from dbat.storage.state_files import write_state_files
lazy from dbat.storage.world_files import write_world_files

__all__ = [
    "FIXTURE",
    "th_before_boot",
    "th_boot_at",
    "th_connect",
    "th_convert_world",
    "th_existing_player",
    "th_file_text",
    "th_files_here",
    "th_flush_log",
    "th_import_world",
    "th_mask_script_context",
    "th_output",
    "th_player",
    "th_player_as",
    "th_pulses",
    "th_reopen_world",
    "th_send",
    "th_sent",
    "th_shutdown",
    "th_start_again",
    "th_state_files",
    "th_stop",
    "th_store",
    "th_take_output",
    "th_telnet",
    "th_type",
    "th_type_at",
    "th_use_world",
    "th_world_files",
    "th_write_case_record",
    "th_write_surface_map",
]

FIXTURE = Path(__file__).resolve().parents[4] / "libs/dbat/tests/fixtures/world"
MAP_ROOM = room_vnum(300)

_world_source: Path | None = None
_before_boot: Callable[[], None] | None = None
_temp_dir: str | None = None
_logfile = None


def th_use_world(directory: str | Path | None) -> None:
    """Where th_boot_at() copies its world from, instead of the fixture (None for the fixture again). The directory is
    only ever read."""
    global _world_source
    _world_source = Path(directory) if directory is not None else None


def th_before_boot(hook: Callable[[], None]) -> None:
    """Called once by the next boot, after copying the world and before reading any of it."""
    global _before_boot
    _before_boot = hook


def th_write_surface_map() -> None:
    """The real one is 240KB of real rooms, so write one that's all the same room."""
    with open("surface.map", "w", encoding="utf-8") as fl:
        for _ in range(MAP_ROWS + 1):
            fl.write("".join(f"{MAP_ROOM} " for _ in range(MAP_COLS + 1)) + "\n")


def _read_surface_map(g: GameWorld) -> None:
    """As GameServer.boot() does."""
    try:
        words = read_text("surface.map").split()
    except OSError:
        words = []
    at = 0
    for row in range(MAP_ROWS + 1):
        for col in range(MAP_COLS + 1):
            v = None
            if at < len(words):
                n = int(words[at])
                at += 1
                if g.room(room_vnum(n)) is not None:
                    v = room_vnum(n)
            g.mapnums[row][col] = v


def th_convert_world() -> None:
    """The world in the current directory made into the JSON the game loads, if it's still in the old files, as the
    fixture is (the C++ tests read that too): its zones and rooms, then its mobs, objects, shops, guilds and
    triggers."""
    if not os.path.isdir(ZONE_FILES):
        convert_world(Path())
    if not os.path.isdir(MOB_FILES):
        convert_content(Path())


def th_import_world() -> None:
    """The world's files in the current directory put in its database, as dbat.import_world does: the game boots
    from that. Then written out again, as the drivers compare them after a save (help and the assemblies, written by
    the game, aren't quite as the fixture has them). Its players too, as dbat.import_state puts them in."""
    import_world(Path())
    engine = open_database(DATABASE_FILE)
    try:
        FileAccounts(engine).keep_rows()  # (the players are their accounts')
    finally:
        engine.dispose()
    import_state(Path())
    th_files_here()


def th_files_here() -> None:
    """The world and the players in the current directory's database written out as their files (a stopped game's,
    whose last saves came as its connections closed)."""
    store = SqlWorld(open_database(DATABASE_FILE))
    try:
        write_world_files(store, Path())
        write_state_files(store, Path())
    finally:
        store.close()


def th_store(g: GameWorld) -> GameWorld:
    """A game made by hand given the database in the current directory (made if there's none) for its world."""
    g.world_store = SqlWorld(open_database(DATABASE_FILE))
    return g


def th_world_files(g: GameWorld) -> None:
    """The world in the game's database written out as its JSON files, in the current directory, as dbat.export does:
    what the comparisons of saved files look at (the game itself writes no world files); and its players' files, as
    the game wrote them before M2."""
    write_world_files(g.world_store, Path())
    write_state_files(g.world_store, Path())


def th_state_files(g: GameWorld) -> None:
    """The players in the game's database written out as their files, in the current directory, as dbat.export does
    (th_world_files() does too, with the world)."""
    write_state_files(g.world_store, Path())


def th_reopen_world(g: GameWorld) -> None:
    """The game's database, in a forked case that has copied the world to a directory of its own: the one there, the
    parent's connections left to it."""
    g.world_store.close(forked=True)
    engine = open_database(DATABASE_FILE)
    if isinstance(g.accounts, FileAccounts):
        g.accounts.keep_rows_in(engine)  # (the accounts' rows in this one too, for its players)
    g.world_store = SqlWorld(engine)


def th_boot_at(when: int) -> GameWorld:
    """Copies the world to a temp directory, enters it, and boots a game there, with the clock pinned to when."""
    global _temp_dir, _before_boot, _logfile
    _temp_dir = tempfile.mkdtemp(prefix="dbat-test.")
    # in a directory called data, as the C++ needs it to be (it opens ../data/surface.map; Python opens surface.map)
    data_dir = os.path.join(_temp_dir, "data")
    os.mkdir(data_dir)
    if _world_source is not None:
        # these two are large, and the game doesn't read them
        subprocess.run(
            f"tar -C '{_world_source}' --exclude=./assets.sqlite3 --exclude=./state -cf - . "
            f"| tar -C '{data_dir}' -xf -",
            shell=True,
            check=True,
        )
    else:
        shutil.copytree(FIXTURE, data_dir, dirs_exist_ok=True, symlinks=True)
    os.chdir(data_dir)
    if _world_source is None:
        th_write_surface_map()
    th_convert_world()
    if _before_boot is not None:
        _before_boot()
        _before_boot = None
    th_import_world()
    return _boot_here(when, "w")


def _boot_here(when: int, log_mode: str) -> GameWorld:
    """Boots from the current directory."""
    global _logfile
    log = cast(TextIO, open("test.log", log_mode, encoding="utf-8", errors="surrogateescape"))  # noqa: SIM115 (open while the game is)
    _logfile = log
    set_logfile(log)
    g = game_world_create()
    engine = open_database(DATABASE_FILE)
    g.accounts = FileAccounts(engine)
    g.world_store = SqlWorld(engine)
    g.pinned_time = when
    g.config_info.CONFFILE = CONFIG_FILE
    load_config(g)
    g.no_rent_check = 1
    g.scheduler.clear()
    boot_db(g)
    load_toplist(g)
    _read_surface_map(g)
    th_state_files(g)  # (what the boot saved, the house control file and the mail, as their files once wrote it)
    return g


def th_stop(g: GameWorld) -> None:
    """The game freed, as a shutdown frees it: its connections closed (the log closed too)."""
    from dbat.net.connection import close_all

    close_all(g)
    g.world_store.close()
    if _logfile is not None:
        set_logfile(sys.stderr)
        _logfile.close()


def th_start_again(when: int) -> GameWorld:
    """A new game booted from what the last one left in the current directory, its log carried on."""
    return _boot_here(when, "a")


def th_shutdown(g: GameWorld) -> None:
    """Removes the temp directory (the game itself goes with the process)."""
    if _logfile is not None:
        set_logfile(sys.stderr)
        _logfile.close()
    os.chdir("/")
    if _temp_dir is not None and not os.environ.get("TH_KEEP"):
        shutil.rmtree(_temp_dir, ignore_errors=True)


def _new_test_descriptor(g: GameWorld) -> GameSession:
    d = g.accept(TelnetLink(), "test")
    d.state = ConnectionState.PLAYING  # as it was made: the caller puts the player in the game
    d.account.user = d.account.password = d.account.email = "Test"
    d.account.slots = ["Empty"] * len(d.account.slots)
    d.account.customfile = True
    return d


def th_player(
    g: GameWorld, name: str, admlevel: AdminLevel, before_entering: Callable[[Character], None] | None = None
) -> Character:
    """Logs a new player in, the way character creation and the menus do; before_entering is run once they are saved,
    before they enter the game (what is theirs in the database can be put there then)."""
    return th_player_as(g, name, admlevel, Race.HUMAN, Sensei.ROSHI, before_entering)


def th_player_as(
    g: GameWorld,
    name: str,
    admlevel: AdminLevel,
    race: Race,
    sensei: Sensei,
    before_entering: Callable[[Character], None] | None = None,
) -> Character:
    d = _new_test_descriptor(g)
    ch = Character(g)
    clear_char(ch)
    ch.player_specials = PlayerSpecials()
    ch.desc = d
    d.character = ch
    ch.name = name
    ch.race = race
    ch.sensei = sensei
    ch.pfilepos = create_entry(g, ch.name)
    ch.init_new_player()
    ch.time.birth = g.now() - birth_age(ch)  # what the first load would do anyway
    save_player(ch)
    save_index(g)
    if before_entering is not None:
        before_entering(ch)

    enter_player_game(d)
    d.state = ConnectionState.PLAYING
    if ch.total_level() == 0:
        do_start(ch)
    ch.set_admin_level(admlevel)
    th_take_output(ch)
    return ch


def th_type(ch: Character, line: str) -> None:
    """Queues a line of input for ch and runs it, as if it had just been typed."""
    g = ch.world
    d = ch.desc
    assert d is not None
    d.commands.put(line[: MAX_INPUT_LENGTH - 1], False)  # process_input() never lets a longer line through
    if d.character is not None:
        d.character.wait = 0
    GameLoop(g).run_commands()


def th_connect(g: GameWorld, link: Callable[[Transport], Link] = TelnetLink) -> tuple[GameSession | None, int]:
    """A new connection over a socket pair: the game's end is a connection like any other (from 127.0.0.1), with the
    link that link makes of its transport, and the client's end is returned with it. A connection the game refuses is
    (None, -1), its end closed."""
    import socket

    from dbat.harness.transport import SocketTransport
    from dbat.net.connection import admit

    ours, theirs = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)
    ours.setblocking(False)
    theirs.setblocking(False)
    game_fd, peer = ours.detach(), theirs.detach()
    d = admit(g, link(SocketTransport(game_fd)), "127.0.0.1")
    if d is not None:
        return d, peer
    os.close(peer)
    return None, -1


def th_send(d: GameSession, peer: int, data: bytes) -> bool:
    """The client sends data, and the game reads it and runs what it can: False if the game closed the connection."""
    g = d.world
    from dbat.net.link import ReadResult

    try:
        os.write(peer, data)
    except OSError:
        return True  # the client's buffer is full: as far as the game knows, nothing was sent
    if d.read() is ReadResult.LOST:
        d.close()
        return False
    if d.character is not None:
        d.character.wait = 0
    GameLoop(g).run_commands()
    return True


def th_pulses(g: GameWorld, n: int) -> None:
    """n pulses of the game: each a pass's commands waiting, its end, and the heartbeat."""
    loop = GameLoop(g)
    for _ in range(n):
        loop.run_commands()
        loop.finish_sessions()
        loop.pulses(1)


def th_mask_script_context(text: str) -> str:
    """A script error's context ("[trig #...]") as " [trig ...]": each engine writes it its own way, so comparisons
    between builds leave it out."""
    mark, masked = " [trig #", " [trig ...]"
    out: list[str] = []
    at = 0
    while True:
        found = text.find(mark, at)
        if found == -1:
            out.append(text[at:])
            return "".join(out)
        line_end = text.find("\n", found)
        if line_end == -1:
            line_end = len(text)
        if line_end > found and text[line_end - 1] == "\r":
            line_end -= 1
        # a builder's copy is wrapped in "[ ... ]", which stays
        wrapper = text[:line_end].rfind(" ]")
        end = wrapper if wrapper != -1 and wrapper > found else line_end
        out.append(text[at:found])
        out.append(masked)
        at = end


def th_telnet(d: GameSession) -> TelnetLink:
    """d's link, which is telnet's, as all the harness's are"""
    assert isinstance(d.link, TelnetLink)
    return d.link


def th_sent(d: GameSession) -> OutputBuffer:
    """What d is yet to be sent"""
    return th_telnet(d).output


def th_output(ch: Character) -> str:
    """What ch has been sent since it was last taken, its script errors' context masked."""
    assert ch.desc is not None
    output = th_sent(ch.desc)
    if " [trig #" in output.text:
        output.text = th_mask_script_context(output.text)
    return output.text


def th_take_output(ch: Character) -> None:
    assert ch.desc is not None
    th_sent(ch.desc).reset(ch.desc.world)


def th_file_text(path: str) -> str:
    """The whole of a file, or nothing if it can't be read."""
    try:
        return read_text(path)
    except OSError:
        return ""


def _saved_text(text: str, full: bool) -> str:
    """text, or unless full only a hash of it."""
    if full:
        return text
    from dbat.util.encoding import encode

    data = encode(text)
    h = 14695981039346656037
    for c in data:
        h = ((h ^ c) * 1099511628211) & 0xFFFFFFFFFFFFFFFF
    return f"{len(data)} bytes, hash {h:x}\n"


def th_write_case_record(g: GameWorld, chars: list[Character], full: bool) -> str:
    """For a transcript of cases: the generator's state, what each of chars was sent, the files each saves (as a hash
    of each unless full), and who and what is in the fixture's rooms."""
    out = [f"rng {g.rng_seed}\n"]
    for ch in chars:
        out.append(f"== {ch.display_name()} sees:\n{th_output(ch)}\n")
        save_belongings(ch)
        save_player(ch)
        th_state_files(g)
        path = player_path(PLR_FILE, ch.display_name())
        if path is not None:
            out.append(f"== {ch.display_name()} saved: {_saved_text(th_file_text(path), full)}")
        path = player_path(NEW_OBJ_FILES, ch.display_name())
        if path is not None:
            out.append(f"== {ch.display_name()} carries: {_saved_text(th_file_text(path), full)}")
    for n in range(300, 400):
        v = room_vnum(n)
        r = g.room(v)
        if r is None:
            continue
        line = ""
        for id_ in r.people.ids():
            who = g.characters.find(id_)
            if who is None:
                continue
            fighting = who.fighting
            line += (
                f" {who.display_name()}({who.current_power_level()}/{who.current_ki()}/{who.current_stamina()} pos "
                f"{who.position.id}{' fighting ' if fighting is not None else ''}"
                f"{fighting.display_name() if fighting is not None else ''})"
            )
        for id_ in r.contents.ids():
            obj = g.objects.find(id_)
            if obj is not None:
                line += f" #{obj.item_number.value if obj.item_number is not None else -1}"
        if line:
            out.append(f"== room {v}:{line}\n")
    return "".join(out)


def th_flush_log() -> None:
    if _logfile is not None:
        _logfile.flush()


def th_existing_player(g: GameWorld, name: str) -> Character | None:
    """Logs in a copy of a player with a save file; None (the connection closed) if it can't be loaded."""
    from dbat.storage.players import load_player

    d = _new_test_descriptor(g)
    ch = Character(g)
    clear_char(ch)
    ch.player_specials = PlayerSpecials()
    ch.desc = d
    d.character = ch
    if load_player(name, ch) < 0:
        d.close()
        return None
    enter_player_game(d)
    d.state = ConnectionState.PLAYING
    th_take_output(ch)
    return ch


def th_type_at(d: GameSession, line: str) -> None:
    """Queues a line of input on d and runs it, as if it had just been typed."""
    g = d.world
    d.commands.put(line[: MAX_INPUT_LENGTH - 1], False)  # process_input() never lets a longer line through
    if d.character is not None:
        d.character.wait = 0
    GameLoop(g).run_commands()

"""The test harness, as libs/dbat/tests/harness.cpp: a whole game run inside a test, with no sockets, on a copy of a
world in a temp directory. The names are the C++'s (th_boot_at(), th_player(), th_type() and the rest), so that the
drivers built on it (dbat.harness.scripts) read as the C++ ones do."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import TextIO, cast

from dbat.consts import (
    CON_PLAYING,
    CONFIG_FILE,
    MAP_COLS,
    MAP_ROWS,
    MAX_INPUT_LENGTH,
    NEW_OBJ_FILES,
    PLR_FILE,
)
from dbat.db.db import boot_db
from dbat.db.etc.config_file import load_config
from dbat.db.etc.toplist import topLoad
from dbat.db.fileop import player_path
from dbat.db.objsave import Crash_crashsave
from dbat.db.players.index import create_entry, save_player_index
from dbat.db.players.pfile import save_char
from dbat.dg.dg_event import event_init
from dbat.entities import Character
from dbat.entities.accessors import char_get_fighting
from dbat.entities.character_utils import admin_set, char_get_level, char_get_name, getCurKI, getCurPL, getCurST
from dbat.entities.characters import clear_char, init_char
from dbat.entities.game_world import game_now, game_world_create
from dbat.entities.room_utils import room_of
from dbat.io.files import read_text
from dbat.net.connection import add_descriptor, desc_discard_output, desc_output, desc_rewrite_output
from dbat.net.game_loop import game_process_commands
from dbat.net.input import write_to_q
from dbat.net.nanny import enter_player_game
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.structs import GameWorld, descriptor_data, player_special_data
from dbat.systems.class_ import birth_age, do_start
from dbat.util.formatting import str_format
from dbat.util.log import set_logfile
from dbat.vnum import room_vnum

__all__ = [
    "FIXTURE",
    "th_before_boot",
    "th_boot_at",
    "th_connect",
    "th_existing_player",
    "th_file_text",
    "th_flush_log",
    "th_mask_script_context",
    "th_output",
    "th_player",
    "th_player_as",
    "th_pulses",
    "th_send",
    "th_shutdown",
    "th_start_again",
    "th_stop",
    "th_take_output",
    "th_type",
    "th_type_at",
    "th_use_world",
    "th_write_case_record",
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


def _write_surface_map() -> None:
    """The real one is 240KB of real rooms, so write one that's all the same room."""
    with open("surface.map", "w", encoding="utf-8") as fl:
        for _ in range(MAP_ROWS + 1):
            fl.write("".join(str_format("{:d} ", MAP_ROOM) for _ in range(MAP_COLS + 1)) + "\n")


def _read_surface_map(g: GameWorld) -> None:
    """As init_game() does."""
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
                if room_of(g, room_vnum(n)) is not None:
                    v = room_vnum(n)
            g.mapnums[row][col] = v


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
        _write_surface_map()
    if _before_boot is not None:
        _before_boot()
        _before_boot = None

    return _boot_here(when, "w")


def _boot_here(when: int, log_mode: str) -> GameWorld:
    """Boots from the current directory."""
    global _logfile
    log = cast(TextIO, open("test.log", log_mode, encoding="utf-8", errors="surrogateescape"))  # noqa: SIM115 (open while the game is)
    _logfile = log
    set_logfile(log)
    g = game_world_create()
    g.pinned_time = when
    g.config_info.CONFFILE = CONFIG_FILE
    load_config(g)
    g.no_rent_check = 1
    event_init(g)
    boot_db(g)
    topLoad(g)
    _read_surface_map(g)
    return g


def th_stop(g: GameWorld) -> None:
    """The game freed, as a shutdown frees it: its connections closed (the log closed too)."""
    from dbat.net.connection import close_all_sockets

    close_all_sockets(g)
    if _logfile is not None:
        _logfile.close()


def th_start_again(when: int) -> GameWorld:
    """A new game booted from what the last one left in the current directory, its log carried on."""
    return _boot_here(when, "a")


def th_shutdown(g: GameWorld) -> None:
    """Removes the temp directory (the game itself goes with the process)."""
    if _logfile is not None:
        _logfile.close()
    os.chdir("/")
    if _temp_dir is not None and not os.environ.get("TH_KEEP"):
        shutil.rmtree(_temp_dir, ignore_errors=True)


def _new_test_descriptor(g: GameWorld) -> descriptor_data:
    d = add_descriptor(g, None, "test")
    d.connected = CON_PLAYING  # as it was made: the caller puts the player in the game
    d.acct.user = d.acct.pass_ = d.acct.email = "Test"
    d.acct.slots = ["Empty"] * len(d.acct.slots)
    d.acct.customfile = True
    return d


def th_player(g: GameWorld, name: str, admlevel: int) -> Character:
    """Logs a new player in, the way character creation and the menus do."""
    return th_player_as(g, name, admlevel, Race.HUMAN, Sensei.ROSHI)


def th_player_as(g: GameWorld, name: str, admlevel: int, race: Race, sensei: Sensei) -> Character:
    d = _new_test_descriptor(g)
    ch = Character(g)
    clear_char(ch)
    ch.player_specials = player_special_data()
    ch.desc = d
    d.character = ch
    ch.name = name
    ch.race = race
    ch.sensei = sensei
    ch.pfilepos = create_entry(g, ch.name)
    init_char(g, ch)
    ch.time.birth = game_now(g) - birth_age(g, ch)  # what the first load would do anyway
    save_char(g, ch)
    save_player_index(g)

    enter_player_game(g, d)
    d.connected = CON_PLAYING
    if char_get_level(ch) == 0:
        do_start(g, ch)
    admin_set(g, ch, admlevel)
    th_take_output(g, ch)
    return ch


def th_type(g: GameWorld, ch: Character, line: str) -> None:
    """Queues a line of input for ch and runs it, as if it had just been typed."""
    d = ch.desc
    assert d is not None
    write_to_q(line[: MAX_INPUT_LENGTH - 1], d.input, False)  # process_input() never lets a longer line through
    if d.character is not None:
        d.character.wait = 0
    game_process_commands(g)


def th_connect(g: GameWorld) -> tuple[descriptor_data | None, int]:
    """A new connection over a socket pair: the game's end is a connection like any other (from 127.0.0.1), and the
    client's end is returned with it. A connection the game refuses is (None, -1), its end closed."""
    import socket

    from dbat.net.connection import desc_socket, game_add_connection

    ours, theirs = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)
    ours.setblocking(False)
    theirs.setblocking(False)
    game_fd, peer = ours.detach(), theirs.detach()
    game_add_connection(g, game_fd, "127.0.0.1")
    # a new connection goes on the front, and a refused one is closed
    newest = g.descriptors.newest()
    if newest is not None and desc_socket(newest) == game_fd:
        return newest, peer
    os.close(peer)
    return None, -1


def th_send(g: GameWorld, d: descriptor_data, peer: int, data: bytes) -> bool:
    """The client sends data, and the game reads it and runs what it can: False if the game closed the connection."""
    from dbat.net.connection import close_socket
    from dbat.net.game_loop import game_read_input

    try:
        os.write(peer, data)
    except OSError:
        return True  # the client's buffer is full: as far as the game knows, nothing was sent
    if game_read_input(g, d) < 0:
        close_socket(g, d)
        return False
    if d.character is not None:
        d.character.wait = 0
    game_process_commands(g)
    return True


def th_pulses(g: GameWorld, n: int) -> None:
    """n pulses of the game: the commands waiting, the end of the pass, and the heartbeat."""
    from dbat.net.game_loop import game_finish_descriptors, game_heartbeat, game_process_commands

    while n > 0:
        n -= 1
        game_process_commands(g)
        game_finish_descriptors(g)
        g.pulse += 1
        game_heartbeat(g, g.pulse)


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


def th_output(ch: Character) -> str:
    """What ch has been sent since it was last taken, its script errors' context masked."""
    d = ch.desc
    assert d is not None
    if " [trig #" in desc_output(d):
        desc_rewrite_output(d, th_mask_script_context(desc_output(d)))
    return desc_output(d)


def th_take_output(g: GameWorld, ch: Character) -> None:
    assert ch.desc is not None
    desc_discard_output(g, ch.desc)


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
    from dbat.io.files import encode

    data = encode(text)
    h = 14695981039346656037
    for c in data:
        h = ((h ^ c) * 1099511628211) & 0xFFFFFFFFFFFFFFFF
    return str_format("{:d} bytes, hash {:x}\n", len(data), h)


def th_write_case_record(g: GameWorld, chars: list[Character], full: bool) -> str:
    """For a transcript of cases: the generator's state, what each of chars was sent, the files each saves (as a hash
    of each unless full), and who and what is in the fixture's rooms."""
    out = [str_format("rng {:d}\n", g.rng_seed)]
    for ch in chars:
        out.append(str_format("== {} sees:\n{}\n", char_get_name(ch), th_output(ch)))
        Crash_crashsave(g, ch)
        save_char(g, ch)
        path = player_path(PLR_FILE, char_get_name(ch))
        if path is not None:
            out.append(str_format("== {} saved: {}", char_get_name(ch), _saved_text(th_file_text(path), full)))
        path = player_path(NEW_OBJ_FILES, char_get_name(ch))
        if path is not None:
            out.append(str_format("== {} carries: {}", char_get_name(ch), _saved_text(th_file_text(path), full)))
    for n in range(300, 400):
        v = room_vnum(n)
        r = room_of(g, v)
        if r is None:
            continue
        line = ""
        for id_ in r.people.ids():
            who = g.characters.find(id_)
            if who is None:
                continue
            fighting = char_get_fighting(g, who)
            line += str_format(
                " {}({:d}/{:d}/{:d} pos {:d}{}{})",
                char_get_name(who),
                getCurPL(g, who),
                getCurKI(g, who),
                getCurST(g, who),
                who.position,
                " fighting " if fighting is not None else "",
                char_get_name(fighting) if fighting is not None else "",
            )
        for id_ in r.contents.ids():
            obj = g.objects.find(id_)
            if obj is not None:
                line += str_format(" #{:d}", obj.item_number.value if obj.item_number is not None else -1)
        if line:
            out.append(str_format("== room {:d}:{}\n", v, line))
    return "".join(out)


def th_flush_log() -> None:
    if _logfile is not None:
        _logfile.flush()


def th_existing_player(g: GameWorld, name: str) -> Character | None:
    """Logs in a copy of a player with a save file; None (the connection closed) if it can't be loaded."""
    from dbat.db.players.pfile import load_char
    from dbat.net.connection import close_socket

    d = _new_test_descriptor(g)
    ch = Character(g)
    clear_char(ch)
    ch.player_specials = player_special_data()
    ch.desc = d
    d.character = ch
    if load_char(g, name, ch) < 0:
        close_socket(g, d)
        return None
    enter_player_game(g, d)
    d.connected = CON_PLAYING
    th_take_output(g, ch)
    return ch


def th_type_at(g: GameWorld, d: descriptor_data, line: str) -> None:
    """Queues a line of input on d and runs it, as if it had just been typed."""
    write_to_q(line[: MAX_INPUT_LENGTH - 1], d.input, False)  # process_input() never lets a longer line through
    if d.character is not None:
        d.character.wait = 0
    game_process_commands(g)

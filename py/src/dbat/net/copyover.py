"""Copyover, as libs/dbat/src/net/copyover.cpp: the warnings before one, the exec that hands the connections to a new
process, and bringing the players back after it.

The copyover file has a line per player, "socket name host loadroom user", then "-1 restrict N". The sockets come across
as open descriptors: Python makes its own close on exec, so they're made inheritable just before the exec."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

import contextlib
import os
import sys

from dbat.commands.informative.look import look_at_room
from dbat.consts import (
    ADMLVL_IMMORT,
    CON_CLOSE,
    CON_MEDIT,
    CON_OEDIT,
    CON_PLAYING,
    CON_REDIT,
    COPYOVER_FILE,
    HOST_LENGTH,
    LOG_BRF,
    aff_flag,
    player_flag,
)
from dbat.db.etc.time_file import save_mud_time
from dbat.db.house import House_save_all
from dbat.db.objsave import Crash_crashsave, Crash_rentsave
from dbat.db.players.pfile import load_char, save_char
from dbat.entities.accessors import (
    char_get_in_room,
    char_get_load_room,
    char_get_was_in_room,
    char_set_load_room,
    char_set_speedboost,
)
from dbat.entities.character_utils import (
    char_aff_flagged,
    char_get_name,
    char_get_speedcalc,
    char_is_npc,
    char_plr_flagged,
    char_plr_set,
)
from dbat.entities.characters import clear_char, desc_is_playing
from dbat.entities.game_world import game_now
from dbat.entities.iterate import each_char, each_desc
from dbat.io.load_error import load_error
from dbat.io.reader import fields, text_reader
from dbat.io.writer import text_writer
from dbat.net import platform
from dbat.net.accounts import userLoad
from dbat.net.connection import close_socket, init_descriptor, set_empty_account
from dbat.net.nanny import enter_player_game
from dbat.net.output import write_to_descriptor, write_to_output
from dbat.olc.genolc import save_all
from dbat.structs import GameWorld, char_data, descriptor_data, player_special_data, room_vnum
from dbat.util.cint import cdiv, cmod, int64
from dbat.util.formatting import str_format
from dbat.util.log import mud_log, mudlog
from dbat.util.stringutils import until_nul

__all__ = ["copyover_check", "copyover_recover", "execute_copyover", "game_info"]


def game_info(g: GameWorld, text: str) -> None:
    """A copyover notice to everyone playing (or editing rooms, objects or mobs)."""
    for i in each_desc(g):
        if i.connected != CON_PLAYING and i.connected not in (CON_REDIT, CON_OEDIT, CON_MEDIT):
            continue
        if i.character is None:
            continue
        write_to_output(g, i, "@r-@R=@D<@GCOPYOVER@D>@R=@r- @W")
        write_to_output(g, i, text)
        write_to_output(g, i, "@n\r\n@R>>>@GMake sure to pick up your bed items and save.@n\r\n")


def copyover_check(g: GameWorld) -> None:
    """Counts a timed copyover down a second, warning everyone as it goes, and runs it at the end."""
    if not g.copyover_timer:
        return
    g.copyover_timer -= 1
    left = g.copyover_timer
    if not left:
        execute_copyover(g)
        return  # only if it was aborted
    # Each minute, then every ten seconds of the last minute, then every five of the last thirty
    if left > 59:
        if cmod(left, 60) == 0:
            game_info(g, str_format("A copyover will be performed in {:d} minute{}.", cdiv(left, 60),
                                    "s" if cdiv(left, 60) > 1 else ""))  # fmt: skip
    elif cmod(left, 10 if left > 29 else 5) == 0:
        game_info(g, str_format("A copyover will be performed in {:d} seconds.", left))


def _close_orphaned_sockets(g: GameWorld) -> None:
    """The sockets a copyover brings across that nobody claimed, because of a damaged file for instance. Their players
    would otherwise wait forever on a game that doesn't know they're there."""
    closed = 0
    for h in platform.open_sockets():
        claimed = h == g.listener or any(d.sock == h for d in each_desc(g))
        if not claimed:
            write_to_descriptor(h, "\n\rSomething went wrong during the folding. Please log back in.\n\r")
            platform.close(h)
            closed += 1
    if closed:
        mud_log("SYSERR: copyover_recover: closed {:d} connections that weren't in the copyover file.", closed)


def _copyover_recover_player(g: GameWorld, sock: int, name: str, host: str, loadroom: room_vnum, user: str) -> None:
    """Brings one player back from a line of the copyover file."""
    if not platform.is_socket(sock):
        mud_log("SYSERR: copyover_recover: descriptor {:d} for {} isn't a connection.", sock, name)
        return
    # Write something, and check if it goes error-free
    if write_to_descriptor(sock, "\n\rFolding initiated...\n\r") < 0:
        return  # nope: closed
    d = descriptor_data()
    init_descriptor(g, d, sock)  # set up various stuff
    set_empty_account(d)  # what a new connection has, for userLoad() to fill in
    d.host = host[:HOST_LENGTH]
    g.descriptors.add(d.desc_num, d)
    d.connected = CON_CLOSE

    # Now, find the pfile
    ch = char_data()
    clear_char(ch)
    ch.player_specials = player_special_data()
    ch.desc = d
    d.character = ch
    found = False
    player_i = load_char(g, name, ch)
    if player_i >= 0 and not char_plr_flagged(ch, player_flag.deleted):
        ch.pfilepos = player_i
        char_plr_set(ch, player_flag.writing, False)
        char_plr_set(ch, player_flag.mailing, False)
        char_plr_set(ch, player_flag.cryo, False)
        userLoad(d, user)
        found = True
    if not found:  # Player file not found?!
        write_to_descriptor(sock, "\n\rSomehow, your character was lost during the folding. Sorry.\n\r")
        close_socket(g, d)
        return
    write_to_descriptor(sock, "\n\rFolding complete.\n\r")
    set_loadroom = char_get_load_room(g, ch)
    char_set_load_room(g, ch, loadroom)
    enter_player_game(g, d)
    char_set_load_room(g, ch, set_loadroom)
    d.connected = CON_PLAYING
    look_at_room(g, char_get_in_room(ch), ch, 0)
    if char_aff_flagged(ch, aff_flag.hayasa):
        char_set_speedboost(ch, int64(int(char_get_speedcalc(g, ch) * 0.5)))


def _marked_restriction(rest: str) -> int | None:
    """The restriction after the end marker's -1 (" restrict N"), if it has one, as sscanf("%*d restrict %d") reads
    it"""
    rest = rest.lstrip(" \t\n\v\f\r")
    if rest.startswith("restrict"):
        f = fields(rest[8:])
        level = f.number(0)
        if f.count == 1:
            return level
    return None


def copyover_recover(g: GameWorld) -> None:
    """Reload players after a copyover"""
    mud_log("Copyover recovery initiated")
    g.PCOUNTDAY = game_now(g) + 60
    try:
        file = text_reader.open(COPYOVER_FILE)
    except load_error as e:
        # Carry on: anyone already connected gets told below, and everyone else can still log in.
        mud_log("SYSERR: copyover_recover: can't open {}: {}", COPYOVER_FILE, str(e))
        _close_orphaned_sockets(g)
        return
    with contextlib.suppress(OSError):
        os.remove(COPYOVER_FILE)  # In case it crashes - doesn't prevent reading
    while (line := file.raw_line()) is not None:
        marker = fields(line)
        desc = marker.number(0)
        if marker.count == 1 and desc == -1:  # the end marker
            level = _marked_restriction(marker.rest)
            if level is not None:
                g.circle_restrict = level
            break
        f = fields(line)
        sock = f.number(0)
        name = f.word("", 127)
        host = f.word("", 127)
        loadroom = f.number(0)
        user = f.word("", 99)
        if f.count != 5:
            mud_log("SYSERR: copyover_recover: skipping a malformed line in {}.", COPYOVER_FILE)
            continue
        _copyover_recover_player(g, sock, name, host, room_vnum(loadroom), user)
    _close_orphaned_sockets(g)


def _copyover_player(d: descriptor_data) -> char_data | None:
    """Whoever a connection's player really is: someone switched into a mob is still themselves."""
    player = d.original if d.original is not None else d.character
    return player if player is not None and not char_is_npc(player) and desc_is_playing(d) else None


def _write_copyover_file(g: GameWorld) -> bool:
    """Who to bring back, and how. Returns False, having changed nothing, if it can't all be written down."""
    out = text_writer(COPYOVER_FILE)
    for d in each_desc(g):
        player = _copyover_player(d)
        if player is None:
            continue
        room = room_vnum(300)
        here, was = char_get_in_room(player), char_get_was_in_room(player)
        if here is not None and here > room_vnum(1):
            room = here
        elif was is not None and was > room_vnum(1):
            room = was
        out.print("{:d} {} {} {:d} {}\n", d.sock if isinstance(d.sock, int) else -1, char_get_name(player), d.host or "unknown", room,
                  d.acct.user or "Empty")  # fmt: skip
    # After the end marker, so that an older server ignores it. What else outlives the process goes here.
    out.print("-1 restrict {:d}\n", g.circle_restrict)
    return out.commit()


def _save_players_without_connections(g: GameWorld) -> None:
    """Saves everyone in the game who has no connection to bring back: link-dead players."""
    for ch in list(each_char(g)):
        connected = ch.desc is not None or any(d.original is ch for d in each_desc(g))
        if not char_is_npc(ch) and not connected:
            Crash_crashsave(g, ch)
            save_char(g, ch)


_FOLD = "\t\x1b[1;31m \x07\x07\x07The universe stops for a moment as space and time fold.\x1b[0;0m\r\n"


def execute_copyover(g: GameWorld) -> None:
    """Everything that can fail comes first, while nothing has changed and the game can simply carry on:
    Crash_rentsave() takes each player's objects out of the game, so after that there's no way back."""
    exe = platform.executable_path()
    if exe is None:
        mudlog(
            g,
            LOG_BRF,
            ADMLVL_IMMORT,
            True,
            "SYSERR: Copyover aborted: can't run the server binary: {}",
            "not executable",
        )
        return
    if not _write_copyover_file(g):
        mudlog(
            g,
            LOG_BRF,
            ADMLVL_IMMORT,
            True,
            "SYSERR: Copyover aborted: can't write {}: {}",
            COPYOVER_FILE,
            "write failed",
        )
        return

    # Consider changing all saved areas here, if you use OLC
    save_all(g)
    save_mud_time(g, g.time_info)
    House_save_all(g)
    _save_players_without_connections(g)

    kept: list[int] = []
    for d in list(each_desc(g)):
        player = _copyover_player(d)
        sock = d.sock if isinstance(d.sock, int) else platform.no_handle
        if player is None:
            write_to_descriptor(sock, "\n\rSorry, we are rebooting. Come back in a few seconds.\n\r")
            close_socket(g, d)  # throw'em out
            continue
        if d.out.text:
            write_to_descriptor(sock, until_nul(d.out.text))  # whatever they haven't been sent yet (to a '\0')
        if d.connected != CON_PLAYING:
            write_to_descriptor(sock, "\n\rWhatever you were editing has been lost.\n\r")
        Crash_rentsave(g, player, 0)
        save_char(g, player)
        write_to_descriptor(sock, _FOLD)
        kept.append(sock)

    # Everything the game was started with, so that it comes back the same, and in the same place.
    listener = g.listener if isinstance(g.listener, int) else platform.no_handle
    args = [exe, "-m", "dbat", f"-C{listener:d}"] + [a for a in g.launch_args[1:] if not a.startswith("-C")]
    try:
        os.chdir(g.launch_dir)
    except OSError as e:
        print(f"do_copyover: chdir: {e.strerror}", file=sys.stderr)

    # The deadlock timer outlives exec, and would kill the new process if it ran out during boot.
    platform.stop_deadlock_timer()
    # exec - the sockets are inherited
    platform.replace_process(exe, args, [listener, *kept])
    # Failed - sucessful exec will not return
    print("do_copyover: execv: failed", file=sys.stderr)
    mud_log("SYSERR: Copyover failed after saving everyone. Rebooting.")
    sys.exit(52)  # everything is saved, but objects have left the game: what autorun takes to mean reboot

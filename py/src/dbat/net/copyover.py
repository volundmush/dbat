"""Copyover, as libs/dbat/src/net/copyover.cpp: the warnings before one, the exec that hands the connections to a new
process, and bringing the players back after it.

The copyover file has a line per player, "socket name host loadroom user", then "-1 restrict N". The sockets come across
as open descriptors: Python makes its own close on exec, so they're made inheritable just before the exec."""

from __future__ import annotations

import os
import sys

from dbat.commands.informative.look import look_at_room
from dbat.consts import (
    COPYOVER_FILE,
    HOST_LENGTH,
    AdminLevel,
    AffFlag,
    ConnectionState,
    LogLevel,
    PlayerFlag,
)
from dbat.entities import Character
from dbat.entities.characters import clear_char, desc_is_playing
from dbat.entities.flags import has_flag, set_flag
from dbat.load_error import load_error
from dbat.net import platform
from dbat.net.accounts import userLoad
from dbat.net.connection import close_socket, init_descriptor, set_empty_account
from dbat.net.nanny import enter_player_game
from dbat.net.output import write_to_descriptor, write_to_output
from dbat.net.transport import SocketTransport
from dbat.storage.etc import (
    CopyoverMalformed,
    CopyoverPlayer,
    CopyoverRestrict,
    read_copyover,
    save_time,
    write_copyover,
)
from dbat.storage.houses import save_all_houses
from dbat.storage.players import load_player, save_player
from dbat.structs import GameWorld, player_special_data, room_vnum
from dbat.systems.rent import Crash_crashsave, Crash_rentsave
from dbat.util.formatting import str_format
from dbat.util.log import mud_log, mudlog
from dbat.util.stringutils import until_nul
lazy from dbat.net.session import GameSession

__all__ = ["copyover_check", "copyover_recover", "execute_copyover", "game_info"]


def game_info(g: GameWorld, text: str) -> None:
    """A copyover notice to everyone playing (or editing rooms, objects or mobs)."""
    for i in g.each_connection():
        if i.connected != ConnectionState.PLAYING and i.connected not in (
            ConnectionState.REDIT,
            ConnectionState.OEDIT,
            ConnectionState.MEDIT,
        ):
            continue
        if i.character is None:
            continue
        write_to_output(i, "@r-@R=@D<@GCOPYOVER@D>@R=@r- @W")
        write_to_output(i, text)
        write_to_output(i, "@n\r\n@R>>>@GMake sure to pick up your bed items and save.@n\r\n")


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
        if left % 60 == 0:
            game_info(g, str_format("A copyover will be performed in {:d} minute{}.", left // 60,
                                    "s" if left // 60 > 1 else ""))  # fmt: skip
    elif left % (10 if left > 29 else 5) == 0:
        game_info(g, str_format("A copyover will be performed in {:d} seconds.", left))


def _close_orphaned_sockets(g: GameWorld) -> None:
    """The sockets a copyover brings across that nobody claimed, because of a damaged file for instance. Their players
    would otherwise wait forever on a game that doesn't know they're there."""
    closed = 0
    for h in platform.open_sockets():
        claimed = h == g.listener or any(d.transport.handle == h for d in g.each_connection())
        if not claimed:
            lost = "\n\rSomething went wrong during the folding. Please log back in.\n\r"
            write_to_descriptor(SocketTransport(h), lost)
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
    transport = SocketTransport(sock)
    if write_to_descriptor(transport, "\n\rFolding initiated...\n\r") < 0:
        return  # nope: closed
    d = GameSession(g)
    init_descriptor(d, transport)  # set up various stuff
    set_empty_account(d)  # what a new connection has, for userLoad() to fill in
    d.host = host[:HOST_LENGTH]
    g.descriptors.add(d.number, d)
    d.connected = ConnectionState.CLOSE

    # Now, find the pfile
    ch = Character(g)
    clear_char(ch)
    ch.player_specials = player_special_data()
    ch.desc = d
    d.character = ch
    found = False
    player_i = load_player(name, ch)
    if player_i >= 0 and not has_flag(ch, PlayerFlag.DELETED):
        ch.pfilepos = player_i
        set_flag(ch, PlayerFlag.WRITING, False)
        set_flag(ch, PlayerFlag.MAILING, False)
        set_flag(ch, PlayerFlag.CRYO, False)
        userLoad(d, user)
        found = True
    if not found:  # Player file not found?!
        write_to_descriptor(transport, "\n\rSomehow, your character was lost during the folding. Sorry.\n\r")
        close_socket(d)
        return
    write_to_descriptor(transport, "\n\rFolding complete.\n\r")
    set_loadroom = ch.load_room
    ch.load_room = loadroom
    enter_player_game(d)
    ch.load_room = set_loadroom
    d.connected = ConnectionState.PLAYING
    look_at_room(ch.in_room, ch, 0)
    if has_flag(ch, AffFlag.HAYASA):
        ch.speedboost = int(ch.situational_speed() * 0.5)


def copyover_recover(g: GameWorld) -> None:
    """Reload players after a copyover"""
    mud_log("Copyover recovery initiated")
    g.PCOUNTDAY = g.now() + 60
    try:
        lines = read_copyover()  # (the file is deleted in case this crashes, which doesn't prevent reading it)
    except load_error as e:
        # Carry on: anyone already connected gets told below, and everyone else can still log in.
        mud_log("SYSERR: copyover_recover: can't open {}: {}", COPYOVER_FILE, str(e))
        _close_orphaned_sockets(g)
        return
    for line in lines:
        match line:
            case CopyoverRestrict(level):
                g.circle_restrict = level
            case CopyoverMalformed():
                mud_log("SYSERR: copyover_recover: skipping a malformed line in {}.", COPYOVER_FILE)
            case CopyoverPlayer(sock, name, host, loadroom, user):
                _copyover_recover_player(g, sock, name, host, loadroom, user)
    _close_orphaned_sockets(g)


def _copyover_player(d: GameSession) -> Character | None:
    """Whoever a connection's player really is: someone switched into a mob is still themselves."""
    player = d.original if d.original is not None else d.character
    return player if player is not None and not player.is_npc() and desc_is_playing(d) else None


def _write_copyover_file(g: GameWorld) -> bool:
    """Who to bring back, and how. Returns False, having changed nothing, if it can't all be written down."""
    players: list[CopyoverPlayer] = []
    for d in g.each_connection():
        player = _copyover_player(d)
        if player is None:
            continue
        room = room_vnum(300)
        here, was = player.in_room, player.was_in_room
        if here is not None and here > room_vnum(1):
            room = here
        elif was is not None and was > room_vnum(1):
            room = was
        handle = d.transport.handle
        sock = handle if handle is not None else -1
        user = d.account.user or "Empty"
        players.append(CopyoverPlayer(sock, player.display_name(), d.host or "unknown", room, user))
    return write_copyover(players, g.circle_restrict)


def _save_players_without_connections(g: GameWorld) -> None:
    """Saves everyone in the game who has no connection to bring back: link-dead players."""
    for ch in list(g.each_character()):
        connected = ch.desc is not None or any(d.original is ch for d in g.each_connection())
        if not ch.is_npc() and not connected:
            Crash_crashsave(ch)
            save_player(ch)


_FOLD = "\t\x1b[1;31m \x07\x07\x07The universe stops for a moment as space and time fold.\x1b[0;0m\r\n"


def execute_copyover(g: GameWorld) -> None:
    """Everything that can fail comes first, while nothing has changed and the game can simply carry on:
    Crash_rentsave() takes each player's objects out of the game, so after that there's no way back."""
    exe = platform.executable_path()
    if exe is None:
        mudlog(
            g,
            LogLevel.BRIEF,
            AdminLevel.IMMORTAL,
            True,
            "SYSERR: Copyover aborted: can't run the server binary: {}",
            "not executable",
        )
        return
    if not _write_copyover_file(g):
        mudlog(
            g,
            LogLevel.BRIEF,
            AdminLevel.IMMORTAL,
            True,
            "SYSERR: Copyover aborted: can't write {}: {}",
            COPYOVER_FILE,
            "write failed",
        )
        return

    # Consider changing all saved areas here, if you use OLC
    g.save_all()
    save_time(g, g.time_info)
    save_all_houses(g)
    _save_players_without_connections(g)

    kept: list[int] = []
    for d in list(g.each_connection()):
        player = _copyover_player(d)
        transport = d.transport
        handle = transport.handle
        sock = handle if handle is not None else platform.no_handle
        if player is None:
            write_to_descriptor(transport, "\n\rSorry, we are rebooting. Come back in a few seconds.\n\r")
            close_socket(d)  # throw'em out
            continue
        if d.output.text:
            write_to_descriptor(transport, until_nul(d.output.text))  # whatever they haven't been sent yet (to a '\0')
        if d.connected != ConnectionState.PLAYING:
            write_to_descriptor(transport, "\n\rWhatever you were editing has been lost.\n\r")
        Crash_rentsave(player, 0)
        save_player(player)
        write_to_descriptor(transport, _FOLD)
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

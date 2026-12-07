"""Sessions coming and going, as libs/dbat/src/net/connection.cpp: the player limit, accepting (GameWorld.accept()
makes the session), closing (GameSession.close()), idle time-outs. A session's transport carries its bytes: a socket,
or none for the harness's sessions (net/transport.py)."""

from __future__ import annotations

import sys

from dbat.consts import (
    CURRENT_ERA,
    HOST_LENGTH,
    MAX_CONNECTIONS_PER_IP,
    NUM_RESERVED_DESCS,
    AdminLevel,
    Ban,
    ConnectionState,
    LogLevel,
    PlayerFlag,
    PrefFlag,
    act_to,
)
from dbat.entities import Character
from dbat.entities.characters import clear_char, desc_is_playing
from dbat.entities.flags import has_flag, set_flag
from dbat.net import platform
from dbat.net.messages import act, act_target
from dbat.net.output import send_now
from dbat.net.transport import NO_TRANSPORT, SocketTransport, Transport
from dbat.storage.players import save_player
from dbat.structs import GameWorld, player_special_data
from dbat.systems.bans import isbanned
from dbat.util.log import mud_log, mudlog
from dbat.util.stringutils import add_commas, str_eq_nocase
lazy from dbat.net.session import GameSession
lazy from dbat.olc.editor import Editor

__all__ = [
    "accept_waiting",
    "admit",
    "close_all",
    "close_session",
    "get_max_players",
    "log_usage",
    "time_out_menus",
    "time_out_passwords",
]


def get_max_players(g: GameWorld) -> int:
    how = "rlimit"
    max_descs = g.config_info.operation.max_playing + NUM_RESERVED_DESCS
    # the most files the process may have open, raised as far as it goes
    limit = platform.raise_descriptor_limit()
    if limit is not None:
        max_descs = min(max_descs, limit)
    # now calculate max _players_ based on max descs
    max_descs = min(g.config_info.operation.max_playing, max_descs - NUM_RESERVED_DESCS)
    if max_descs <= 0:
        mud_log("SYSERR: Non-positive max player limit!  (Set at {:d} using {}).", max_descs, how)
        sys.exit(1)
    mud_log("   Setting player limit to {:d} using {}.", max_descs, how)
    return max_descs


def _greet(d: GameSession) -> None:
    """A new session's greeting, in colour (a character is made to carry the preference), and an empty account."""
    g = d.world
    if d.character is None:
        ch = Character(g)
        clear_char(ch)
        ch.player_specials = player_special_data()
        d.character = ch
        ch.desc = d
    set_flag(d.character, PrefFlag.COLOR, True)
    d.send(g.GREETANSI)
    d.send("\r\n@w                  Welcome to Dragonball Advent Truth\r\n")
    d.send("@D                 ---(@CPeak Logon Count Today@W: @w{:>4d}@D)---@n\r\n", g.PCOUNT)
    d.send("@D                 ---(@CHighest Logon Count   @W: @w{:>4d}@D)---@n\r\n", g.HIGHPCOUNT)
    d.send(
        "@D                 ---(@CTotal Era {:d} Characters@W: @w{:>4}@D)---@n\r\n",
        CURRENT_ERA,
        add_commas(g.ERAPLAYERS),
    )
    d.send("\r\n@cEnter your desired username or the username you have already made.\n@CEnter Username:@n\r\n")
    d.account.set_empty()


def accept_waiting(g: GameWorld) -> None:
    """Accepts a client waiting at the listener, if there is one."""
    peer = platform.accept_from(g.listener if isinstance(g.listener, int) else platform.no_handle)
    if peer is not None:
        admit(g, SocketTransport(peer.sock), peer.host)


def _refuse(transport: Transport, why: str) -> None:
    if why:
        send_now(transport, why)
    transport.close()


def admit(g: GameWorld, transport: Transport, host: str) -> GameSession | None:
    """A session for a newly connected client, greeted, unless the game is full or the site isn't welcome."""
    # make sure we have room for it
    if sum(1 for _ in g.each_connection()) >= g.config_info.operation.max_playing:
        _refuse(transport, "Sorry, Dragonball Advent Truth is full right now... please try again later!\r\n")
        return None

    site = host[:HOST_LENGTH]

    # one host may not take all the slots
    from_same_ip = sum(1 for other in g.each_connection() if other.host == site)
    if from_same_ip >= MAX_CONNECTIONS_PER_IP:
        _refuse(transport, "Too many connections from your address. Please close some and try again.\r\n")
        refused = "Connection from [{}] refused: already {:d} connections from it"
        mudlog(g, LogLevel.COMPLETE, AdminLevel.GOD, True, refused, site, from_same_ip)
        return None

    # determine if the site is banned
    if isbanned(g, site) == Ban.ALL:
        _refuse(transport, "")
        mudlog(g, LogLevel.COMPLETE, AdminLevel.GOD, True, "Connection attempt denied from [{}]", site)
        return None

    d = g.accept(transport, site)
    _greet(d)
    return d


def close_all(g: GameWorld) -> None:
    for d in g.each_connection():
        d.close()


def close_session(d: GameSession) -> None:
    """GameSession.close(): the transport closed, what's queued thrown away, the snoops ended, and the character left
    link-dead in the game if it's playing, freed if not."""
    g = d.world
    g.descriptors.remove(d.number, d)
    d.transport.close()
    d.transport = NO_TRANSPORT
    d.output.reset(g)
    d.commands.clear()

    # Forget snooping
    if d.snooping is not None:
        d.snooping.snoop_by = None
    if d.snoop_by is not None:
        d.snoop_by.send("Your victim is no longer among us.\r\n")
        d.snoop_by.snooping = None

    if d.character is not None:
        # If we're switched, this resets the mobile taken.
        d.character.desc = None
        # Plug memory leak, from Eric Green.
        if not d.character.is_npc() and has_flag(d.character, PlayerFlag.MAILING) and d.text_editor is not None:
            d.text_editor = None  # the letter being written, in d.draft
        if desc_is_playing(d) or d.state == ConnectionState.DISCONNECT:
            link_challenged = d.original if d.original is not None else d.character
            # We are guaranteed to have a person.
            act("$n has lost $s link.", True, link_challenged, None, None, act_target(act_to.room))
            save_player(link_challenged)
            level = max(AdminLevel.IMMORTAL, link_challenged.invis_level)
            mudlog(g, LogLevel.NORMAL, level, True, "Closing link to: {}.", link_challenged.display_name())
        else:
            d.character.free()
            d.character = None  # (free_char() can't clear it: ->desc was cut above)
    else:
        mudlog(g, LogLevel.COMPLETE, AdminLevel.IMMORTAL, True, "Losing descriptor without char.")

    # JE 2/22/95 -- part of my unending quest to make switch stable
    if d.original is not None and d.original.desc is not None:
        d.original.desc = None

    # the account's strings go with d; only a real one (not _greet()'s "Empty") is worth a word
    if d.account.user and not str_eq_nocase(d.account.user, "Empty"):
        mud_log("Freeing User: {}", d.account.user)

    # Kill any OLC stuff (every editor, and character creation's stat points, keep theirs in d.olc)
    if isinstance(d.olc, Editor):
        d.olc.leave()


def _time_out_idle(g: GameWorld, states: tuple[ConnectionState, ...], warning: str) -> None:
    """Sessions idle in one of states: the first time they're found, they're given a tic's grace (and warning, if
    there is one); the next, they're closed."""
    for d in g.each_connection():
        if d.state not in states:
            continue
        if not d.idle_ticks:
            d.idle_ticks += 1
            if warning:
                d.send(warning)
            continue
        d.send("\r\nTimed out... goodbye.\r\n")
        d.state = ConnectionState.CLOSE


_PASSWORDS = (ConnectionState.PASSWORD, ConnectionState.GET_EMAIL, ConnectionState.NEW_PASSWORD)
_MENUS = (ConnectionState.MENU, ConnectionState.GET_USER, ConnectionState.UMENU)
_MENU_WARNING = "\r\nYou are about to be disconnected due to inactivity in 60 seconds.\r\n"


def time_out_passwords(g: GameWorld) -> None:
    """The heartbeat's, every 15 seconds: sessions left at a password or email prompt."""
    _time_out_idle(g, _PASSWORDS, "")


def time_out_menus(g: GameWorld) -> None:
    """The heartbeat's, every minute: sessions left in the account or character menus, or at the user name."""
    _time_out_idle(g, _MENUS, _MENU_WARNING)


def log_usage(g: GameWorld) -> None:
    """The heartbeat's usage line: how many sessions there are, and how many are playing."""
    connected = playing = 0
    for d in g.each_connection():
        connected += 1
        if desc_is_playing(d):
            playing += 1
    mud_log("nusage: {:<3d} sockets connected, {:<3d} sockets playing", connected, playing)

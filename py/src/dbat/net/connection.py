"""Connections, as libs/dbat/src/net/connection.cpp: the player limit, accepting, closing, idle checks. A descriptor's
sock is its socket's file descriptor (an int), or None for the harness's descriptors that have none."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

import sys

from dbat.consts import (
    ADMLVL_GOD,
    ADMLVL_IMMORT,
    BAN_ALL,
    CON_CLOSE,
    CON_DISCONNECT,
    CON_GET_EMAIL,
    CON_GET_USER,
    CON_MENU,
    CON_NEWPASSWD,
    CON_PASSWORD,
    CON_PLAYING,
    CON_UMENU,
    CURRENT_ERA,
    HOST_LENGTH,
    LOG_CMP,
    LOG_NRM,
    MAX_CONNECTIONS_PER_IP,
    NUM_RESERVED_DESCS,
    act_to,
    player_flag,
    pref_flag,
)
from dbat.db.etc.bans import isbanned
from dbat.db.players.pfile import save_char
from dbat.entities.accessors import char_get_invis_level
from dbat.entities.character_utils import char_get_name, char_is_npc, char_plr_flagged, char_plr_set, char_prf_set
from dbat.entities.characters import clear_char, desc_is_playing
from dbat.entities.extract import free_char
from dbat.entities.game_world import game_now
from dbat.entities.iterate import each_desc
from dbat.net import platform
from dbat.net.input import flush_input_queue
from dbat.net.messages import act, act_target
from dbat.net.output import reset_output, write_to_descriptor, write_to_output
from dbat.structs import GameWorld, char_data, descriptor_data, player_special_data
from dbat.util.formatting import str_format
from dbat.util.log import mud_log, mudlog
from dbat.util.stringutils import add_commas, str_eq_nocase
lazy from dbat.net.chargen import stat_points

__all__ = [
    "add_descriptor",
    "check_idle_menu",
    "check_idle_passwords",
    "close_all_sockets",
    "close_socket",
    "desc_discard_output",
    "desc_output",
    "desc_rewrite_output",
    "desc_set_connected",
    "desc_socket",
    "game_add_connection",
    "get_max_players",
    "init_descriptor",
    "new_descriptor",
    "set_empty_account",
]


def init_descriptor(g: GameWorld, newd: descriptor_data, sock: object | None) -> None:
    newd.sock = sock
    newd.login_time = game_now(g)
    newd.has_prompt = True  # prompt is part of greetings
    newd.connected = CON_GET_USER
    # Numbers run from 1 to 999 and wrap, skipping any still in use.
    while True:
        g.last_desc += 1
        if g.last_desc == 1000:
            g.last_desc = 1
        if not (g.descriptors.find(g.last_desc) is not None and g.descriptors.size() < 999):
            break
    newd.desc_num = g.last_desc


def add_descriptor(g: GameWorld, sock: object | None, host: str) -> descriptor_data:
    d = descriptor_data()
    d.host = host[:HOST_LENGTH]
    init_descriptor(g, d, sock)
    g.descriptors.add(d.desc_num, d)
    return d


def desc_output(d: descriptor_data) -> str:
    return d.out.text


def desc_discard_output(g: GameWorld, d: descriptor_data) -> None:
    reset_output(g, d.out)


def desc_rewrite_output(d: descriptor_data, text: str) -> None:
    d.out.text = text


def desc_set_connected(d: descriptor_data, v: int) -> None:
    d.connected = v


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


def _flush_queues(g: GameWorld, d: descriptor_data) -> None:
    """Empty the queues before closing connection."""
    reset_output(g, d.out)
    flush_input_queue(d)


def desc_socket(d: descriptor_data) -> int:
    return d.sock if isinstance(d.sock, int) else platform.no_handle


def set_empty_account(d: descriptor_data) -> None:
    """What a connection holds before it has logged in to an account."""
    d.acct.user = "Empty"
    d.acct.pass_ = "Empty"
    d.acct.email = "Empty"
    d.acct.slots = ["Empty"] * len(d.acct.slots)


def _set_color(g: GameWorld, d: descriptor_data) -> None:
    if d.character is None:
        ch = char_data()
        clear_char(ch)
        ch.player_specials = player_special_data()
        d.character = ch
        ch.desc = d
    char_prf_set(g, d.character, pref_flag.color, True)
    write_to_output(g, d, g.GREETANSI)
    write_to_output(g, d, "\r\n@w                  Welcome to Dragonball Advent Truth\r\n")
    write_to_output(
        g, d, str_format("@D                 ---(@CPeak Logon Count Today@W: @w{:>4d}@D)---@n\r\n", g.PCOUNT)
    )
    write_to_output(
        g, d, str_format("@D                 ---(@CHighest Logon Count   @W: @w{:>4d}@D)---@n\r\n", g.HIGHPCOUNT)
    )
    write_to_output(g, d, str_format("@D                 ---(@CTotal Era {:d} Characters@W: @w{:>4}@D)---@n\r\n", CURRENT_ERA,
                                     add_commas(g.ERAPLAYERS)))  # fmt: skip
    write_to_output(
        g, d, "\r\n@cEnter your desired username or the username you have already made.\n@CEnter Username:@n\r\n"
    )
    set_empty_account(d)


def new_descriptor(g: GameWorld) -> int:
    peer = platform.accept_from(g.listener if isinstance(g.listener, int) else platform.no_handle)
    if peer is None:
        return -1
    return game_add_connection(g, peer.sock, peer.host)


def game_add_connection(g: GameWorld, desc: int, host: str) -> int:
    """Takes on a connected socket, unless the game is full or the site isn't welcome."""
    # make sure we have room for it
    if sum(1 for _ in each_desc(g)) >= g.config_info.operation.max_playing:
        write_to_descriptor(desc, "Sorry, CircleMUD is full right now... please try again later!\r\n")
        platform.close(desc)
        return 0

    site = host[:HOST_LENGTH]

    # one host may not take all the slots
    from_same_ip = sum(1 for other in each_desc(g) if other.host == site)
    if from_same_ip >= MAX_CONNECTIONS_PER_IP:
        write_to_descriptor(desc, "Too many connections from your address. Please close some and try again.\r\n")
        platform.close(desc)
        mudlog(g, LOG_CMP, ADMLVL_GOD, True, "Connection from [{}] refused: already {:d} connections from it", site,
               from_same_ip)  # fmt: skip
        return 0

    # determine if the site is banned
    if isbanned(g, site) == BAN_ALL:
        platform.close(desc)
        mudlog(g, LOG_CMP, ADMLVL_GOD, True, "Connection attempt denied from [{}]", site)
        return 0

    newd = descriptor_data()
    newd.host = site
    init_descriptor(g, newd, desc)
    g.descriptors.add(newd.desc_num, newd)
    _set_color(g, newd)
    return 0


def close_all_sockets(g: GameWorld) -> None:
    for d in each_desc(g):
        close_socket(g, d)


def close_socket(g: GameWorld, d: descriptor_data) -> None:
    g.descriptors.remove(d.desc_num, d)
    if isinstance(d.sock, int):
        platform.close(d.sock)
    d.sock = None
    _flush_queues(g, d)

    # Forget snooping
    if d.snooping is not None:
        d.snooping.snoop_by = None
    if d.snoop_by is not None:
        write_to_output(g, d.snoop_by, "Your victim is no longer among us.\r\n")
        d.snoop_by.snooping = None

    if d.character is not None:
        # If we're switched, this resets the mobile taken.
        d.character.desc = None
        # Plug memory leak, from Eric Green.
        if not char_is_npc(d.character) and char_plr_flagged(d.character, player_flag.mailing) and d.str is not None:
            d.str = None  # the letter being written, in d.draft
        if desc_is_playing(d) or d.connected == CON_DISCONNECT:
            link_challenged = d.original if d.original is not None else d.character
            # We are guaranteed to have a person.
            act(g, "$n has lost $s link.", True, link_challenged, None, None, act_target(act_to.room))
            save_char(g, link_challenged)
            mudlog(g, LOG_NRM, max(ADMLVL_IMMORT, char_get_invis_level(g, link_challenged)), True, "Closing link to: {}.",
                   char_get_name(link_challenged))  # fmt: skip
        else:
            free_char(g, d.character)
            d.character = None  # (free_char() can't clear it: ->desc was cut above)
    else:
        mudlog(g, LOG_CMP, ADMLVL_IMMORT, True, "Losing descriptor without char.")

    # JE 2/22/95 -- part of my unending quest to make switch stable
    if d.original is not None and d.original.desc is not None:
        d.original.desc = None

    # the account's strings go with d; only a real one (not _set_color()'s "Empty") is worth a word
    if d.acct.user and not str_eq_nocase(d.acct.user, "Empty"):
        mud_log("Freeing User: {}", d.acct.user)

    # Kill any OLC stuff (every editor, and character creation's stat points, keep theirs in d.olc)
    if d.olc is not None:
        _leave_olc(g, d)


def _leave_olc(g: GameWorld, d: descriptor_data) -> None:
    """(olc/session.cpp's leave_olc()) Character creation's stat points are the only session P6 knows."""
    if not isinstance(d.olc, stat_points):
        raise NotImplementedError("closing a connection in an editor's session (leave_olc()): P7")
    if d.character is not None:
        char_plr_set(d.character, player_flag.writing, False)
        act(g, "$n stops using OLC.", True, d.character, None, None, act_target(act_to.room))
        d.olc.log_leaving(g, d)
        d.connected = CON_PLAYING
    d.olc = None


def _time_out_idle(g: GameWorld, states: tuple[int, ...], warning: str) -> None:
    """Connections idle in one of states: the first time they're found, they're given a tic's grace (and warning, if
    there is one); the next, they're closed."""
    for d in each_desc(g):
        if d.connected not in states:
            continue
        if not d.idle_tics:
            d.idle_tics += 1
            if warning:
                write_to_output(g, d, warning)
            continue
        write_to_output(g, d, "\r\nTimed out... goodbye.\r\n")
        d.connected = CON_CLOSE


def check_idle_passwords(g: GameWorld) -> None:
    _time_out_idle(g, (CON_PASSWORD, CON_GET_EMAIL, CON_NEWPASSWD), "")


def check_idle_menu(g: GameWorld) -> None:
    _time_out_idle(g, (CON_MENU, CON_GET_USER, CON_UMENU),
                   "\r\nYou are about to be disconnected due to inactivity in 60 seconds.\r\n")  # fmt: skip

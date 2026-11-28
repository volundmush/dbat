"""God commands that control the server, as libs/dbat/src/commands/wizard/server.cpp: lag, shutdown, copyover, dc,
wizlock, saveall and wizupdate.

Running a copyover (which hands the connections to a new process) and saving the world's OLC files raise until the
networking and OLC parts they need are ported (P6)."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dbat.commands.command import ported
from dbat.consts import (
    ADMLVL_BUILDER,
    CON_CLOSE,
    CON_DISCONNECT,
    CON_PLAYING,
    FASTBOOT_FILE,
    KILLSCRIPT_FILE,
    PAUSE_FILE,
    PULSE_1SEC,
    SCMD_SHUTDOWN,
)
from dbat.entities.accessors import char_get_admlevel, char_set_wait
from dbat.entities.character_utils import char_can_see, char_get_name, send_to_char
from dbat.entities.iterate import each_desc
from dbat.io.paths import touch
from dbat.net.copyover import execute_copyover, game_info
from dbat.net.messages import send_to_all
from dbat.olc.genolc import save_all
from dbat.structs import GameWorld, char_data
from dbat.systems.local_limits import run_autowiz
from dbat.util.args import take_arg
from dbat.util.cint import cdiv, cmod
from dbat.util.formatting import str_format
from dbat.util.log import mud_log
from dbat.util.stringutils import is_abbrev, parse_int, str_eq_nocase
lazy from dbat.db.house import House_save_all

__all__ = ["do_copyover", "do_dc", "do_lag", "do_saveall", "do_shutdown", "do_wizlock", "do_wizupdate"]


@ported("do_lag")
def do_lag(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)
    if not arg or not arg2:
        send_to_char(g, ch, "Syntax: lag (target) (number of seconds)\r\n")
        return

    num = parse_int(arg2)
    if num <= 0 or num > 5:
        send_to_char(g, ch, "Keep it between 1 to 5 seconds please.\r\n")
        return

    found = False
    for d in each_desc(g):
        who = d.character
        if (
            who is None or not char_get_name(who) or not str_eq_nocase(char_get_name(who), arg)
        ):  # or still at the login menus
            continue
        if char_get_admlevel(who) > char_get_admlevel(ch):
            send_to_char(g, ch, "Sorry, you've been outranked.\r\n")
            continue
        char_set_wait(who, num * PULSE_1SEC)
        found = True
    if not found:
        send_to_char(g, ch, "That player isn't around.\r\n")


# What "shutdown <option>" announces and does: (option ("" for none), "(GC) <this> by <who>.", announced, the file
# left for autorun ("" for none), reboot)
_SHUTDOWN_MODES = (
    ("", "Shutdown", "Shutting down.\r\n", "", 0),
    ("reboot", "Reboot", "Rebooting.. come back in a minute or two.\r\n", FASTBOOT_FILE, 1),
    ("die", "Shutdown", "Shutting down for maintenance.\r\n", KILLSCRIPT_FILE, 0),
    ("now", "Shutdown NOW", "Rebooting.. come back in a minute or two.\r\n", "", 2),  # do not autosave olc
    ("pause", "Shutdown", "Shutting down for maintenance.\r\n", PAUSE_FILE, 0),
)


@ported("do_shutdown")
def do_shutdown(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if subcmd != SCMD_SHUTDOWN:
        send_to_char(g, ch, "If you want to shut something down, say so!\r\n")
        return
    arg, _ = take_arg(argument)

    mode = next((m for m in _SHUTDOWN_MODES if (not m[0] if not arg else str_eq_nocase(arg, m[0]))), None)
    if mode is None:
        send_to_char(g, ch, "Unknown shutdown option.\r\n")
        return
    _, logged, announced, touched, reboot = mode
    mud_log("(GC) {} by {}.", logged, char_get_name(ch))
    send_to_all(g, announced)
    if touched:
        touch(touched)
    g.circle_shutdown = 1
    if reboot:
        g.circle_reboot = reboot


@ported("do_copyover")
def do_copyover(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """(c) 1996-97 Erwin S. Andreasen <erwin@pip.dknet.dk>"""
    arg, _ = take_arg(argument)
    if not arg:
        execute_copyover(g)
        return
    if is_abbrev(arg, "cancel") or is_abbrev(arg, "stop"):
        if not g.copyover_timer:
            send_to_char(g, ch, "A timed copyover has not been started!\r\n")
        else:
            g.copyover_timer = 0
            game_info(g, "Copyover cancelled")
    elif is_abbrev(arg, "help"):
        send_to_char(g, ch, "COPYOVER\r\n\r\n")
        send_to_char(
            g,
            ch,
            "Usage: @ycopyover@n           - Perform an immediate copyover\r\n       @ycopyover <seconds>@n - Start a timed copyover\r\n       @ycopyover cancel@n    - Stop a timed copyover\r\n\r\n",
        )
        send_to_char(g, ch, "A timed copyover will produce an automatic warning when it starts, and then\r\n")
        send_to_char(g, ch, "every minute.  During the last minute, there will be more frequent warnings.\r\n")
    else:
        secs = parse_int(arg)
        if not secs or secs < 0:
            send_to_char(g, ch, "Type @ycopyover help@n for usage info.")
        else:
            g.copyover_timer = secs
            mud_log("-- Timed Copyover started by {} - {:d} seconds until copyover --", char_get_name(ch), secs)
            if secs >= 60:
                if secs % 60:
                    game_info(
                        g,
                        str_format(
                            "A copyover will be performed in {:d} minutes and {:d} seconds.",
                            cdiv(g.copyover_timer, 60),
                            cmod(g.copyover_timer, 60),
                        ),
                    )
                else:
                    game_info(
                        g,
                        str_format(
                            "A copyover will be performed in {:d} minute{}.",
                            cdiv(g.copyover_timer, 60),
                            "s" if cdiv(g.copyover_timer, 60) > 1 else "",
                        ),
                    )
            else:
                game_info(g, str_format("A copyover will be performed in {:d} seconds.", g.copyover_timer))


@ported("do_dc")
def do_dc(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)
    num_to_dc = parse_int(arg)
    if not num_to_dc:
        send_to_char(g, ch, "Usage: DC <user number> (type USERS for a list)\r\n")
        return
    d = next((conn for conn in each_desc(g) if conn.desc_num == num_to_dc), None)
    if d is None:
        send_to_char(g, ch, "No such connection.\r\n")
        return
    if d.character is not None and char_get_admlevel(d.character) >= char_get_admlevel(ch):
        if not char_can_see(g, ch, d.character):
            send_to_char(g, ch, "No such connection.\r\n")
        else:
            send_to_char(g, ch, "Umm.. maybe that's not such a good idea...\r\n")
        return

    # CON_DISCONNECT closes an in-game socket, CON_CLOSE one out of the game; someone disconnected by two immortals in
    # the same 1/10th of a second is caught here. -gg
    if d.connected in (CON_DISCONNECT, CON_CLOSE):
        send_to_char(g, ch, "They're already being disconnected.\r\n")
    else:
        # Remember that we can disconnect people not in the game and that rather confuses the code when it expected
        # there to be a character context.
        if d.connected == CON_PLAYING:
            d.connected = CON_DISCONNECT
        else:
            d.connected = CON_CLOSE
        send_to_char(g, ch, "Connection #{:d} closed.\r\n", num_to_dc)
        mud_log("(GC) Connection closed by {}.", char_get_name(ch))


@ported("do_wizlock")
def do_wizlock(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if not arg:
        if g.circle_restrict == 0:
            send_to_char(g, ch, "The game is currently completely open.\r\n")
        elif g.circle_restrict == 1:
            send_to_char(g, ch, "The game is currently closed to new players.\r\n")
        else:
            send_to_char(g, ch, "Only level {:d} and above may enter the game currently.\r\n", g.circle_restrict)
        return

    value = parse_int(arg)
    if value < 0 or value > 101:
        send_to_char(g, ch, "Invalid wizlock value.\r\n")
        return
    g.circle_restrict = value
    name = char_get_name(ch)
    if value == 0:
        send_to_char(g, ch, "The game is now completely open.\r\n")
        send_to_all(g, str_format("@RWIZLOCK@D: @WThe game has been completely opened by @C{}@W.@n", name))
        mud_log("WIZLOCK: The game has been completely opened by {}.", name)
    elif value == 1:
        send_to_char(g, ch, "The game is now closed to new players.\r\n")
        send_to_all(g, str_format("@RWIZLOCK@D: @WThe game is now closed to new players by @C{}@W.@n", name))
        mud_log("WIZLOCK: The game is now closed to new players by {}.", name)
    elif value == 101:
        send_to_char(g, ch, "The game is now closed to non-imms.\r\n")
        send_to_all(g, str_format("@RWIZLOCK@D: @WThe game is now closed to non-imms by @C{}@W.@n", name))
        mud_log("WIZLOCK: The game is now closed to non-imms by {}.", name)
    else:
        send_to_char(g, ch, "Only level {:d}+ may enter the game now.\r\n", value)
        send_to_all(
            g, str_format("@RWIZLOCK@D: @WLevel {:d}+ only can enter the game now, thanks to @C{}@W.@n", value, name)
        )
        mud_log("WIZLOCK: Level {:d}+ only can enter the game now, thanks to {}.", value, name)


@ported("do_saveall")
def do_saveall(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_get_admlevel(ch) < ADMLVL_BUILDER:
        send_to_char(g, ch, "You are not holy enough to use this privelege.\n\r")
    else:
        save_all(g)
        House_save_all(g)
        send_to_char(g, ch, "World and house files saved.\n\r")


@ported("do_wizupdate")
def do_wizupdate(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    run_autowiz(g)
    send_to_char(g, ch, "Wizlists updated.\n\r")

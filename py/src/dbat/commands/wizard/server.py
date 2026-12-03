"""God commands that control the server, as libs/dbat/src/commands/wizard/server.cpp: lag, shutdown, copyover, dc,
wizlock, saveall and wizupdate.

Running a copyover (which hands the connections to a new process) and saving the world's OLC files raise until the
networking and OLC parts they need are ported (P6)."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dbat.commands.base import Command, Name
from dbat.consts import (
    FASTBOOT_FILE,
    KILLSCRIPT_FILE,
    PAUSE_FILE,
    PULSE_1SEC,
    AdminLevel,
    ConnectionState,
    Position,
)
from dbat.db.disabled import do_disable
from dbat.db.etc.bans import do_ban, do_unban
from dbat.db.text.textfiles import do_reboot
from dbat.io.paths import touch
from dbat.net.copyover import execute_copyover, game_info
from dbat.net.messages import send_to_all
from dbat.olc.genolc import save_all
from dbat.systems.local_limits import run_autowiz
from dbat.util.args import take_arg
from dbat.util.formatting import str_format
from dbat.util.log import mud_log
from dbat.util.stringutils import is_abbrev, parse_int, str_eq_nocase
lazy from dbat.db.house import House_save_all

__all__ = ["CmdCopyover", "CmdDc", "CmdLag", "CmdSaveall", "CmdShutdown", "CmdWizlock", "CmdWizupdate"]


class CmdLag(Command):
    names = (Name("lag", "la"),)
    min_position = Position.RESTING
    min_admin = AdminLevel.GREATER_GOD

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, rest = take_arg(argument)
        arg2, rest = take_arg(rest)
        if not arg or not arg2:
            ch.send("Syntax: lag (target) (number of seconds)\r\n")
            return

        num = parse_int(arg2)
        if num <= 0 or num > 5:
            ch.send("Keep it between 1 to 5 seconds please.\r\n")
            return

        found = False
        for d in g.each_connection():
            who = d.character
            if (
                who is None or not who.display_name() or not str_eq_nocase(who.display_name(), arg)
            ):  # or still at the login menus
                continue
            if who.admlevel > ch.admlevel:
                ch.send("Sorry, you've been outranked.\r\n")
                continue
            who.wait = num * PULSE_1SEC
            found = True
        if not found:
            ch.send("That player isn't around.\r\n")


# What "shutdown <option>" announces and does: (option ("" for none), "(GC) <this> by <who>.", announced, the file
# left for autorun ("" for none), reboot)
_SHUTDOWN_MODES = (
    ("", "Shutdown", "Shutting down.\r\n", "", 0),
    ("reboot", "Reboot", "Rebooting.. come back in a minute or two.\r\n", FASTBOOT_FILE, 1),
    ("die", "Shutdown", "Shutting down for maintenance.\r\n", KILLSCRIPT_FILE, 0),
    ("now", "Shutdown NOW", "Rebooting.. come back in a minute or two.\r\n", "", 2),  # do not autosave olc
    ("pause", "Shutdown", "Shutting down for maintenance.\r\n", PAUSE_FILE, 0),
)


class CmdShutdown(Command):
    names = ("shutdown", "shutdow")
    min_admin = AdminLevel.IMPLEMENTOR
    # shutdow takes the abbreviations: only the whole word shuts down

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if self.name != self.key():
            ch.send("If you want to shut something down, say so!\r\n")
            return
        arg, _ = take_arg(argument)

        mode = next((m for m in _SHUTDOWN_MODES if (not m[0] if not arg else str_eq_nocase(arg, m[0]))), None)
        if mode is None:
            ch.send("Unknown shutdown option.\r\n")
            return
        _, logged, announced, touched, reboot = mode
        mud_log("(GC) {} by {}.", logged, ch.display_name())
        send_to_all(g, announced)
        if touched:
            touch(touched)
        g.circle_shutdown = 1
        if reboot:
            g.circle_reboot = reboot


class CmdCopyover(Command):
    """(c) 1996-97 Erwin S. Andreasen <erwin@pip.dknet.dk>"""

    names = ("copyover",)
    min_admin = AdminLevel.GOD

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)
        if not arg:
            execute_copyover(g)
            return
        if is_abbrev(arg, "cancel") or is_abbrev(arg, "stop"):
            if not g.copyover_timer:
                ch.send("A timed copyover has not been started!\r\n")
            else:
                g.copyover_timer = 0
                game_info(g, "Copyover cancelled")
        elif is_abbrev(arg, "help"):
            ch.send("COPYOVER\r\n\r\n")
            ch.send(
                "Usage: @ycopyover@n           - Perform an immediate copyover\r\n       @ycopyover <seconds>@n - Start a timed copyover\r\n       @ycopyover cancel@n    - Stop a timed copyover\r\n\r\n"
            )
            ch.send("A timed copyover will produce an automatic warning when it starts, and then\r\n")
            ch.send("every minute.  During the last minute, there will be more frequent warnings.\r\n")
        else:
            secs = parse_int(arg)
            if not secs or secs < 0:
                ch.send("Type @ycopyover help@n for usage info.")
            else:
                g.copyover_timer = secs
                mud_log("-- Timed Copyover started by {} - {:d} seconds until copyover --", ch.display_name(), secs)
                if secs >= 60:
                    if secs % 60:
                        game_info(
                            g,
                            str_format(
                                "A copyover will be performed in {:d} minutes and {:d} seconds.",
                                g.copyover_timer // 60,
                                g.copyover_timer % 60,
                            ),
                        )
                    else:
                        game_info(
                            g,
                            str_format(
                                "A copyover will be performed in {:d} minute{}.",
                                g.copyover_timer // 60,
                                "s" if g.copyover_timer // 60 > 1 else "",
                            ),
                        )
                else:
                    game_info(g, str_format("A copyover will be performed in {:d} seconds.", g.copyover_timer))


class CmdDc(Command):
    names = ("dc",)
    min_admin = AdminLevel.GOD

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)
        num_to_dc = parse_int(arg)
        if not num_to_dc:
            ch.send("Usage: DC <user number> (type USERS for a list)\r\n")
            return
        d = next((conn for conn in g.each_connection() if conn.desc_num == num_to_dc), None)
        if d is None:
            ch.send("No such connection.\r\n")
            return
        if d.character is not None and d.character.admlevel >= ch.admlevel:
            if not ch.can_see(d.character):
                ch.send("No such connection.\r\n")
            else:
                ch.send("Umm.. maybe that's not such a good idea...\r\n")
            return

        # CON_DISCONNECT closes an in-game socket, CON_CLOSE one out of the game; someone disconnected by two immortals in
        # the same 1/10th of a second is caught here. -gg
        if d.connected in (ConnectionState.DISCONNECT, ConnectionState.CLOSE):
            ch.send("They're already being disconnected.\r\n")
        else:
            # Remember that we can disconnect people not in the game and that rather confuses the code when it expected
            # there to be a character context.
            if d.connected == ConnectionState.PLAYING:
                d.connected = ConnectionState.DISCONNECT
            else:
                d.connected = ConnectionState.CLOSE
            ch.send("Connection #{:d} closed.\r\n", num_to_dc)
            mud_log("(GC) Connection closed by {}.", ch.display_name())


class CmdWizlock(Command):
    names = ("wizlock",)
    min_admin = AdminLevel.IMMORTAL

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if not arg:
            if g.circle_restrict == 0:
                ch.send("The game is currently completely open.\r\n")
            elif g.circle_restrict == 1:
                ch.send("The game is currently closed to new players.\r\n")
            else:
                ch.send("Only level {:d} and above may enter the game currently.\r\n", g.circle_restrict)
            return

        value = parse_int(arg)
        if value < 0 or value > 101:
            ch.send("Invalid wizlock value.\r\n")
            return
        g.circle_restrict = value
        name = ch.display_name()
        if value == 0:
            ch.send("The game is now completely open.\r\n")
            send_to_all(g, str_format("@RWIZLOCK@D: @WThe game has been completely opened by @C{}@W.@n", name))
            mud_log("WIZLOCK: The game has been completely opened by {}.", name)
        elif value == 1:
            ch.send("The game is now closed to new players.\r\n")
            send_to_all(g, str_format("@RWIZLOCK@D: @WThe game is now closed to new players by @C{}@W.@n", name))
            mud_log("WIZLOCK: The game is now closed to new players by {}.", name)
        elif value == 101:
            ch.send("The game is now closed to non-imms.\r\n")
            send_to_all(g, str_format("@RWIZLOCK@D: @WThe game is now closed to non-imms by @C{}@W.@n", name))
            mud_log("WIZLOCK: The game is now closed to non-imms by {}.", name)
        else:
            ch.send("Only level {:d}+ may enter the game now.\r\n", value)
            send_to_all(
                g,
                str_format("@RWIZLOCK@D: @WLevel {:d}+ only can enter the game now, thanks to @C{}@W.@n", value, name),
            )
            mud_log("WIZLOCK: Level {:d}+ only can enter the game now, thanks to {}.", value, name)


class CmdSaveall(Command):
    names = ("saveall",)
    min_admin = AdminLevel.BUILDER

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if ch.admlevel < AdminLevel.BUILDER:
            ch.send("You are not holy enough to use this privelege.\n\r")
        else:
            save_all(g)
            House_save_all(g)
            ch.send("World and house files saved.\n\r")


class CmdWizupdate(Command):
    names = ("wizupdate",)
    min_admin = AdminLevel.IMPLEMENTOR

    def execute(self) -> None:
        g, ch = self.g, self.ch
        run_autowiz(g)
        ch.send("Wizlists updated.\n\r")


class CmdBan(Command):
    names = ("ban",)
    min_admin = AdminLevel.VICE_ADMIN

    def execute(self) -> None:
        do_ban(self.g, self.ch, self.args)


class CmdUnban(Command):
    names = ("unban",)
    min_admin = AdminLevel.GREATER_GOD

    def execute(self) -> None:
        do_unban(self.g, self.ch, self.args)


class CmdDisable(Command):
    names = (Name("disable", "disa"),)
    min_admin = AdminLevel.VICE_ADMIN

    def execute(self) -> None:
        do_disable(self.g, self.ch, self.args)


class CmdReload(Command):
    names = ("reload",)
    min_admin = AdminLevel.GREATER_GOD

    def execute(self) -> None:
        do_reboot(self.g, self.ch, self.args)

"""Help, commands, toggles, colour, history, time and weather, as libs/dbat/src/commands/informative/help.cpp (split
from act.informative.c)."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

import time
from typing import ClassVar

from dbat.commands.base import Command, Name
from dbat.commands.cmdargs import Rejected
from dbat.consts import (
    C_ON,
    HIST_ALL,
    HIST_LENGTH,
    LOG_NRM,
    NUM_HIST,
    AdminFlag,
    AdminLevel,
    FindFlag,
    Position,
    PrefFlag,
    history_types,
    month_name,
    weekdays,
)
from dbat.db.disabled import check_disabled
from dbat.entities import Character
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.game_world import game_now
from dbat.name_table import name_table
from dbat.structs import GameWorld
from dbat.systems.search import search_target
from dbat.util.args import skip_spaces, take_arg, take_word
from dbat.util.formatting import printf_digits, str_format
from dbat.util.log import mudlog
from dbat.util.screen import COLOR_LEV
from dbat.util.stringutils import compare_nocase_n, levenshtein_distance, search_block, until_nul

__all__ = [
    "CmdBook",
    "CmdClear",
    "CmdColor",
    "CmdCommands",
    "CmdCredits",
    "CmdHandbook",
    "CmdHelp",
    "CmdHistory",
    "CmdImmlist",
    "CmdImotd",
    "CmdMotd",
    "CmdSocials",
    "CmdTime",
    "CmdToggle",
    "CmdVersion",
    "CmdWeather",
    "CmdWhoami",
    "CmdWizhelp",
    "CommandList",
    "TextPage",
    "add_history",
    "search_help",
]


def _ordinal_suffix(n: int) -> str:
    """1st, 2nd, 3rd, 4th ... 11th, 12th, 13th ... 21st"""
    if n % 100 // 10 == 1:
        return "th"
    return {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")


class CmdTime(Command):
    names = ("time",)

    def execute(self) -> None:
        g, ch = self.g, self.ch
        t = g.time_info
        day = t.day + 1  # day in [1..30]
        weekday = day % 6  # 30 days in a month, 6 days a week

        ch.send(
            "It is {:d} o'clock {}, on {}.\r\n",
            12 if t.hours % 12 == 0 else t.hours % 12,
            "PM" if t.hours >= 12 else "AM",
            weekdays[weekday],
        )
        ch.send("The {:d}{} Day of the {}, Year {:d}.\r\n", day, _ordinal_suffix(day), month_name[t.month], t.year)


_SKY_LOOK = ("cloudless", "cloudy", "rainy", "lit by flashes of lightning")


class CmdWeather(Command):
    names = ("weather",)
    min_position = Position.RESTING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        w = g.weather_info
        if ch.is_outside():
            ch.send(
                "The sky is {} and {}.\r\n",
                _SKY_LOOK[w.sky],
                "you feel a warm wind from south" if w.change >= 0 else "your foot tells you bad weather is due",
            )
            if has_flag(ch, AdminFlag.KNOWWEATHER):
                ch.send(
                    "Pressure: {:d} (change: {:d}), Sky: {:d} ({})\r\n", w.pressure, w.change, w.sky, _SKY_LOOK[w.sky]
                )
        else:
            ch.send("You have no feeling about the weather at all.\r\n")


def search_help(g: GameWorld, argument: str, level: int) -> int | None:
    """The help entry for argument (a binary search of the sorted table, then back to the first that matches, then on
    past those above level), or None."""
    table = g.help_table
    n = len(argument)
    bot = 0
    top = len(table) - 1

    while bot <= top:
        mid = (bot + top) // 2
        chk = compare_nocase_n(argument, table[mid].keywords, n)
        if not chk:
            while mid > 0 and not compare_nocase_n(argument, table[mid - 1].keywords, n):
                mid -= 1
            while level < table[mid].min_level and mid < (bot + top) // 2:
                mid += 1
            if compare_nocase_n(argument, table[mid].keywords, n):
                break
            return mid
        if chk > 0:
            bot = mid + 1
        else:
            top = mid - 1
    return None


class CmdHelp(Command):
    names = (Name("help", "h"),)

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if ch.desc is None:
            return

        text = skip_spaces(argument)

        if not g.help_table:
            ch.send("No help available.\r\n")
            return

        if not text:
            ch.send(g.help if ch.admlevel < AdminLevel.IMMORTAL else g.ihelp)
            return

        text = text.replace(" ", "-")

        topic = search_help(g, until_nul(text), ch.admlevel)
        if topic is None:
            ch.send("There is no help on that word.\r\n")
            if ch.admlevel < AdminLevel.GOD:
                mudlog(
                    g,
                    LOG_NRM,
                    max(AdminLevel.IMPLEMENTOR, 0 if ch.is_npc() else ch.invis_level),
                    True,
                    "{} tried to get help on {}",
                    ch.display_name(),
                    text,
                )
            # the entries ch may read that start with the same letter and are within two edits of it
            found = False
            for entry in g.help_table:
                if entry.min_level > ch.admlevel or text[0] != (entry.keywords[:1] or "\0"):
                    continue
                if levenshtein_distance(text, entry.keywords) > 2:
                    continue
                if not found:
                    ch.send("\r\nDid you mean:\r\n")
                found = True
                ch.send("  {}\r\n", entry.keywords)
            return
        if g.help_table[topic].min_level > ch.admlevel:
            ch.send("There is no help on that word.\r\n")
            return
        buf = "@b~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~@n\n"
        buf += g.help_table[topic].entry
        buf += "@b~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~@n\n"
        if ch.admlevel >= AdminLevel.IMMORTAL:
            buf += str_format("@WHelp File Level@w: @D(@R{:d}@D)@n\n", g.help_table[topic].min_level)
        ch.send(buf)


class TextPage(Command):
    """Shows one of the fixed text files: the world's attribute named by page."""

    priority = 10
    page: ClassVar[str] = ""

    def execute(self) -> None:
        self.ch.send(getattr(self.g, self.page))


class CmdCredits(TextPage):
    names = (Name("credits", "cred"),)
    page = "credits"


class CmdBook(TextPage):
    names = (Name("book", "boo"),)
    min_position = Position.SLEEPING
    min_admin = AdminLevel.IMMORTAL
    page = "info"


class CmdImmlist(TextPage):
    names = (Name("immlist", "imm"), "wizlist")
    page = "wizlist"  # both names show the wizlist, as the C++'s table has it


class CmdHandbook(TextPage):
    names = (Name("handbook", "handb"),)
    min_admin = AdminLevel.IMMORTAL
    page = "handbook"


class CmdMotd(TextPage):
    names = ("motd",)
    page = "motd"


class CmdImotd(TextPage):
    names = ("imotd",)
    priority = 15  # over immlist, for "im"
    min_admin = AdminLevel.IMMORTAL
    page = "imotd"


class CmdClear(TextPage):
    names = (Name("clear", "cle"), "cls")

    def execute(self) -> None:
        self.ch.send("\033[H\033[J")


class CmdVersion(TextPage):
    names = (Name("version", "ver"),)

    def execute(self) -> None:
        pass


class CmdWhoami(TextPage):
    names = ("whoami",)

    def execute(self) -> None:
        self.ch.send("{}\r\n", self.ch.display_name())


_CTYPES = name_table(("off", "on"))  # by C_OFF and C_ON


class CmdColor(Command):
    names = (Name("color", "col"),)

    def execute(self) -> None:
        ch, argument = self.ch, self.args
        arg, _ = take_word(argument)

        tp = -1 if not arg else search_block(arg, _CTYPES.names, False)
        if tp == -1:
            ch.send("Usage: color [ off | on ]\r\n")
            return
        set_flag(ch, PrefFlag.COLOR, tp == C_ON)
        ch.send("Your color is now @o{}@n.\r\n", _CTYPES[tp])


def _onoff(a: bool) -> str:
    return "ON" if a else "OFF"


def _yesno(a: bool) -> str:
    return "YES" if a else "NO"


class CmdToggle(Command):
    names = ("toggle",)

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if ch.is_npc():
            return

        def on(flag: PrefFlag) -> bool:
            return has_flag(ch, flag)

        wimp = "OFF" if ch.wimp_level == 0 else str_format("{:<3}", printf_digits(ch.wimp_level, 3))

        if ch.admlevel:
            ch.send(
                "      Buildwalk: {:<3}    Clear Screen in OLC: {:<3}\r\n",
                _onoff(on(PrefFlag.BUILDWALK)),
                _onoff(on(PrefFlag.CLS)),
            )
            ch.send(
                "      No Hassle: {:<3}          Holylight: {:<3}         Room Flags: {:<3}\r\n",
                _onoff(on(PrefFlag.NOHASSLE)),
                _onoff(on(PrefFlag.HOLYLIGHT)),
                _onoff(on(PrefFlag.ROOMFLAGS)),
            )

        ch.send(
            "Hit Pnt Display: {:<3}         Brief Mode: {:<3}     Summon Protect: {:<3}\r\n   Move Display: {:<3}       Compact Mode: {:<3}           On Quest: {:<3}\r\n    Exp Display: {:<3}             NoTell: {:<3}       Repeat Comm.: {:<3}\r\n     Ki Display: {:<3}               Deaf: {:<3}         Wimp Level: {:<3}\r\n Gossip Channel: {:<3}    Auction Channel: {:<3}      Grats Channel: {:<3}\r\n      Auto Loot: {:<3}          Auto Gold: {:<3}        Color Level: {}\r\n     Auto Split: {:<3}           Auto Sac: {:<3}           Auto Mem: {:<3}\r\n     View Order: {:<3}        Auto Assist: {:<3}     Auto Show Exit: {:<3}\r\n    TNL Display: {:<3}    ",
            _onoff(on(PrefFlag.DISPHP)),
            _onoff(on(PrefFlag.BRIEF)),
            _onoff(not on(PrefFlag.SUMMONABLE)),
            _onoff(on(PrefFlag.DISPMOVE)),
            _onoff(on(PrefFlag.COMPACT)),
            _yesno(on(PrefFlag.QUEST)),
            _onoff(on(PrefFlag.DISPEXP)),
            _onoff(on(PrefFlag.NOTELL)),
            _yesno(not on(PrefFlag.NOREPEAT)),
            _onoff(on(PrefFlag.DISPKI)),
            _yesno(on(PrefFlag.DEAF)),
            wimp,
            _onoff(not on(PrefFlag.NOGOSS)),
            _onoff(not on(PrefFlag.NOAUCT)),
            _onoff(not on(PrefFlag.NOGRATZ)),
            _onoff(on(PrefFlag.AUTOLOOT)),
            _onoff(on(PrefFlag.AUTOGOLD)),
            _CTYPES[COLOR_LEV(g, ch)],
            _onoff(on(PrefFlag.AUTOSPLIT)),
            _onoff(on(PrefFlag.AUTOSAC)),
            _onoff(on(PrefFlag.AUTOMEM)),
            _onoff(on(PrefFlag.VIEWORDER)),
            _onoff(on(PrefFlag.AUTOASSIST)),
            _onoff(on(PrefFlag.AUTOEXIT)),
            _onoff(on(PrefFlag.DISPTNL)),
        )

        if g.config_info.play.enable_compression:
            ch.send("    Compression: {:<3}\r\n", _onoff(not on(PrefFlag.NOCOMPRESS)))


class CommandList(Command):
    """Lists the commands someone can use (or the socials, or the admin commands)."""

    socials: ClassVar[bool] = False
    wizhelp: ClassVar[bool] = False

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)
        vict = ch

        if arg:
            who = self.find_char(search_target(arg), FindFlag.CHAR_WORLD, "Who is that?\r\n")
            if not isinstance(who, Rejected) and who.is_npc():
                who = Rejected("Who is that?\r\n")
            if self.reject(who):
                return
            vict = who
            if ch.total_level() < vict.total_level():
                ch.send("You can't see the commands of people above your level.\r\n")
                return

        socials = self.socials
        wizhelp = self.wizhelp

        ch.send(
            "The following {}{} are available to {}:\r\n",
            "privileged " if wizhelp else "",
            "socials" if socials else "commands",
            "you" if vict is ch else vict.display_name(),
        )

        no = 1
        for e in g.commands.listing:
            if e.min_level < 0 or vict.total_level() < e.min_level:
                continue
            if vict.admlevel < e.min_admin:
                continue
            if (e.min_admin >= AdminLevel.IMMORTAL) != wizhelp:
                continue
            if not wizhelp and socials != (e.data is not None):
                continue

            label = str_format("({})", e.name) if check_disabled(g, e) else e.name
            ch.send("{:<11}{}", label, "\r\n" if no % 7 == 0 else "")
            no += 1

        if no % 7 != 1:
            ch.send("\r\n")


class CmdCommands(CommandList):
    names = (Name("commands", "com"),)


class CmdSocials(CommandList):
    names = ("socials",)
    socials = True


class CmdWizhelp(CommandList):
    names = ("wizhelp",)
    min_position = Position.SLEEPING
    min_admin = AdminLevel.IMMORTAL
    wizhelp = True


class CmdHistory(Command):
    names = (Name("history", "hist"),)

    def execute(self) -> None:
        ch, argument = self.ch, self.args
        arg, _ = take_arg(argument)

        type_ = search_block(arg, history_types.names, False)
        if not arg or type_ < 0:
            ch.send("Usage: history <")
            for i in range(NUM_HIST):
                shown = i != 3 or ch.admlevel >= AdminLevel.IMMORTAL  # the fourth is for immortals
                if shown:
                    ch.send(" {} ", history_types[i])
                if i + 1 == NUM_HIST:
                    ch.send(">\r\n")
                elif shown:
                    ch.send("|")
            return

        ps = ch.player_data("comm_hist")
        history = ps.comm_hist[type_] if ps is not None else None
        if not history or not history[0]:
            ch.send("You have no history in that channel.\r\n")
            return
        for line in history:
            ch.send(line)


def add_history(g: GameWorld, ch: Character, text: str, type_: int) -> None:
    """text, stamped with the hour and minute (local time, as localtime() gives it), added to ch's history of that
    type and to the whole of it."""
    if ch.is_npc() or ch.player_specials is None:
        return
    history = ch.player_specials.comm_hist[type_]
    now = time.localtime(game_now(g))
    history.append(str_format("{:02d}:{:02d} {}", now.tm_hour, now.tm_min, text))
    while len(history) > HIST_LENGTH:
        history.pop(0)
    # add this history message to ALL
    if type_ != HIST_ALL:
        add_history(g, ch, text, HIST_ALL)

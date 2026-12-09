"""Help, commands, toggles, colour, history, time and weather, as libs/dbat/src/commands/informative/help.cpp (split
from act.informative.c)."""

from __future__ import annotations

import time
from typing import ClassVar

from dbat.commands.base import Command, Name
from dbat.commands.cmdargs import Rejected
from dbat.consts import (
    C_ON,
    HIST_LENGTH,
    AdminFlag,
    AdminLevel,
    FindFlag,
    History,
    LogLevel,
    Position,
    PrefFlag,
    month_name,
    weekdays,
)
from dbat.entities import Character
from dbat.entities.flags import has_flag, set_flag
from dbat.name_table import NameTable
from dbat.structs import GameWorld
from dbat.systems.disabled import check_disabled
from dbat.systems.search import SearchTarget
from dbat.util.args import skip_spaces, take_arg, take_word
from dbat.util.formatting import printf_digits
from dbat.util.log import mudlog
from dbat.util.screen import COLOR_LEV
from dbat.util.stringutils import levenshtein_distance, search_block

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
            f"It is {12 if t.hours % 12 == 0 else t.hours % 12} o'clock {'PM' if t.hours >= 12 else 'AM'}, on "
            f"{weekdays[weekday]}.\r\n"
        )
        ch.send(f"The {day}{_ordinal_suffix(day)} Day of the {month_name[t.month]}, Year {t.year}.\r\n")


class CmdWeather(Command):
    names = ("weather",)
    min_position = Position.RESTING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        w = g.weather_info
        if ch.is_outside():
            ch.send(
                f"The sky is {w.sky.look} and "
                f"{'you feel a warm wind from south' if w.change >= 0 else 'your foot tells you bad weather is due'}"
                ".\r\n"
            )
            if has_flag(ch, AdminFlag.KNOWWEATHER):
                ch.send(f"Pressure: {w.pressure} (change: {w.change}), Sky: {w.sky.id} ({w.sky.look})\r\n")
        else:
            ch.send("You have no feeling about the weather at all.\r\n")


def search_help(g: GameWorld, argument: str, level: int) -> int | None:
    """The help entry for argument (a binary search of the sorted table, then back to the first that matches, then on
    past those above level), or None."""
    table = g.help_table
    want = argument.lower()

    def heads(i: int) -> str:
        """The start of entry i's keywords, as long as argument, lowered."""
        return table[i].keywords[: len(want)].lower()

    bot = 0
    top = len(table) - 1
    while bot <= top:
        mid = (bot + top) // 2
        if heads(mid) == want:
            while mid > 0 and heads(mid - 1) == want:
                mid -= 1
            while level < table[mid].min_level and mid < (bot + top) // 2:
                mid += 1
            if heads(mid) != want:
                break
            return mid
        if want > heads(mid):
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

        topic = search_help(g, text, ch.admlevel)
        if topic is None:
            ch.send("There is no help on that word.\r\n")
            if ch.admlevel < AdminLevel.GOD:
                mudlog(
                    g,
                    LogLevel.NORMAL,
                    max(AdminLevel.IMPLEMENTOR, 0 if ch.is_npc() else ch.invis_level),
                    True,
                    f"{ch.display_name()} tried to get help on {text}",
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
                ch.send(f"  {entry.keywords}\r\n")
            return
        if g.help_table[topic].min_level > ch.admlevel:
            ch.send("There is no help on that word.\r\n")
            return
        buf = "@b~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~@n\n"
        buf += g.help_table[topic].entry
        buf += "@b~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~@n\n"
        if ch.admlevel >= AdminLevel.IMMORTAL:
            buf += f"@WHelp File Level@w: @D(@R{g.help_table[topic].min_level}@D)@n\n"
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
        self.ch.send(f"{self.ch.display_name()}\r\n")


_CTYPES = NameTable(("off", "on"))  # by C_OFF and C_ON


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
        ch.send(f"Your color is now @o{_CTYPES[tp]}@n.\r\n")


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

        wimp = "OFF" if ch.wimp_level == 0 else f"{printf_digits(ch.wimp_level, 3):<3}"

        if ch.admlevel:
            ch.send(
                f"      Buildwalk: {_onoff(on(PrefFlag.BUILDWALK)):<3}    Clear Screen in OLC: "
                f"{_onoff(on(PrefFlag.CLS)):<3}\r\n"
            )
            ch.send(
                f"      No Hassle: {_onoff(on(PrefFlag.NOHASSLE)):<3}          Holylight: "
                f"{_onoff(on(PrefFlag.HOLYLIGHT)):<3}         Room Flags: {_onoff(on(PrefFlag.ROOMFLAGS)):<3}\r\n"
            )

        ch.send(
            f"Hit Pnt Display: {_onoff(on(PrefFlag.DISPHP)):<3}         Brief Mode: {_onoff(on(PrefFlag.BRIEF)):<3}    "
            f" Summon Protect: {_onoff(not on(PrefFlag.SUMMONABLE)):<3}\r\n   Move Display: "
            f"{_onoff(on(PrefFlag.DISPMOVE)):<3}       Compact Mode: {_onoff(on(PrefFlag.COMPACT)):<3}           On "
            f"Quest: {_yesno(on(PrefFlag.QUEST)):<3}\r\n    Exp Display: {_onoff(on(PrefFlag.DISPEXP)):<3}             "
            f"NoTell: {_onoff(on(PrefFlag.NOTELL)):<3}       Repeat Comm.: {_yesno(not on(PrefFlag.NOREPEAT)):<3}\r\n  "
            f"   Ki Display: {_onoff(on(PrefFlag.DISPKI)):<3}               Deaf: {_yesno(on(PrefFlag.DEAF)):<3}       "
            f"  Wimp Level: {wimp:<3}\r\n Gossip Channel: {_onoff(not on(PrefFlag.NOGOSS)):<3}    Auction Channel: "
            f"{_onoff(not on(PrefFlag.NOAUCT)):<3}      Grats Channel: {_onoff(not on(PrefFlag.NOGRATZ)):<3}\r\n      "
            f"Auto Loot: {_onoff(on(PrefFlag.AUTOLOOT)):<3}          Auto Gold: {_onoff(on(PrefFlag.AUTOGOLD)):<3}     "
            f"   Color Level: {_CTYPES[COLOR_LEV(ch)]}\r\n     Auto Split: {_onoff(on(PrefFlag.AUTOSPLIT)):<3}         "
            f"  Auto Sac: {_onoff(on(PrefFlag.AUTOSAC)):<3}           Auto Mem: {_onoff(on(PrefFlag.AUTOMEM)):<3}\r\n  "
            f"   View Order: {_onoff(on(PrefFlag.VIEWORDER)):<3}        Auto Assist: "
            f"{_onoff(on(PrefFlag.AUTOASSIST)):<3}     Auto Show Exit: {_onoff(on(PrefFlag.AUTOEXIT)):<3}\r\n    TNL "
            f"Display: {_onoff(on(PrefFlag.DISPTNL)):<3}    "
        )

        if g.config_info.play.enable_compression:
            ch.send(f"    Compression: {_onoff(not on(PrefFlag.NOCOMPRESS)):<3}\r\n")


class CommandList(Command):
    """Lists the commands someone can use (or the socials, or the admin commands)."""

    socials: ClassVar[bool] = False
    wizhelp: ClassVar[bool] = False

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)
        vict = ch

        if arg:
            who = self.find_char(SearchTarget(arg), FindFlag.CHAR_WORLD, "Who is that?\r\n")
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
            f"The following {'privileged ' if wizhelp else ''}{'socials' if socials else 'commands'} are available to "
            f"{'you' if vict is ch else vict.display_name()}:\r\n"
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

            label = f"({e.name})" if check_disabled(g, e) else e.name
            ch.send(f"{label:<11}{'\r\n' if no % 7 == 0 else ''}")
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

        type_ = History.find(arg)
        if type_ is None:
            ch.send("Usage: history <")
            for i in History:
                shown = i is not History.WIZNET or ch.admlevel >= AdminLevel.IMMORTAL
                if shown:
                    ch.send(f" {i.label} ")
                if i is list(History)[-1]:
                    ch.send(">\r\n")
                elif shown:
                    ch.send("|")
            return

        ps = ch.player_data("comm_hist")
        history = ps.comm_hist.get(type_) if ps is not None else None
        if not history or not history[0]:
            ch.send("You have no history in that channel.\r\n")
            return
        for line in history:
            ch.send(line)


def add_history(ch: Character, text: str, type_: History) -> None:
    """text, stamped with the hour and minute (local time, as localtime() gives it), added to ch's history of that
    type and to the whole of it."""
    g = ch.world
    if ch.is_npc() or ch.player_specials is None:
        return
    history = ch.player_specials.comm_hist.setdefault(type_, [])
    now = time.localtime(g.now())
    history.append(f"{now.tm_hour:02}:{now.tm_min:02} {text}")
    while len(history) > HIST_LENGTH:
        history.pop(0)
    # add this history message to ALL
    if type_ != History.ALL:
        add_history(ch, text, History.ALL)

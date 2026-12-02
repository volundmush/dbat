"""God communication and news commands, as libs/dbat/src/commands/wizard/comm.cpp: news, newsedit, echo (emote and
smote), send, syslog, gecho, ginfo, poofset and wiznet.

Writing news opens the text editor, which raises until it is ported (P6)."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from typing import ClassVar

from dbat.commands.base import Command, Name
from dbat.commands.informative.help import add_history
from dbat.commands.informative.rp import readIntro
from dbat.consts import (
    CON_NEWSEDIT,
    CON_PLAYING,
    HIST_WIZNET,
    MAX_NAME_LENGTH,
    NEWS_FILE,
    PULSE_1SEC,
    AdminLevel,
    FindFlag,
    PlayerFlag,
    Position,
    PrefFlag,
    act_to,
)
from dbat.entities import Character
from dbat.entities.character_utils import (
    send_to_imm,
)
from dbat.entities.characters import desc_is_playing
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.game_world import game_now
from dbat.entities.iterate import room_people
from dbat.io.load_error import load_error
from dbat.io.reader import fields, line_cursor, text_reader
from dbat.name_table import name_table
from dbat.net.messages import act, act_target
from dbat.olc.improved_edit import send_editor_help
from dbat.structs import GameWorld, player_special_data
from dbat.systems.search import search_target
from dbat.util.args import skip_spaces, take_arg, take_word
from dbat.util.asserts import nn
from dbat.util.ctype import is_alpha, is_digit
from dbat.util.formatting import printf_width, str_format
from dbat.util.log import mud_log
from dbat.util.stringutils import (
    CAP,
    delete_doubledollar,
    is_number,
    parse_int,
    search_block,
    search_replace,
    str_eq_nocase,
)
lazy from dbat.olc.modify import string_write, text_slot

__all__ = [
    "CmdEcho",
    "CmdEmote",
    "CmdGecho",
    "CmdInfo",
    "CmdNews",
    "CmdNewsedit",
    "CmdPoofin",
    "CmdPoofout",
    "CmdSend",
    "CmdSmote",
    "CmdSyslog",
    "CmdWiznet",
    "EchoBase",
    "PoofSet",
]

_NEWS_SYNTAX = "Syntax: news (number | list)\r\n"


def _news_heading(line: str) -> tuple[int, str] | None:
    """An entry's heading, "#<number> <title>", read as sscanf()'s "#%d %50[0-9a-zA-Z,.!' ]" read it: its number and
    title (up to 50 letters, digits, spaces and ",.!'"; "" if it has none), or None if it has no number."""
    if not line.startswith("#"):
        return None
    heading = fields(line[1:])
    nr = heading.number(0)
    if heading.count != 1:
        return None
    rest = skip_spaces(heading.rest)
    length = 0
    while (
        length < len(rest)
        and length < 50
        and (is_alpha(rest[length]) or is_digit(rest[length]) or rest[length] in ",.!' ")
    ):
        length += 1
    return nr, rest[:length]


def _read_news_entry(file: text_reader, lookup: int) -> str | None:
    """The entry numbered lookup in the news file, as shown: its heading, then its text with repeated lines left out;
    None if it isn't there."""
    title = ""
    lines = line_cursor(file)
    lastline = ""
    buf: str | None = None
    done, first = False, True

    while not lines.eof and not done:
        lines.next()
        heading = _news_heading(lines.line)
        if heading is None or heading[0] != lookup:
            continue
        nr, got = heading
        if got:
            title = got
        buf = str_format(
            "@w--------------------------------------------------------------\n@cNum@W: @D(@G{:>3d}@D)                @cTitle@W: @g{:<50}@n\n",
            nr,
            title,
        )
        while not lines.eof and not done:
            lines.next()
            line = lines.line
            if line[:1] == "#":
                done = True
            elif first:
                first = False
                buf += str_format("{}\n@w--------------------------------------------------------------\n", line)
                lastline = line
            elif not str_eq_nocase(line, lastline):
                buf += str_format("{}\n", line)
                lastline = line
    return buf


def _list_news(file: text_reader) -> tuple[int, str]:
    """The headings of the news file's entries, and how many there are"""
    title = ""
    lines = line_cursor(file)
    entries = 0
    buf = ""

    while not lines.eof:
        lines.next()
        if lines.line[:1] != "#":
            continue
        entries += 1
        heading = _news_heading(lines.line)
        if heading is None:
            continue
        nr, got = heading
        if got:
            title = got
        if not buf:
            buf = "@wNews Entries (Newest at the bottom, to read an entry use 'news (number)')\n"
        buf += str_format("@D[@cNum@W: @D(@G{:>3d}@D) @cTitle@W: @g{:<50}@D]@n\n", nr, title)
    return entries, buf


def _next_news_number(file: text_reader) -> int:
    """The number the next news entry takes, or 0 if the file's numbering is broken"""
    lines = line_cursor(file)
    entries = lastentry = 0

    while not lines.eof:
        lines.next()
        if lines.line[:1] != "#":
            continue
        entries += 1
        heading = _news_heading(lines.line)
        if heading is not None:
            lastentry = heading[0]
    if lastentry:
        return lastentry + 1
    return 1 if entries == 0 else 0


def _named_in(g: GameWorld, ch: Character, text: str) -> tuple[Character | None, str]:
    """The first other person in the room the text names as "*Name" (or by the name ch knows them by), and that name
    (capitalised: CAP() changes it in place)"""
    name = ""
    for vict in room_people(g, ch.in_room):
        if vict is ch:
            continue
        name = CAP(str_format("*{}", vict.display_name()))
        if name in text:
            return vict, name
        if not vict.is_npc() and readIntro(ch, vict) == 1:
            name = CAP(str_format("*{}", ch.introduced_name(vict)))
            if name in text:
                return vict, name
    return None, name


def _emote_markup(buf: str, named: Character | None, name: str) -> str:
    """An emote's text, with its markup turned to act()'s"""
    buf = search_replace(buf, "#", "$n")
    buf = search_replace(buf, "&1", "'@C")
    buf = search_replace(buf, "&2", "@w'")
    if named is not None:
        buf = search_replace(buf, name, "$N")
    return buf


def _announce(g: GameWorld, ch: Character, argument: str, before: str, after: str) -> None:
    """text to everyone playing, between before and after, and to ch unless they don't want it repeated"""
    text = delete_doubledollar(skip_spaces(argument))
    if not text:
        ch.send("That must be a mistake...\r\n")
        return
    for pt in g.each_connection():
        if desc_is_playing(pt) and pt.character is not None and pt.character is not ch:
            pt.character.send("{}{}{}\r\n", before, text, after)
    if not ch.is_npc() and has_flag(ch, PrefFlag.NOREPEAT):
        ch.send(g.config_info.play.OK)
    else:
        ch.send("{}{}{}\r\n", before, text, after)


_LOGTYPES = name_table(("off", "brief", "normal", "complete"))


class CmdNews(Command):
    """Read the news entry"""

    names = ("news",)
    min_position = Position.SLEEPING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if ch.is_npc():
            return

        arg, _ = take_arg(argument)
        if not arg:
            ch.send(_NEWS_SYNTAX)
            return

        lookup = parse_int(arg)
        try:
            fl = text_reader.open(NEWS_FILE)
        except load_error:
            mud_log("SYSERR: opening news file for reading")
            return

        if lookup > 0:
            buf = _read_news_entry(fl, lookup)
            if buf is None:
                ch.send("That news entry does not exist.\r\n")
                return
            ch.send("{}\r\n", buf)
            ch.lastpl = game_now(g)
            ch.wait = PULSE_1SEC
            return
        if not str_eq_nocase(arg, "list"):
            ch.send(_NEWS_SYNTAX)
            return
        entries, buf = _list_news(fl)
        if entries <= 0:
            ch.send("The news file is empty right now.\r\n")
            return
        ch.lastpl = game_now(g)
        ch.wait = PULSE_1SEC
        ch.send(buf)


class CmdNewsedit(Command):
    """Write the news entry"""

    names = (Name("newsedit", "newsedi"),)
    min_position = Position.SLEEPING
    min_admin = AdminLevel.IMMORTAL

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if ch.admlevel < AdminLevel.IMMORTAL or ch.is_npc():
            return

        if not argument:
            ch.send("Syntax: newsedit (title)\r\n")
            return
        if len(argument) > 50:
            ch.send("Limit of 50 characters for title.\r\n")
            return
        if "#" in argument:
            ch.send("# is a forbidden character for news entries as it is used by the file system.\r\n")
            return

        try:
            fl = text_reader.open(NEWS_FILE)
        except load_error:
            mud_log("SYSERR: Couldn't open news file for reading")
            return
        lookup = _next_news_number(fl)
        if not lookup:
            send_to_imm(g, "ERROR: News file entries are disorganized. Report to Iovan for analysis.\r\n")
            return

        act(g, "$n begins to edit the news.", True, ch, None, None, act_target(act_to.room))
        ch.send("@D----------------------=[@GNews Edit@D]=----------------------@n\n")
        ch.send(" @RRemember that using # in newsedit is not possible. That\n")
        ch.send("character will be eaten because it is required for the news\n")
        ch.send("file as a delimiter. Also if you want to create an empty line\n")
        ch.send("between paragraphs you will need to enter a single space and\n")
        ch.send("not just push enter. Happy editing!@n\n")
        ch.send("@D---------------------------------------------------------@n\n")
        d = nn(ch.desc)
        send_editor_help(g, d)
        d.newsbuf = skip_spaces(argument)
        g.TOP_OF_NEWS = lookup
        g.LASTNEWS = lookup
        d.draft = ""
        string_write(d, text_slot(d, "draft"), 2000, 0)
        d.connected = CON_NEWSEDIT


class EchoBase(Command):
    """Echo, emote and smote: text shown to the room, where it may name someone there."""

    unnamed: ClassVar[bool] = False  # the room is told who did it, when the text doesn't name them (#)

    def compose(self, text: str, tch: Character | None, name: str) -> str:
        """What the room sees of text, which names tch (as name)."""
        return text

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        text = skip_spaces(argument)
        if not text:
            ch.send("Yes.. but what?\r\n")
            return

        tch, name = _named_in(g, ch, text)
        buf = self.compose(text, tch, name)
        if not ch.is_npc() and has_flag(ch, PrefFlag.NOREPEAT):
            ch.send(g.config_info.play.OK)
        if self.unnamed and "#" not in text:
            act(
                g,
                str_format(
                    "@D(@GOOC@W: @gSmote by user {}@D)@n", ch.display_name() if ch.is_npc() else ch.account_name()
                ),
                False,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
        if tch is None:
            act(g, buf, False, ch, None, None, act_target(act_to.actor))
            act(g, buf, False, ch, None, None, act_target(act_to.room))
            return
        act(g, buf, False, ch, None, tch, act_target(act_to.actor))
        act(g, buf, False, ch, None, tch, act_target(act_to.notvict))
        buf = search_replace(buf, "$N", "you")
        act(g, buf, False, ch, None, tch, act_target(act_to.vict))


class CmdEcho(EchoBase):
    names = (Name("echo", "ec"),)
    min_position = Position.SLEEPING
    min_admin = AdminLevel.IMMORTAL


class CmdEmote(EchoBase):
    names = (Name("emote", "em"), ":")
    min_position = Position.RESTING
    min_level = 1

    def compose(self, text: str, tch: Character | None, name: str) -> str:
        return _emote_markup("$n " + text, tch, name)


class CmdSmote(EchoBase):
    names = (Name("smote", "sm"),)
    min_position = Position.RESTING
    min_level = 1
    unnamed = True

    def compose(self, text: str, tch: Character | None, name: str) -> str:
        buf = _emote_markup(text, tch, name)
        if tch is None and "*" in buf:
            buf = search_replace(buf, "*", "")
        return buf


class CmdSend(Command):
    names = ("send",)
    min_position = Position.SLEEPING
    min_admin = AdminLevel.GOD

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, rest = take_word(argument)
        buf = skip_spaces(rest)

        if not arg:
            ch.send("Send what to who?\r\n")
            return
        vict = self.find_char(search_target(arg), FindFlag.CHAR_WORLD, g.config_info.play.NOPERSON)
        if self.reject(vict):
            return
        vict.send("{}\r\n", buf)
        if has_flag(ch, PrefFlag.NOREPEAT):
            ch.send("Sent.\r\n")
        else:
            ch.send("You send '{}' to {}.\r\n", buf, vict.display_name())


class CmdSyslog(Command):
    names = ("syslog",)
    min_admin = AdminLevel.IMMORTAL

    def execute(self) -> None:
        ch, argument = self.ch, self.args
        arg, _ = take_arg(argument)
        if not arg:
            ch.send(
                "Your syslog is currently {}.\r\n",
                _LOGTYPES[(1 if has_flag(ch, PrefFlag.LOG1) else 0) + (2 if has_flag(ch, PrefFlag.LOG2) else 0)],
            )
            return
        tp = search_block(arg, _LOGTYPES, False)
        if tp == -1:
            ch.send("Usage: syslog { Off | Brief | Normal | Complete }\r\n")
            return
        set_flag(ch, PrefFlag.LOG1, (tp & 1) != 0)
        set_flag(ch, PrefFlag.LOG2, (tp & 2) != 0)
        ch.send("Your syslog is now {}.\r\n", _LOGTYPES[tp])


class CmdGecho(Command):
    names = ("gecho",)
    min_admin = AdminLevel.BUILDER

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        _announce(g, ch, argument, "", "")


class CmdInfo(Command):
    names = ("info",)
    min_admin = AdminLevel.IMMORTAL

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        _announce(g, ch, argument, "@D[@GINFO@D] @g", "@n")


class PoofSet(Command):
    """Sets what the room sees when an immortal comes or goes."""

    priority = 10

    def set_to(self, specials: player_special_data, text: str) -> None:
        raise NotImplementedError

    def execute(self) -> None:
        if self.ch.is_npc():
            return
        self.set_to(nn(self.ch.player_specials), skip_spaces(self.args))
        self.ch.send(self.g.config_info.play.OK)


class CmdPoofin(PoofSet):
    names = (Name("poofin", "poofi"),)
    min_admin = AdminLevel.IMMORTAL

    def set_to(self, specials: player_special_data, text: str) -> None:
        specials.poofin = text


class CmdPoofout(PoofSet):
    names = (Name("poofout", "poofo"),)
    min_admin = AdminLevel.IMMORTAL

    def set_to(self, specials: player_special_data, text: str) -> None:
        specials.poofout = text


class CmdWiznet(Command):
    names = (Name("wiznet", "wiz"), ";")
    priority = 20
    min_admin = AdminLevel.IMMORTAL

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        emote = False
        level = AdminLevel.IMMORTAL

        msg = delete_doubledollar(skip_spaces(argument))  # what's left to send

        if not msg:
            ch.send(
                "Usage: wiznet <text> | #<level> <text> | *<emotetext> |\r\n        wiznet @<level> *<emotetext> | wiz @\r\n"
            )
            return
        if msg[0] in "*#":
            emote = msg[0] == "*"
            after = msg[1:]
            peeked, _ = take_arg(after)
            if is_number(peeked):  # fill words are passed over here, but not in the level taken below
                number, after = take_word(after)
                msg = skip_spaces(after)
                level = max(parse_int(number), AdminLevel.IMMORTAL)
                if level > ch.admlevel:
                    ch.send("You can't wizline above your own level.\r\n")
                    return
            elif emote:
                msg = msg[1:]
        elif msg[0] == "@":
            ch.send("God channel status:\r\n")
            for d in g.each_connection():
                if (
                    d.connected != CON_PLAYING
                    or d.character is None
                    or d.character.admlevel < AdminLevel.IMMORTAL
                    or not ch.can_see(d.character)
                ):
                    continue
                ch.send("  {}{}{}{}\r\n", printf_width(d.character.display_name(), MAX_NAME_LENGTH, True), " (Writing)" if has_flag(d.character, PlayerFlag.WRITING) else "", " (Writing mail)" if has_flag(d.character, PlayerFlag.MAILING) else "", " (Offline)" if has_flag(d.character, PrefFlag.NOWIZ) else "")  # fmt: skip
            return
        elif msg[0] == "\\":
            msg = msg[1:]
        if has_flag(ch, PrefFlag.NOWIZ):
            ch.send("You are offline!\r\n")
            return
        said = skip_spaces(msg)
        if not said:
            ch.send("Don't bother the gods like that!\r\n")
            return

        level_tag = str_format("<@C{:d}@D> ", level) if level > AdminLevel.IMMORTAL else ""
        seen = str_format("@c{}@D: {}@G{}{}@n\r\n", ch.display_name(), level_tag, "<--- " if emote else "", said)
        unseen = str_format("@cSomeone@D: {}@G{}{}@n\r\n", level_tag, "<--- " if emote else "", said)

        for d in g.each_connection():
            who = d.character
            if (not desc_is_playing(d) or who is None or who.admlevel < level or has_flag(who, PrefFlag.NOWIZ)
                    or has_flag(who, PlayerFlag.MAILING)  # quirk: reads MAILING (WRITING | MAILING, 4 | 5), meant WRITING or MAILING
                    or (d is ch.desc and has_flag(who, PrefFlag.NOREPEAT))):  # fmt: skip
                continue
            line = seen if who.can_see(ch) else unseen
            who.send(line)
            add_history(g, who, line, HIST_WIZNET)

        if has_flag(ch, PrefFlag.NOREPEAT):
            ch.send(g.config_info.play.OK)

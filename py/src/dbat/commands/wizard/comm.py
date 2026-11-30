"""God communication and news commands, as libs/dbat/src/commands/wizard/comm.cpp: news, newsedit, echo (emote and
smote), send, syslog, gecho, ginfo, poofset and wiznet.

Writing news opens the text editor, which raises until it is ported (P6)."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dbat.commands.cmdargs import find_char, reject
from dbat.commands.command import ported
from dbat.commands.informative.help import add_history
from dbat.commands.informative.rp import readIntro
from dbat.consts import (
    ADMLVL_IMMORT,
    CON_NEWSEDIT,
    CON_PLAYING,
    HIST_WIZNET,
    MAX_NAME_LENGTH,
    NEWS_FILE,
    PULSE_1SEC,
    SCMD_EMOTE,
    SCMD_POOFIN,
    SCMD_POOFOUT,
    SCMD_SMOTE,
    act_to,
    find_flag,
    player_flag,
    pref_flag,
)
from dbat.entities.accessors import char_get_admlevel, char_get_desc, char_get_in_room, char_set_lastpl, char_set_wait
from dbat.entities.character_utils import (
    char_can_see,
    char_get_name,
    char_get_user,
    char_is_npc,
    char_plr_flagged,
    char_prf_flagged,
    char_prf_set,
    get_i_name,
    send_to_char,
    send_to_imm,
)
from dbat.entities.characters import desc_is_playing
from dbat.entities.game_world import game_now
from dbat.entities.iterate import each_desc, room_people
from dbat.io.load_error import load_error
from dbat.io.reader import fields, line_cursor, text_reader
from dbat.name_table import name_table
from dbat.net.messages import act, act_target
from dbat.olc.improved_edit import send_editor_help
from dbat.structs import GameWorld, char_data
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
    "do_echo",
    "do_gecho",
    "do_ginfo",
    "do_news",
    "do_newsedit",
    "do_poofset",
    "do_send",
    "do_syslog",
    "do_wiznet",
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


def _named_in(g: GameWorld, ch: char_data, text: str) -> tuple[char_data | None, str]:
    """The first other person in the room the text names as "*Name" (or by the name ch knows them by), and that name
    (capitalised: CAP() changes it in place)"""
    name = ""
    for vict in room_people(g, char_get_in_room(ch)):
        if vict is ch:
            continue
        name = CAP(str_format("*{}", char_get_name(vict)))
        if name in text:
            return vict, name
        if not char_is_npc(vict) and readIntro(ch, vict) == 1:
            name = CAP(str_format("*{}", get_i_name(ch, vict)))
            if name in text:
                return vict, name
    return None, name


def _emote_markup(buf: str, named: char_data | None, name: str) -> str:
    """An emote's text, with its markup turned to act()'s"""
    buf = search_replace(buf, "#", "$n")
    buf = search_replace(buf, "&1", "'@C")
    buf = search_replace(buf, "&2", "@w'")
    if named is not None:
        buf = search_replace(buf, name, "$N")
    return buf


def _announce(g: GameWorld, ch: char_data, argument: str, before: str, after: str) -> None:
    """text to everyone playing, between before and after, and to ch unless they don't want it repeated"""
    text = delete_doubledollar(skip_spaces(argument))
    if not text:
        send_to_char(g, ch, "That must be a mistake...\r\n")
        return
    for pt in each_desc(g):
        if desc_is_playing(pt) and pt.character is not None and pt.character is not ch:
            send_to_char(g, pt.character, "{}{}{}\r\n", before, text, after)
    if not char_is_npc(ch) and char_prf_flagged(g, ch, pref_flag.norepeat):
        send_to_char(g, ch, g.config_info.play.OK)
    else:
        send_to_char(g, ch, "{}{}{}\r\n", before, text, after)


_LOGTYPES = name_table(("off", "brief", "normal", "complete"))


@ported("do_news")
def do_news(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """Read the news entry"""
    if char_is_npc(ch):
        return

    arg, _ = take_arg(argument)
    if not arg:
        send_to_char(g, ch, _NEWS_SYNTAX)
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
            send_to_char(g, ch, "That news entry does not exist.\r\n")
            return
        send_to_char(g, ch, "{}\r\n", buf)
        char_set_lastpl(ch, game_now(g))
        char_set_wait(ch, PULSE_1SEC)
        return
    if not str_eq_nocase(arg, "list"):
        send_to_char(g, ch, _NEWS_SYNTAX)
        return
    entries, buf = _list_news(fl)
    if entries <= 0:
        send_to_char(g, ch, "The news file is empty right now.\r\n")
        return
    char_set_lastpl(ch, game_now(g))
    char_set_wait(ch, PULSE_1SEC)
    send_to_char(g, ch, buf)


@ported("do_newsedit")
def do_newsedit(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """Write the news entry"""
    if char_get_admlevel(ch) < 1 or char_is_npc(ch):
        return

    if not argument:
        send_to_char(g, ch, "Syntax: newsedit (title)\r\n")
        return
    if len(argument) > 50:
        send_to_char(g, ch, "Limit of 50 characters for title.\r\n")
        return
    if "#" in argument:
        send_to_char(g, ch, "# is a forbidden character for news entries as it is used by the file system.\r\n")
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
    send_to_char(g, ch, "@D----------------------=[@GNews Edit@D]=----------------------@n\n")
    send_to_char(g, ch, " @RRemember that using # in newsedit is not possible. That\n")
    send_to_char(g, ch, "character will be eaten because it is required for the news\n")
    send_to_char(g, ch, "file as a delimiter. Also if you want to create an empty line\n")
    send_to_char(g, ch, "between paragraphs you will need to enter a single space and\n")
    send_to_char(g, ch, "not just push enter. Happy editing!@n\n")
    send_to_char(g, ch, "@D---------------------------------------------------------@n\n")
    d = nn(char_get_desc(ch))
    send_editor_help(g, d)
    d.newsbuf = skip_spaces(argument)
    g.TOP_OF_NEWS = lookup
    g.LASTNEWS = lookup
    d.draft = ""
    string_write(d, text_slot(d, "draft"), 2000, 0)
    d.connected = CON_NEWSEDIT


@ported("do_echo")
def do_echo(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    text = skip_spaces(argument)
    if not text:
        send_to_char(g, ch, "Yes.. but what?\r\n")
        return

    tch, name = _named_in(g, ch, text)
    no_name = False

    if subcmd == SCMD_SMOTE:
        no_name = "#" not in text
        buf = _emote_markup(text, tch, name)
        if tch is None and "*" in buf:
            buf = search_replace(buf, "*", "")
    elif subcmd == SCMD_EMOTE:
        buf = _emote_markup("$n " + text, tch, name)
    else:
        buf = text
    if not char_is_npc(ch) and char_prf_flagged(g, ch, pref_flag.norepeat):
        send_to_char(g, ch, g.config_info.play.OK)
    if no_name:
        act(
            g,
            str_format(
                "@D(@GOOC@W: @gSmote by user {}@D)@n", char_get_name(ch) if char_is_npc(ch) else char_get_user(ch)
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


@ported("do_send")
def do_send(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, rest = take_word(argument)
    buf = skip_spaces(rest)

    if not arg:
        send_to_char(g, ch, "Send what to who?\r\n")
        return
    vict = find_char(g, ch, search_target(arg), find_flag.char_world, g.config_info.play.NOPERSON)
    if reject(vict, g, ch):
        return
    send_to_char(g, vict, "{}\r\n", buf)
    if char_prf_flagged(g, ch, pref_flag.norepeat):
        send_to_char(g, ch, "Sent.\r\n")
    else:
        send_to_char(g, ch, "You send '{}' to {}.\r\n", buf, char_get_name(vict))


@ported("do_syslog")
def do_syslog(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)
    if not arg:
        send_to_char(
            g,
            ch,
            "Your syslog is currently {}.\r\n",
            _LOGTYPES[
                (1 if char_prf_flagged(g, ch, pref_flag.log1) else 0)
                + (2 if char_prf_flagged(g, ch, pref_flag.log2) else 0)
            ],
        )
        return
    tp = search_block(arg, _LOGTYPES, False)
    if tp == -1:
        send_to_char(g, ch, "Usage: syslog { Off | Brief | Normal | Complete }\r\n")
        return
    char_prf_set(g, ch, pref_flag.log1, (tp & 1) != 0)
    char_prf_set(g, ch, pref_flag.log2, (tp & 2) != 0)
    send_to_char(g, ch, "Your syslog is now {}.\r\n", _LOGTYPES[tp])


@ported("do_gecho")
def do_gecho(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    _announce(g, ch, argument, "", "")


@ported("do_ginfo")
def do_ginfo(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    _announce(g, ch, argument, "@D[@GINFO@D] @g", "@n")


@ported("do_poofset")
def do_poofset(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch):
        return
    specials = nn(ch.player_specials)
    if subcmd == SCMD_POOFIN:
        specials.poofin = skip_spaces(argument)
    elif subcmd == SCMD_POOFOUT:
        specials.poofout = skip_spaces(argument)
    else:
        return
    send_to_char(g, ch, g.config_info.play.OK)


@ported("do_wiznet")
def do_wiznet(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    emote = False
    level = ADMLVL_IMMORT

    msg = delete_doubledollar(skip_spaces(argument))  # what's left to send

    if not msg:
        send_to_char(
            g,
            ch,
            "Usage: wiznet <text> | #<level> <text> | *<emotetext> |\r\n        wiznet @<level> *<emotetext> | wiz @\r\n",
        )
        return
    if msg[0] in "*#":
        emote = msg[0] == "*"
        after = msg[1:]
        peeked, _ = take_arg(after)
        if is_number(peeked):  # fill words are passed over here, but not in the level taken below
            number, after = take_word(after)
            msg = skip_spaces(after)
            level = max(parse_int(number), ADMLVL_IMMORT)
            if level > char_get_admlevel(ch):
                send_to_char(g, ch, "You can't wizline above your own level.\r\n")
                return
        elif emote:
            msg = msg[1:]
    elif msg[0] == "@":
        send_to_char(g, ch, "God channel status:\r\n")
        for d in each_desc(g):
            if (
                d.connected != CON_PLAYING
                or d.character is None
                or char_get_admlevel(d.character) < ADMLVL_IMMORT
                or not char_can_see(g, ch, d.character)
            ):
                continue
            send_to_char(g, ch, "  {}{}{}{}\r\n", printf_width(char_get_name(d.character), MAX_NAME_LENGTH, True),
                         " (Writing)" if char_plr_flagged(d.character, player_flag.writing) else "",
                         " (Writing mail)" if char_plr_flagged(d.character, player_flag.mailing) else "",
                         " (Offline)" if char_prf_flagged(g, d.character, pref_flag.nowiz) else "")  # fmt: skip
        return
    elif msg[0] == "\\":
        msg = msg[1:]
    if char_prf_flagged(g, ch, pref_flag.nowiz):
        send_to_char(g, ch, "You are offline!\r\n")
        return
    said = skip_spaces(msg)
    if not said:
        send_to_char(g, ch, "Don't bother the gods like that!\r\n")
        return

    level_tag = str_format("<@C{:d}@D> ", level) if level > ADMLVL_IMMORT else ""
    seen = str_format("@c{}@D: {}@G{}{}@n\r\n", char_get_name(ch), level_tag, "<--- " if emote else "", said)
    unseen = str_format("@cSomeone@D: {}@G{}{}@n\r\n", level_tag, "<--- " if emote else "", said)

    for d in each_desc(g):
        who = d.character
        if (not desc_is_playing(d) or who is None or char_get_admlevel(who) < level or char_prf_flagged(g, who, pref_flag.nowiz)
                or char_plr_flagged(who, player_flag.mailing)  # quirk: reads MAILING (WRITING | MAILING, 4 | 5), meant WRITING or MAILING
                or (d is char_get_desc(ch) and char_prf_flagged(g, who, pref_flag.norepeat))):  # fmt: skip
            continue
        line = seen if char_can_see(g, who, ch) else unseen
        send_to_char(g, who, line)
        add_history(g, who, line, HIST_WIZNET)

    if char_prf_flagged(g, ch, pref_flag.norepeat):
        send_to_char(g, ch, g.config_info.play.OK)

"""Help, commands, toggles, colour, history, time and weather, as libs/dbat/src/commands/informative/help.cpp (split
from act.informative.c)."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

import time

import dbat.consts as c
from dbat.commands.cmdargs import Rejected, find_char, reject
from dbat.commands.command import acmd, ported
from dbat.consts import (
    ADMLVL_IMMORT,
    ADMLVL_IMPL,
    C_ON,
    HIST_ALL,
    HIST_LENGTH,
    LOG_NRM,
    NUM_HIST,
    SCMD_SOCIALS,
    SCMD_WIZHELP,
    admin_flag,
    find_flag,
    history_types,
    month_name,
    pref_flag,
    weekdays,
)
from dbat.db.disabled import check_disabled
from dbat.entities.accessors import (
    char_get_admlevel,
    char_get_desc,
    char_get_invis_level,
    char_get_wimp_level,
    char_set_lastpl,
    ps_of,
)
from dbat.entities.character_utils import (
    char_adm_flagged,
    char_get_level,
    char_get_name,
    char_is_npc,
    char_is_outside,
    char_prf_flagged,
    char_prf_set,
    send_to_char,
)
from dbat.entities.game_world import game_now
from dbat.name_table import name_table
from dbat.structs import GameWorld, char_data
from dbat.systems.search import search_target
from dbat.util.args import skip_spaces, take_arg, take_word
from dbat.util.cint import cdiv, cmod
from dbat.util.formatting import printf_digits, str_format
from dbat.util.log import mud_log, mudlog
from dbat.util.screen import COLOR_LEV
from dbat.util.stringutils import compare_nocase_n, levenshtein_distance, search_block, until_nul

__all__ = [
    "add_history",
    "do_color",
    "do_commands",
    "do_gen_ps",
    "do_help",
    "do_history",
    "do_time",
    "do_toggle",
    "do_weather",
    "search_help",
    "sort_commands",
]


def _ordinal_suffix(n: int) -> str:
    """1st, 2nd, 3rd, 4th ... 11th, 12th, 13th ... 21st"""
    if cdiv(cmod(n, 100), 10) == 1:
        return "th"
    return {1: "st", 2: "nd", 3: "rd"}.get(cmod(n, 10), "th")


@ported("do_time")
def do_time(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    t = g.time_info
    day = t.day + 1  # day in [1..30]
    weekday = cmod(day, 6)  # 30 days in a month, 6 days a week

    send_to_char(
        g,
        ch,
        "It is {:d} o'clock {}, on {}.\r\n",
        12 if cmod(t.hours, 12) == 0 else cmod(t.hours, 12),
        "PM" if t.hours >= 12 else "AM",
        weekdays[weekday],
    )
    send_to_char(
        g, ch, "The {:d}{} Day of the {}, Year {:d}.\r\n", day, _ordinal_suffix(day), month_name[t.month], t.year
    )


_SKY_LOOK = ("cloudless", "cloudy", "rainy", "lit by flashes of lightning")


@ported("do_weather")
def do_weather(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    w = g.weather_info
    if char_is_outside(g, ch):
        send_to_char(
            g,
            ch,
            "The sky is {} and {}.\r\n",
            _SKY_LOOK[w.sky],
            "you feel a warm wind from south" if w.change >= 0 else "your foot tells you bad weather is due",
        )
        if char_adm_flagged(ch, admin_flag.knowweather):
            send_to_char(
                g,
                ch,
                "Pressure: {:d} (change: {:d}), Sky: {:d} ({})\r\n",
                w.pressure,
                w.change,
                w.sky,
                _SKY_LOOK[w.sky],
            )
    else:
        send_to_char(g, ch, "You have no feeling about the weather at all.\r\n")


def search_help(g: GameWorld, argument: str, level: int) -> int | None:
    """The help entry for argument (a binary search of the sorted table, then back to the first that matches, then on
    past those above level), or None."""
    table = g.help_table
    n = len(argument)
    bot = 0
    top = len(table) - 1

    while bot <= top:
        mid = cdiv(bot + top, 2)
        chk = compare_nocase_n(argument, table[mid].keywords, n)
        if not chk:
            while mid > 0 and not compare_nocase_n(argument, table[mid - 1].keywords, n):
                mid -= 1
            while level < table[mid].min_level and mid < cdiv(bot + top, 2):
                mid += 1
            if compare_nocase_n(argument, table[mid].keywords, n):
                break
            return mid
        if chk > 0:
            bot = mid + 1
        else:
            top = mid - 1
    return None


@ported("do_help")
def do_help(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_get_desc(ch) is None:
        return

    text = skip_spaces(argument)

    if not g.help_table:
        send_to_char(g, ch, "No help available.\r\n")
        return

    if not text:
        send_to_char(g, ch, g.help if char_get_admlevel(ch) < ADMLVL_IMMORT else g.ihelp)
        return

    text = text.replace(" ", "-")

    topic = search_help(g, until_nul(text), char_get_admlevel(ch))
    if topic is None:
        send_to_char(g, ch, "There is no help on that word.\r\n")
        if char_get_admlevel(ch) < 3:
            mudlog(
                g,
                LOG_NRM,
                max(ADMLVL_IMPL, 0 if char_is_npc(ch) else char_get_invis_level(g, ch)),
                True,
                "{} tried to get help on {}",
                char_get_name(ch),
                text,
            )
        # the entries ch may read that start with the same letter and are within two edits of it
        found = False
        for entry in g.help_table:
            if entry.min_level > char_get_admlevel(ch) or text[0] != (entry.keywords[:1] or "\0"):
                continue
            if levenshtein_distance(text, entry.keywords) > 2:
                continue
            if not found:
                send_to_char(g, ch, "\r\nDid you mean:\r\n")
            found = True
            send_to_char(g, ch, "  {}\r\n", entry.keywords)
        return
    if g.help_table[topic].min_level > char_get_admlevel(ch):
        send_to_char(g, ch, "There is no help on that word.\r\n")
        return
    buf = "@b~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~@n\n"
    buf += g.help_table[topic].entry
    buf += "@b~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~@n\n"
    if char_get_admlevel(ch) > 0:
        buf += str_format("@WHelp File Level@w: @D(@R{:d}@D)@n\n", g.help_table[topic].min_level)
    send_to_char(g, ch, buf)


@ported("do_gen_ps")
def do_gen_ps(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """Shows one of the fixed text files (credits, news, motd, ...)"""
    match subcmd:
        case c.SCMD_CREDITS:
            send_to_char(g, ch, g.credits)
        case c.SCMD_NEWS:
            send_to_char(g, ch, g.news)
            char_set_lastpl(ch, game_now(g))
        case c.SCMD_INFO:
            send_to_char(g, ch, g.info)
        case c.SCMD_WIZLIST:
            send_to_char(g, ch, g.wizlist)
        case c.SCMD_IMMLIST:
            send_to_char(g, ch, g.immlist)
        case c.SCMD_HANDBOOK:
            send_to_char(g, ch, g.handbook)
        case c.SCMD_POLICIES:
            send_to_char(g, ch, str_format("--------------------\r\n{}\r\n--------------------\r\n", g.policies))
        case c.SCMD_MOTD:
            send_to_char(g, ch, g.motd)
        case c.SCMD_IMOTD:
            send_to_char(g, ch, g.imotd)
        case c.SCMD_CLEAR:
            send_to_char(g, ch, "\033[H\033[J")
        case c.SCMD_VERSION:
            pass
        case c.SCMD_WHOAMI:
            send_to_char(g, ch, "{}\r\n", char_get_name(ch))
        case _:
            mud_log("SYSERR: Unhandled case in do_gen_ps. ({:d})", subcmd)


_CTYPES = name_table(("off", "on"))  # by C_OFF and C_ON


@ported("do_color")
def do_color(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_word(argument)

    tp = -1 if not arg else search_block(arg, _CTYPES.names, False)
    if tp == -1:
        send_to_char(g, ch, "Usage: color [ off | on ]\r\n")
        return
    char_prf_set(g, ch, pref_flag.color, tp == C_ON)
    send_to_char(g, ch, "Your color is now @o{}@n.\r\n", _CTYPES[tp])


def _onoff(a: bool) -> str:
    return "ON" if a else "OFF"


def _yesno(a: bool) -> str:
    return "YES" if a else "NO"


@ported("do_toggle")
def do_toggle(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch):
        return

    def on(flag: pref_flag) -> bool:
        return char_prf_flagged(g, ch, flag)

    wimp = (
        "OFF" if char_get_wimp_level(g, ch) == 0 else str_format("{:<3}", printf_digits(char_get_wimp_level(g, ch), 3))
    )

    if char_get_admlevel(ch):
        send_to_char(
            g,
            ch,
            "      Buildwalk: {:<3}    Clear Screen in OLC: {:<3}\r\n",
            _onoff(on(pref_flag.buildwalk)),
            _onoff(on(pref_flag.cls)),
        )
        send_to_char(
            g,
            ch,
            "      No Hassle: {:<3}          Holylight: {:<3}         Room Flags: {:<3}\r\n",
            _onoff(on(pref_flag.nohassle)),
            _onoff(on(pref_flag.holylight)),
            _onoff(on(pref_flag.roomflags)),
        )

    send_to_char(
        g,
        ch,
        "Hit Pnt Display: {:<3}         Brief Mode: {:<3}     Summon Protect: {:<3}\r\n   Move Display: {:<3}       Compact Mode: {:<3}           On Quest: {:<3}\r\n    Exp Display: {:<3}             NoTell: {:<3}       Repeat Comm.: {:<3}\r\n     Ki Display: {:<3}               Deaf: {:<3}         Wimp Level: {:<3}\r\n Gossip Channel: {:<3}    Auction Channel: {:<3}      Grats Channel: {:<3}\r\n      Auto Loot: {:<3}          Auto Gold: {:<3}        Color Level: {}\r\n     Auto Split: {:<3}           Auto Sac: {:<3}           Auto Mem: {:<3}\r\n     View Order: {:<3}        Auto Assist: {:<3}     Auto Show Exit: {:<3}\r\n    TNL Display: {:<3}    ",
        _onoff(on(pref_flag.disphp)),
        _onoff(on(pref_flag.brief)),
        _onoff(not on(pref_flag.summonable)),
        _onoff(on(pref_flag.dispmove)),
        _onoff(on(pref_flag.compact)),
        _yesno(on(pref_flag.quest)),
        _onoff(on(pref_flag.dispexp)),
        _onoff(on(pref_flag.notell)),
        _yesno(not on(pref_flag.norepeat)),
        _onoff(on(pref_flag.dispki)),
        _yesno(on(pref_flag.deaf)),
        wimp,
        _onoff(not on(pref_flag.nogoss)),
        _onoff(not on(pref_flag.noauct)),
        _onoff(not on(pref_flag.nogratz)),
        _onoff(on(pref_flag.autoloot)),
        _onoff(on(pref_flag.autogold)),
        _CTYPES[COLOR_LEV(g, ch)],
        _onoff(on(pref_flag.autosplit)),
        _onoff(on(pref_flag.autosac)),
        _onoff(on(pref_flag.automem)),
        _onoff(on(pref_flag.vieworder)),
        _onoff(on(pref_flag.autoassist)),
        _onoff(on(pref_flag.autoexit)),
        _onoff(on(pref_flag.disptnl)),
    )

    if g.config_info.play.enable_compression:
        send_to_char(g, ch, "    Compression: {:<3}\r\n", _onoff(not on(pref_flag.nocompress)))


def sort_commands(g: GameWorld) -> None:
    """The order the commands are listed in, by their sort_as (RESERVED and the end marker left in place; stable, as
    glibc's qsort() sorted them)."""
    cmds = g.complete_cmd_info
    num_of_cmds = next(i for i, info in enumerate(cmds) if info.command == "\n") + 1  # with the end marker
    middle = sorted(range(1, num_of_cmds - 1), key=lambda a: cmds[a].sort_as)
    g.cmd_sort_info = [0, *middle, num_of_cmds - 1]


@ported("do_commands")
def do_commands(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)
    vict = ch

    if arg:
        who = find_char(g, ch, search_target(arg), find_flag.char_world, "Who is that?\r\n")
        if not isinstance(who, Rejected) and char_is_npc(who):
            who = Rejected("Who is that?\r\n")
        if reject(who, g, ch):
            return
        vict = who
        if char_get_level(ch) < char_get_level(vict):
            send_to_char(g, ch, "You can't see the commands of people above your level.\r\n")
            return

    socials = subcmd == SCMD_SOCIALS
    wizhelp = subcmd == SCMD_WIZHELP

    send_to_char(
        g,
        ch,
        "The following {}{} are available to {}:\r\n",
        "privileged " if wizhelp else "",
        "socials" if socials else "commands",
        "you" if vict is ch else char_get_name(vict),
    )

    sort_info = g.cmd_sort_info
    action = acmd("do_action")
    insult = acmd("do_insult")
    # in sorted order, from 1 to pass over 'RESERVED'
    no = 1
    cmd_num = 1
    while (g.complete_cmd_info[sort_info[cmd_num]].command[:1] or "\0") != "\n":
        info = g.complete_cmd_info[sort_info[cmd_num]]
        cmd_num += 1

        if info.minimum_level < 0 or char_get_level(vict) < info.minimum_level:
            continue
        if info.minimum_admlevel < 0 or char_get_admlevel(vict) < info.minimum_admlevel:
            continue
        if (info.minimum_admlevel >= ADMLVL_IMMORT) != wizhelp:
            continue
        if not wizhelp and socials != (info.command_pointer is action or info.command_pointer is insult):
            continue

        label = str_format("({})", info.command) if check_disabled(g, info) else info.command
        send_to_char(g, ch, "{:<11}{}", label, "\r\n" if no % 7 == 0 else "")
        no += 1

    if no % 7 != 1:
        send_to_char(g, ch, "\r\n")


@ported("do_history")
def do_history(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    type_ = search_block(arg, history_types.names, False)
    if not arg or type_ < 0:
        send_to_char(g, ch, "Usage: history <")
        for i in range(NUM_HIST):
            shown = i != 3 or char_get_admlevel(ch) >= 1  # the fourth is for immortals
            if shown:
                send_to_char(g, ch, " {} ", history_types[i])
            if i + 1 == NUM_HIST:
                send_to_char(g, ch, ">\r\n")
            elif shown:
                send_to_char(g, ch, "|")
        return

    ps = ps_of(g, ch, "comm_hist")
    history = ps.comm_hist[type_] if ps is not None else None
    if not history or not history[0]:
        send_to_char(g, ch, "You have no history in that channel.\r\n")
        return
    for line in history:
        send_to_char(g, ch, line)


def add_history(g: GameWorld, ch: char_data, text: str, type_: int) -> None:
    """text, stamped with the hour and minute (local time, as localtime() gives it), added to ch's history of that
    type and to the whole of it."""
    if char_is_npc(ch) or ch.player_specials is None:
        return
    history = ch.player_specials.comm_hist[type_]
    now = time.localtime(game_now(g))
    history.append(str_format("{:02d}:{:02d} {}", now.tm_hour, now.tm_min, text))
    while len(history) > HIST_LENGTH:
        history.pop(0)
    # add this history message to ALL
    if type_ != HIST_ALL:
        add_history(g, ch, text, HIST_ALL)

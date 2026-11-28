"""Who's about, as libs/dbat/src/commands/informative/who.cpp (split from act.informative.c): who, users, where,
finger, whois and toplist."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from dbat.commands.command import ported
from dbat.consts import (
    ADMLVL_GRGOD,
    ADMLVL_IMMORT,
    ADMLVL_IMPL,
    CON_AEDIT,
    CON_CEDIT,
    CON_HEDIT,
    CON_MEDIT,
    CON_OEDIT,
    CON_PLAYING,
    CON_REDIT,
    CON_SEDIT,
    CON_TEDIT,
    CON_TRIGEDIT,
    CON_ZEDIT,
    CURRENT_ERA,
    INTRO_FILE,
    LOG_NRM,
    SECS_PER_MUD_HOUR,
    SECS_PER_REAL_MIN,
    admin_flag,
    admin_level_names,
    aff_flag,
    connected_types,
    player_flag,
    pref_flag,
    room_flag,
)
from dbat.db.fileop import player_path
from dbat.db.players.accounts import readUserIndex
from dbat.db.players.pfile import load_char
from dbat.dg.dg_scripts import trig_get_vnum
from dbat.entities.accessors import (
    char_get_admlevel,
    char_get_alias,
    char_get_in_room,
    char_get_invis_level,
    char_get_script,
    char_get_timer,
    obj_get_carried_by,
    obj_get_in_obj,
    obj_get_in_room,
    obj_get_name,
    obj_get_proto_script,
    obj_get_script,
    obj_get_short_description,
    obj_get_worn_by,
)
from dbat.entities.character_utils import (
    char_adm_flagged,
    char_aff_flagged,
    char_can_see,
    char_can_see_obj,
    char_get_level,
    char_get_name,
    char_get_title,
    char_get_user,
    char_is_npc,
    char_pers,
    char_plr_flagged,
    char_prf_flagged,
    char_sensei_name,
    char_true_race_name,
    room_planet_zenith,
    send_to_char,
)
from dbat.entities.characters import clear_char, desc_is_playing
from dbat.entities.extract import free_char
from dbat.entities.iterate import each_char, each_desc, each_obj
from dbat.entities.room_utils import room_flagged, room_get_name, room_get_zone
from dbat.io.load_error import load_error
from dbat.io.reader import fields, scan_range, text_reader
from dbat.net.accounts import fingerUser
from dbat.structs import char_data, player_special_data
from dbat.systems.search import isname
from dbat.util.args import skip_spaces, take_arg, take_word
from dbat.util.cint import cdiv, nn
from dbat.util.formatting import str_format
from dbat.util.log import mudlog
from dbat.util.stringutils import asctime_text, str_eq_nocase, until_nul
from dbat.vnum import raw_or_none

if TYPE_CHECKING:
    from dbat.structs import GameWorld, descriptor_data, obj_data
    from dbat.vnum import room_vnum

__all__ = ["do_finger", "do_toplist", "do_users", "do_where", "do_who", "do_whois"]


@ported("do_finger")
def do_finger(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if not arg:
        send_to_char(g, ch, "What user are you wanting to look at?\r\n")
        return
    if not readUserIndex(arg):
        send_to_char(g, ch, "That user does not exist\r\n")
        return
    fingerUser(g, ch, arg)


# The ranks who lists, by admin level: the heading, and the least and most level.
_WHO_RANKS: tuple[tuple[str, int, int], ...] = (
    (
        "\r\n               @c------------  @D[    @gI@Gm@Wm@Do@Gr@Dt@Wa@Gl@gs   @D]  @c------------@n\r\n",
        ADMLVL_IMMORT,
        ADMLVL_IMPL,
    ),
    (
        "\r\n               @c------------  @D[     @DM@ro@Rr@wt@Ra@rl@Ds    ]  @c------------@n\r\n",
        0,
        ADMLVL_IMMORT - 1,
    ),
)


def _in_rank(tch: char_data, rank: tuple[str, int, int]) -> bool:
    return rank[1] <= char_get_admlevel(tch) <= rank[2]


def _player_of(d: descriptor_data) -> char_data | None:
    """The one playing through d, as who and users list them: the body left behind by one who has switched."""
    if not desc_is_playing(d):
        return None
    return d.original if d.original is not None else d.character


_EDIT_TAGS: dict[int, str] = {
    CON_OEDIT: " (O Edit)",
    CON_MEDIT: " (M Edit)",
    CON_ZEDIT: " (Z Edit)",
    CON_SEDIT: " (S Edit)",
    CON_REDIT: " (R Edit)",
    CON_TEDIT: " (T Edit)",
    CON_TRIGEDIT: " (T Edit)",
    CON_AEDIT: " (S Edit)",  # quirk: as shop editing
    CON_CEDIT: " (C Edit)",
    CON_HEDIT: " (H Edit)",
}

# A flag who tags a player with: the flag, the tag, and whether only immortals see it.
_WHO_FLAGS: tuple[tuple[pref_flag | player_flag, str, bool], ...] = (
    (pref_flag.deaf, " (DEAF)", False),
    (pref_flag.notell, " (NO TELL)", False),
    (pref_flag.nogoss, " (NO OOC)", False),
    (player_flag.noshout, " (MUTED)", False),
    (pref_flag.hide, " (WH)", False),
    (pref_flag.buildwalk, " (Buildwalking)", False),
    (pref_flag.afk, " (AFK)", False),
    (player_flag.fishing, " (@BFISHING@n)", True),
    (pref_flag.nowiz, " (NO WIZ)", False),
)


def _char_is_spoiled(ch: char_data) -> bool:
    return ch.time.played > 86400


def _who_line(g: GameWorld, ch: char_data, d: descriptor_data, tch: char_data) -> None:
    line_color = "@w"
    usr = str_format(
        "@W(@R{}@W){}",
        char_get_user(tch),
        "" if char_plr_flagged(tch, player_flag.biogr) else (" @R*@n" if _char_is_spoiled(tch) else ""),
    )
    send_to_char(
        g,
        ch,
        "{}               @D<@C{:<12}@D> {}@w{}",
        line_color,
        char_get_name(tch) if char_get_admlevel(ch) > 0 or char_get_admlevel(tch) > 0 else char_get_user(tch),
        usr if char_get_admlevel(ch) > 0 else "",
        line_color,
    )

    if char_get_admlevel(tch):
        send_to_char(g, ch, " ({})", admin_level_names[char_get_admlevel(tch)])
    if d.snooping is not None and d.snooping.character is not ch and char_get_admlevel(ch) >= 3:
        send_to_char(g, ch, " (Snoop: {})", char_get_name(nn(d.snooping.character)))
    if char_get_invis_level(g, tch):
        send_to_char(g, ch, " (i{:d})", char_get_invis_level(g, tch))
    elif char_aff_flagged(tch, aff_flag.invisible):
        send_to_char(g, ch, " (invis)")

    if char_plr_flagged(tch, player_flag.mailing):
        send_to_char(g, ch, " (mailing)")
    elif d.olc is not None:
        send_to_char(g, ch, " (OLC)")
    elif char_plr_flagged(tch, player_flag.writing):
        send_to_char(g, ch, " (writing)")
    if d.original is not None:
        send_to_char(g, ch, " (out of body)")

    tag = _EDIT_TAGS.get(d.connected)
    if tag is not None:
        send_to_char(g, ch, "{}", tag)
    for flag, tag, immortals_see_only in _WHO_FLAGS:
        has = char_prf_flagged(g, tch, flag) if isinstance(flag, pref_flag) else char_plr_flagged(tch, flag)
        if has and (not immortals_see_only or char_get_admlevel(ch) >= ADMLVL_IMMORT):
            send_to_char(g, ch, "{}", tag)
    send_to_char(g, ch, "@n\r\n")


@ported("do_who")
def do_who(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """Written by Rhade"""
    tmstr = asctime_text(g.PCOUNTDATE)

    def in_view(tch: char_data) -> bool:
        return char_can_see(g, ch, tch) and 0 <= char_get_level(tch) <= g.config_info.play.level_cap

    def hidden(tch: char_data) -> bool:
        return char_prf_flagged(g, tch, pref_flag.hide) and tch is not ch and char_get_admlevel(ch) < ADMLVL_IMMORT

    send_to_char(
        g,
        ch,
        "\r\n      @r{@b===============  @D[  @DD@wr@ca@Cg@Y(@R*@Y)@Wn@cB@Da@cl@Cl @DA@wd@cv@Ce@Wnt @DT@wr@cu@Ct@Wh@n  @D]  @b===============@r}      @n\r\n",
    )

    # how many each rank has to show, and how many hide from mortals
    hide = 0
    shown_in = [0] * len(_WHO_RANKS)
    for d in each_desc(g):
        tch = _player_of(d)
        if tch is None or not in_view(tch):
            continue
        if hidden(tch):
            hide += 1
            continue
        for i, rank in enumerate(_WHO_RANKS):
            if _in_rank(tch, rank):
                shown_in[i] += 1

    num_can_see = 0
    for i, rank in enumerate(_WHO_RANKS):
        if not shown_in[i]:
            continue
        send_to_char(g, ch, "{}", rank[0])
        for d in each_desc(g):
            tch = _player_of(d)
            if tch is None or not _in_rank(tch, rank) or not in_view(tch) or hidden(tch):
                continue
            num_can_see += 1
            _who_line(g, ch, d, tch)
        send_to_char(g, ch, "\r\n")

    if not num_can_see:
        send_to_char(g, ch, "                            Nobody at all!\r\n")
    elif num_can_see == 1:
        send_to_char(g, ch, "                         One lonely character displayed.\r\n")
    else:
        send_to_char(g, ch, "                           @Y{:d}@w characters displayed.\r\n", num_can_see)
        if hide > 0:
            send_to_char(
                g, ch, "                           and @Y{:d}@w character{} hidden.\r\n", hide, "s" if hide > 1 else ""
            )
    if 0 < g.circle_restrict <= 100:
        send_to_char(g, ch, "                      @rThe mud has been wizlocked to lvl {:d}@n\r\n", g.circle_restrict)
    if g.circle_restrict == 101:
        send_to_char(g, ch, "                      @rThe mud has been wizlocked to IMMs only.@n\r\n")
    send_to_char(g, ch, "      @r{@b=================================================================@r}@n\r\n")
    send_to_char(g, ch, "           @cHighest Logon Count Ever@D: @Y{:d}@w, on {}\r\n", g.HIGHPCOUNT, tmstr)
    send_to_char(g, ch, "                        @cHighest Logon Count Today@D: @Y{:d}@n\r\n", g.PCOUNT)


_USERS_FORMAT = "format: users [-l minlevel[-maxlevel]] [-n name] [-h host] [-o] [-p]\r\n"


@ported("do_users")
def do_users(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    name_search = ""
    host_search = ""
    low = 0
    high = g.config_info.play.level_cap
    outlaws = playing = deadweight = False

    rest = argument
    while rest:
        arg, rest = take_word(rest)
        rest = skip_spaces(rest)
        if arg[:1] != "-":
            send_to_char(g, ch, "{}", _USERS_FORMAT)
            return
        match arg[1:2]:  # "" for a bare "-"
            case "o" | "k":
                outlaws = True
                playing = True
            case "p":
                playing = True
            case "d":
                deadweight = True
            case "l":
                playing = True
                arg, rest = take_word(rest)
                rest = skip_spaces(rest)
                _, low, high = scan_range(arg, low, high)
            case "n":
                playing = True
                name_search, rest = take_word(rest)
                rest = skip_spaces(rest)
            case "h":
                playing = True
                host_search, rest = take_word(rest)
                rest = skip_spaces(rest)
            case _:
                send_to_char(g, ch, "{}", _USERS_FORMAT)
                return
    send_to_char(
        g,
        ch,
        "Num Name                 User-name            State          Idl Login    C\r\n--- -------------------- -------------------- -------------- --- -------- -\r\n",
    )

    num_can_see = 0
    for d in each_desc(g):
        if d.connected != CON_PLAYING and playing:
            continue
        if d.connected == CON_PLAYING and deadweight:
            continue
        if desc_is_playing(d):
            tch = _player_of(d)
            if tch is None:
                continue
            if host_search and host_search not in d.host:
                continue
            if name_search and not str_eq_nocase(char_get_name(tch), name_search):
                continue
            if not char_can_see(g, ch, tch) or char_get_level(tch) < low or char_get_level(tch) > high:
                continue
            if char_prf_flagged(g, tch, pref_flag.hide) and tch is not ch and char_get_admlevel(ch) < ADMLVL_IMMORT:
                continue
            if (
                outlaws
                and not char_plr_flagged(tch, player_flag.killer)
                and not char_plr_flagged(tch, player_flag.thief)
            ):
                continue
            if char_get_invis_level(g, tch) > char_get_admlevel(ch):
                continue

        timeptr = asctime_text(d.login_time)[11:19]  # the time of day

        state = "Switched" if d.connected == CON_PLAYING and d.original is not None else connected_types[d.connected]
        idletime = ""
        if (
            d.character is not None
            and d.connected == CON_PLAYING
            and char_get_admlevel(d.character) <= char_get_admlevel(ch)
        ):
            idletime = str_format("{:>3d}", cdiv(char_get_timer(d.character) * SECS_PER_MUD_HOUR, SECS_PER_REAL_MIN))

        if d.original is not None and char_get_alias(d.original):
            alias = char_get_alias(d.original)
        elif d.character is not None and char_get_alias(d.character):
            alias = char_get_alias(d.character)
        else:
            alias = "UNDEFINED"
        user = d.acct.user or "UNKNOWN"
        line = str_format(
            "{:>3d} {:<20} {:<20} {:<14} {:<3} {:<8} {:>1} ", d.desc_num, alias, user, state, idletime, timeptr, "N"
        )
        if d.host:
            line += str_format("\n{:>3d} [{} Site: {}]\r\n", d.desc_num, user, d.host)
        else:
            line += str_format("\n{:>3d} [{} Site: Hostname unknown]\r\n", d.desc_num, user)

        if d.connected != CON_PLAYING:
            line = str_format("@g{}@n", line)
        if d.connected != CON_PLAYING or char_can_see(g, ch, nn(d.character)):
            send_to_char(g, ch, line)
            num_can_see += 1

    send_to_char(g, ch, "\r\n{:d} visible sockets connected.\r\n", num_can_see)


def _perform_mortal_where(g: GameWorld, ch: char_data, arg: str) -> None:
    if not arg:
        send_to_char(g, ch, "Players in your Zone\r\n--------------------\r\n")
        for d in each_desc(g):
            if d.connected != CON_PLAYING or d.character is ch:
                continue
            i = d.original if d.original is not None else d.character
            if i is None or char_get_in_room(i) is None or not char_can_see(g, ch, i):
                continue
            if room_get_zone(g, char_get_in_room(ch)) != room_get_zone(g, char_get_in_room(i)):
                continue
            send_to_char(g, ch, "{:<20} - {}\r\n", char_get_name(i), room_get_name(g, char_get_in_room(i)))
        return

    # only the first by that name
    tch = next(
        (
            c
            for c in each_char(g)
            if char_get_in_room(c) is not None
            and c is not ch
            and char_can_see(g, ch, c)
            and room_get_zone(g, char_get_in_room(c)) == room_get_zone(g, char_get_in_room(ch))
            and isname(arg, char_get_alias(c))
        ),
        None,
    )
    if tch is None:
        send_to_char(g, ch, "Nobody around by that name.\r\n")
        return
    send_to_char(g, ch, "{:<25} - {}\r\n", char_get_name(tch), room_get_name(g, char_get_in_room(tch)))


def _print_object_location(g: GameWorld, num: int, obj: obj_data, ch: char_data, recur: bool) -> None:
    if num > 0:
        send_to_char(g, ch, "O{:>3d}. {:<25} - ", num, obj_get_short_description(obj))
    else:
        send_to_char(g, ch, "{:>33}", " - ")

    if obj_get_script(obj) is not None and obj_get_proto_script(obj):
        send_to_char(g, ch, "[T{:d}]", obj_get_proto_script(obj)[0])

    carried_by = obj_get_carried_by(obj)
    worn_by = obj_get_worn_by(obj)
    in_obj = obj_get_in_obj(obj)
    if obj_get_in_room(obj) is not None:
        send_to_char(
            g, ch, "[{:>5d}] {}\r\n", raw_or_none(obj_get_in_room(obj)), room_get_name(g, obj_get_in_room(obj))
        )
    elif carried_by is not None:
        send_to_char(
            g,
            ch,
            "carried by {} in room [{:d}]\r\n",
            char_pers(g, carried_by, ch),
            raw_or_none(char_get_in_room(carried_by)),
        )
    elif worn_by is not None:
        send_to_char(
            g, ch, "worn by {} in room [{:d}]\r\n", char_pers(g, worn_by, ch), raw_or_none(char_get_in_room(worn_by))
        )
    elif in_obj is not None:
        send_to_char(g, ch, "inside {}{}\r\n", obj_get_short_description(in_obj), ", which is" if recur else " ")
        if recur:
            _print_object_location(g, 0, in_obj, ch, recur)
    else:
        send_to_char(g, ch, "in an unknown location\r\n")


def _flagged(flag: room_flag) -> Callable[[GameWorld, room_vnum | None], bool]:
    return lambda g, room: room_flagged(g, room, flag)


# The first planet a room is on; failing them all, it's unknown.
_PLANETS: tuple[tuple[str, Callable[[GameWorld, room_vnum | None], bool]], ...] = (
    ("@GEarth@n", _flagged(room_flag.earth)),
    ("@CFrigid@n", _flagged(room_flag.frigid)),
    ("@YVegeta@n", _flagged(room_flag.vegeta)),
    ("@MKonack@n", _flagged(room_flag.konack)),
    ("@gNamek@n", _flagged(room_flag.namek)),
    ("@mAether@n", _flagged(room_flag.aether)),
    ("@mArlia@n", _flagged(room_flag.arlia)),
    ("@CZenith@n", room_planet_zenith),
    ("@YYardrat@n", _flagged(room_flag.yardrat)),
    ("@cKanassa@n", _flagged(room_flag.kanassa)),
)


def _planet_name(g: GameWorld, room: room_vnum | None) -> str:
    return next((name for name, has in _PLANETS if has(g, room)), "@RUNKOWN@n")


def _perform_immort_where(g: GameWorld, ch: char_data, arg: str) -> None:
    if not arg:
        mudlog(
            g,
            LOG_NRM,
            max(ADMLVL_GRGOD, char_get_invis_level(g, ch)),
            True,
            "GODCMD: {} has checked where to check player locations",
            char_get_name(ch),
        )
        send_to_char(
            g,
            ch,
            "Players                  Vnum    Planet        Location\r\n-------                 ------   ----------    ----------------\r\n",
        )
        for d in each_desc(g):
            if not desc_is_playing(d):
                continue
            i = d.original if d.original is not None else d.character
            if i is None or not char_can_see(g, ch, i) or char_get_in_room(i) is None:
                continue
            if d.original is not None:
                body = nn(d.character)
                send_to_char(
                    g,
                    ch,
                    "{:<20} - [{:>5d}]   {} (in {})\r\n",
                    char_get_name(i),
                    raw_or_none(char_get_in_room(body)),
                    room_get_name(g, char_get_in_room(body)),
                    char_get_name(body),
                )
            else:
                send_to_char(
                    g,
                    ch,
                    "{:<20} - [{:>5d}]   {:<14} {}\r\n",
                    char_get_name(i),
                    raw_or_none(char_get_in_room(i)),
                    _planet_name(g, char_get_in_room(i)),
                    room_get_name(g, char_get_in_room(i)),
                )
        return

    mudlog(
        g,
        LOG_NRM,
        max(ADMLVL_GRGOD, char_get_invis_level(g, ch)),
        True,
        "GODCMD: {} has checked where for the location of {}",
        char_get_name(ch),
        arg,
    )
    num = 0
    for tch in each_char(g):
        if not char_can_see(g, ch, tch) or char_get_in_room(tch) is None or not isname(arg, char_get_alias(tch)):
            continue
        num += 1
        send_to_char(
            g,
            ch,
            "M{:>3d}. {:<25} - [{:>5d}] {:<25}",
            num,
            char_get_name(tch),
            raw_or_none(char_get_in_room(tch)),
            room_get_name(g, char_get_in_room(tch)),
        )
        script = char_get_script(tch)
        if char_is_npc(tch) and script is not None:
            trigs = nn(script.trig_list)
            if trigs.next is None:
                send_to_char(g, ch, "[T{:>5d}] ", trig_get_vnum(g, trigs))
            else:
                send_to_char(g, ch, "[TRIGS] ")
        send_to_char(g, ch, "\r\n")
    for k in each_obj(g):
        if char_can_see_obj(g, ch, k) and isname(arg, obj_get_name(k)):
            num += 1
            _print_object_location(g, num, k, ch, True)
    if not num:
        send_to_char(g, ch, "Couldn't find any such thing.\r\n")
    else:
        send_to_char(g, ch, "\r\nFound {:d} matches.\r\n", num)


@ported("do_where")
def do_where(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if char_adm_flagged(ch, admin_flag.fullwhere) or char_get_admlevel(ch) > 4:
        _perform_immort_where(g, ch, arg)
    else:
        _perform_mortal_where(g, ch, arg)


# The toplist file has five names for each, in this order; the last, roleplay points, isn't shown.
_TOPLIST_SECTIONS = (
    "       @D-@RPowerlevel@D-@n\r\n",
    "       @D-@BKi        @D-@n\r\n",
    "       @D-@GStamina   @D-@n\r\n",
    "       @D-@gZenni     @D-@n\r\n",
)


@ported("do_toplist")
def do_toplist(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch):
        return

    path = player_path(INTRO_FILE, "toplist")
    try:
        file = text_reader.open(path if path is not None else "")
    except load_error:
        send_to_char(g, ch, "The toplist file does not exist.")
        return

    # 25 places, a line each; any the file is short of are empty
    titles = [""] * 25
    for count in range(len(titles)):
        line = file.line()
        if line is None:
            break
        titles[count] = fields(until_nul(line)).word(titles[count], 49)  # the name, before its number

    send_to_char(g, ch, "@D-=[@BDBAT Top Lists for @REra@C {:d}@D]=-@n\r\n", CURRENT_ERA)
    for x in range(len(_TOPLIST_SECTIONS) * 5):
        if x % 5 == 0:
            send_to_char(g, ch, "{}", _TOPLIST_SECTIONS[x // 5])
        send_to_char(g, ch, "    @D|@c{:d}@W: @C{:>13}@D|@n\r\n", x % 5 + 1, titles[x])


_IMMLEVELS = (
    "[Mortal]",
    "[Enforcer]",
    "[First Class Enforcer]",
    "[High Enforcer]",
    "[Vice Admin]",
    "[Administrator]",
    "[Implementor]",
)


@ported("do_whois")
def do_whois(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    argument = skip_spaces(argument)
    if not argument:
        send_to_char(g, ch, "Who?\r\n")
        return

    victim = char_data()
    clear_char(victim)
    victim.player_specials = player_special_data()
    if load_char(g, argument, victim) < 0:
        send_to_char(g, ch, "There is no such player.\r\n")
        free_char(g, victim)
        return
    send_to_char(g, ch, "@D~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~@n\r\n")
    if char_get_admlevel(victim) >= ADMLVL_IMMORT:
        send_to_char(g, ch, "@cName     @D: @G{}\r\n", char_get_name(victim))
        send_to_char(g, ch, "@cImm Level@D: @G{}\r\n", _IMMLEVELS[char_get_admlevel(victim)])
        send_to_char(g, ch, "@cTitle    @D: @G{}\r\n", char_get_title(victim))
    else:
        send_to_char(
            g,
            ch,
            "@cName  @D: @w{}\r\n@cSensei@D: @w{}\r\n@cRace  @D: @w{}\r\n@cTitle @D: @w{}@n\r\n@cClan  @D: @w{}@n\r\n",
            char_get_name(victim),
            char_sensei_name(victim),
            char_true_race_name(victim),
            char_get_title(victim),
            "None.",
        )
    send_to_char(g, ch, "@D~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~@n\r\n")
    free_char(g, victim)

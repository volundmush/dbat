"""Who's about, as libs/dbat/src/commands/informative/who.cpp (split from act.informative.c): who, users, where,
finger, whois and toplist."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from dbat.commands.base import Command, Name
from dbat.consts import (
    CURRENT_ERA,
    INTRO_FILE,
    SECS_PER_MUD_HOUR,
    SECS_PER_REAL_MIN,
    AdminFlag,
    AdminLevel,
    AffFlag,
    ConnectionState,
    LogLevel,
    PlayerFlag,
    Position,
    PrefFlag,
    RoomFlag,
)
from dbat.db.fileop import player_path
from dbat.db.players.accounts import readUserIndex
from dbat.db.players.pfile import load_char
from dbat.entities import Character
from dbat.entities.character_utils import (
    room_planet_zenith,
)
from dbat.entities.characters import clear_char, desc_is_playing
from dbat.entities.flags import has_flag
from dbat.entities.room_utils import room_get_name, room_get_zone, room_of
from dbat.io.load_error import load_error
from dbat.io.reader import fields, scan_range, text_reader
from dbat.net.accounts import fingerUser
from dbat.structs import player_special_data
from dbat.systems.search import isname
from dbat.util.args import skip_spaces, take_arg, take_word
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mudlog
from dbat.util.stringutils import asctime_text, str_eq_nocase, until_nul
from dbat.vnum import raw_or_none

if TYPE_CHECKING:
    from dbat.entities import Object
    from dbat.structs import GameWorld, descriptor_data
    from dbat.vnum import room_vnum

__all__ = ["CmdFinger", "CmdToplist", "CmdUsers", "CmdWhere", "CmdWho", "CmdWhois"]


class CmdFinger(Command):
    names = (Name("finger", "finge"),)
    min_position = Position.SLEEPING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if not arg:
            ch.send("What user are you wanting to look at?\r\n")
            return
        if not readUserIndex(arg):
            ch.send("That user does not exist\r\n")
            return
        fingerUser(g, ch, arg)


# The ranks who lists, by admin level: the heading, and the least and most level.
_WHO_RANKS: tuple[tuple[str, int, int], ...] = (
    (
        "\r\n               @c------------  @D[    @gI@Gm@Wm@Do@Gr@Dt@Wa@Gl@gs   @D]  @c------------@n\r\n",
        AdminLevel.IMMORTAL,
        AdminLevel.IMPLEMENTOR,
    ),
    (
        "\r\n               @c------------  @D[     @DM@ro@Rr@wt@Ra@rl@Ds    ]  @c------------@n\r\n",
        0,
        AdminLevel.IMMORTAL - 1,
    ),
)


def _in_rank(tch: Character, rank: tuple[str, int, int]) -> bool:
    return rank[1] <= tch.admlevel <= rank[2]


def _player_of(d: descriptor_data) -> Character | None:
    """The one playing through d, as who and users list them: the body left behind by one who has switched."""
    if not desc_is_playing(d):
        return None
    return d.original if d.original is not None else d.character


_EDIT_TAGS: dict[ConnectionState, str] = {
    ConnectionState.OEDIT: " (O Edit)",
    ConnectionState.MEDIT: " (M Edit)",
    ConnectionState.ZEDIT: " (Z Edit)",
    ConnectionState.SEDIT: " (S Edit)",
    ConnectionState.REDIT: " (R Edit)",
    ConnectionState.TEDIT: " (T Edit)",
    ConnectionState.TRIGEDIT: " (T Edit)",
    ConnectionState.AEDIT: " (S Edit)",  # quirk: as shop editing
    ConnectionState.CEDIT: " (C Edit)",
    ConnectionState.HEDIT: " (H Edit)",
}

# A flag who tags a player with: the flag, the tag, and whether only immortals see it.
_WHO_FLAGS: tuple[tuple[PrefFlag | PlayerFlag, str, bool], ...] = (
    (PrefFlag.DEAF, " (DEAF)", False),
    (PrefFlag.NOTELL, " (NO TELL)", False),
    (PrefFlag.NOGOSS, " (NO OOC)", False),
    (PlayerFlag.NOSHOUT, " (MUTED)", False),
    (PrefFlag.HIDE, " (WH)", False),
    (PrefFlag.BUILDWALK, " (Buildwalking)", False),
    (PrefFlag.AFK, " (AFK)", False),
    (PlayerFlag.FISHING, " (@BFISHING@n)", True),
    (PrefFlag.NOWIZ, " (NO WIZ)", False),
)


def _char_is_spoiled(ch: Character) -> bool:
    return ch.time.played > 86400


def _who_line(g: GameWorld, ch: Character, d: descriptor_data, tch: Character) -> None:
    line_color = "@w"
    usr = str_format(
        "@W(@R{}@W){}",
        tch.account_name(),
        "" if has_flag(tch, PlayerFlag.BIOGR) else (" @R*@n" if _char_is_spoiled(tch) else ""),
    )
    ch.send(
        "{}               @D<@C{:<12}@D> {}@w{}",
        line_color,
        tch.display_name()
        if ch.admlevel >= AdminLevel.IMMORTAL or tch.admlevel >= AdminLevel.IMMORTAL
        else tch.account_name(),
        usr if ch.admlevel >= AdminLevel.IMMORTAL else "",
        line_color,
    )

    if tch.admlevel:
        ch.send(" ({})", tch.admlevel.label)
    if d.snooping is not None and d.snooping.character is not ch and ch.admlevel >= AdminLevel.GOD:
        ch.send(" (Snoop: {})", nn(d.snooping.character).display_name())
    if tch.invis_level:
        ch.send(" (i{:d})", tch.invis_level)
    elif has_flag(tch, AffFlag.INVISIBLE):
        ch.send(" (invis)")

    if has_flag(tch, PlayerFlag.MAILING):
        ch.send(" (mailing)")
    elif d.olc is not None:
        ch.send(" (OLC)")
    elif has_flag(tch, PlayerFlag.WRITING):
        ch.send(" (writing)")
    if d.original is not None:
        ch.send(" (out of body)")

    tag = _EDIT_TAGS.get(d.connected)
    if tag is not None:
        ch.send("{}", tag)
    for flag, tag, immortals_see_only in _WHO_FLAGS:
        has = has_flag(tch, flag)
        if has and (not immortals_see_only or ch.admlevel >= AdminLevel.IMMORTAL):
            ch.send("{}", tag)
    ch.send("@n\r\n")


class CmdWho(Command):
    """Written by Rhade"""

    names = ("who",)
    priority = 10

    def execute(self) -> None:
        g, ch = self.g, self.ch
        tmstr = asctime_text(g.PCOUNTDATE)

        def in_view(tch: Character) -> bool:
            return ch.can_see(tch) and 0 <= tch.total_level() <= g.config_info.play.level_cap

        def hidden(tch: Character) -> bool:
            return has_flag(tch, PrefFlag.HIDE) and tch is not ch and ch.admlevel < AdminLevel.IMMORTAL

        ch.send(
            "\r\n      @r{@b===============  @D[  @DD@wr@ca@Cg@Y(@R*@Y)@Wn@cB@Da@cl@Cl @DA@wd@cv@Ce@Wnt @DT@wr@cu@Ct@Wh@n  @D]  @b===============@r}      @n\r\n"
        )

        # how many each rank has to show, and how many hide from mortals
        hide = 0
        shown_in = [0] * len(_WHO_RANKS)
        for d in g.each_connection():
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
            ch.send("{}", rank[0])
            for d in g.each_connection():
                tch = _player_of(d)
                if tch is None or not _in_rank(tch, rank) or not in_view(tch) or hidden(tch):
                    continue
                num_can_see += 1
                _who_line(g, ch, d, tch)
            ch.send("\r\n")

        if not num_can_see:
            ch.send("                            Nobody at all!\r\n")
        elif num_can_see == 1:
            ch.send("                         One lonely character displayed.\r\n")
        else:
            ch.send("                           @Y{:d}@w characters displayed.\r\n", num_can_see)
            if hide > 0:
                ch.send(
                    "                           and @Y{:d}@w character{} hidden.\r\n", hide, "s" if hide > 1 else ""
                )
        if 0 < g.circle_restrict <= 100:
            ch.send("                      @rThe mud has been wizlocked to lvl {:d}@n\r\n", g.circle_restrict)
        if g.circle_restrict == 101:
            ch.send("                      @rThe mud has been wizlocked to IMMs only.@n\r\n")
        ch.send("      @r{@b=================================================================@r}@n\r\n")
        ch.send("           @cHighest Logon Count Ever@D: @Y{:d}@w, on {}\r\n", g.HIGHPCOUNT, tmstr)
        ch.send("                        @cHighest Logon Count Today@D: @Y{:d}@n\r\n", g.PCOUNT)


_USERS_FORMAT = "format: users [-l minlevel[-maxlevel]] [-n name] [-h host] [-o] [-p]\r\n"


class CmdUsers(Command):
    names = ("users",)
    min_admin = AdminLevel.IMMORTAL

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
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
                ch.send("{}", _USERS_FORMAT)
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
                    ch.send("{}", _USERS_FORMAT)
                    return
        ch.send(
            "Num Name                 User-name            State          Idl Login    C\r\n--- -------------------- -------------------- -------------- --- -------- -\r\n"
        )

        num_can_see = 0
        for d in g.each_connection():
            if d.connected != ConnectionState.PLAYING and playing:
                continue
            if d.connected == ConnectionState.PLAYING and deadweight:
                continue
            if desc_is_playing(d):
                tch = _player_of(d)
                if tch is None:
                    continue
                if host_search and host_search not in d.host:
                    continue
                if name_search and not str_eq_nocase(tch.display_name(), name_search):
                    continue
                if not ch.can_see(tch) or tch.total_level() < low or tch.total_level() > high:
                    continue
                if has_flag(tch, PrefFlag.HIDE) and tch is not ch and ch.admlevel < AdminLevel.IMMORTAL:
                    continue
                if outlaws and not has_flag(tch, PlayerFlag.KILLER) and not has_flag(tch, PlayerFlag.THIEF):
                    continue
                if tch.invis_level > ch.admlevel:
                    continue

            timeptr = asctime_text(d.login_time)[11:19]  # the time of day

            state = (
                "Switched" if d.connected == ConnectionState.PLAYING and d.original is not None else d.connected.label
            )
            idletime = ""
            if (
                d.character is not None
                and d.connected == ConnectionState.PLAYING
                and d.character.admlevel <= ch.admlevel
            ):
                idletime = str_format("{:>3d}", d.character.timer * SECS_PER_MUD_HOUR // SECS_PER_REAL_MIN)

            if d.original is not None and d.original.name:
                alias = d.original.name
            elif d.character is not None and d.character.name:
                alias = d.character.name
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

            if d.connected != ConnectionState.PLAYING:
                line = str_format("@g{}@n", line)
            if d.connected != ConnectionState.PLAYING or ch.can_see(nn(d.character)):
                ch.send(line)
                num_can_see += 1

        ch.send("\r\n{:d} visible sockets connected.\r\n", num_can_see)


def _perform_mortal_where(g: GameWorld, ch: Character, arg: str) -> None:
    if not arg:
        ch.send("Players in your Zone\r\n--------------------\r\n")
        for d in g.each_connection():
            if d.connected != ConnectionState.PLAYING or d.character is ch:
                continue
            i = d.original if d.original is not None else d.character
            if i is None or i.in_room is None or not ch.can_see(i):
                continue
            if room_get_zone(g, ch.in_room) != room_get_zone(g, i.in_room):
                continue
            ch.send("{:<20} - {}\r\n", i.display_name(), room_get_name(g, i.in_room))
        return

    # only the first by that name
    tch = next(
        (
            c
            for c in g.each_character()
            if c.in_room is not None
            and c is not ch
            and ch.can_see(c)
            and room_get_zone(g, c.in_room) == room_get_zone(g, ch.in_room)
            and isname(arg, c.name)
        ),
        None,
    )
    if tch is None:
        ch.send("Nobody around by that name.\r\n")
        return
    ch.send("{:<25} - {}\r\n", tch.display_name(), room_get_name(g, tch.in_room))


def _print_object_location(g: GameWorld, num: int, obj: Object, ch: Character, recur: bool) -> None:
    if num > 0:
        ch.send("O{:>3d}. {:<25} - ", num, obj.short_description)
    else:
        ch.send("{:>33}", " - ")

    if obj.script is not None and obj.proto_script:
        ch.send("[T{:d}]", obj.proto_script[0])

    carried_by = obj.carried_by
    worn_by = obj.worn_by
    in_obj = obj.in_obj
    if obj.in_room is not None:
        ch.send("[{:>5d}] {}\r\n", raw_or_none(obj.in_room), room_get_name(g, obj.in_room))
    elif carried_by is not None:
        ch.send("carried by {} in room [{:d}]\r\n", carried_by.name_seen_by(ch), raw_or_none(carried_by.in_room))
    elif worn_by is not None:
        ch.send("worn by {} in room [{:d}]\r\n", worn_by.name_seen_by(ch), raw_or_none(worn_by.in_room))
    elif in_obj is not None:
        ch.send("inside {}{}\r\n", in_obj.short_description, ", which is" if recur else " ")
        if recur:
            _print_object_location(g, 0, in_obj, ch, recur)
    else:
        ch.send("in an unknown location\r\n")


def _flagged(flag: RoomFlag) -> Callable[[GameWorld, room_vnum | None], bool]:
    return lambda g, room: has_flag(room_of(g, room), flag)


# The first planet a room is on; failing them all, it's unknown.
_PLANETS: tuple[tuple[str, Callable[[GameWorld, room_vnum | None], bool]], ...] = (
    ("@GEarth@n", _flagged(RoomFlag.EARTH)),
    ("@CFrigid@n", _flagged(RoomFlag.FRIGID)),
    ("@YVegeta@n", _flagged(RoomFlag.VEGETA)),
    ("@MKonack@n", _flagged(RoomFlag.KONACK)),
    ("@gNamek@n", _flagged(RoomFlag.NAMEK)),
    ("@mAether@n", _flagged(RoomFlag.AETHER)),
    ("@mArlia@n", _flagged(RoomFlag.ARLIA)),
    ("@CZenith@n", room_planet_zenith),
    ("@YYardrat@n", _flagged(RoomFlag.YARDRAT)),
    ("@cKanassa@n", _flagged(RoomFlag.KANASSA)),
)


def _planet_name(g: GameWorld, room: room_vnum | None) -> str:
    return next((name for name, has in _PLANETS if has(g, room)), "@RUNKOWN@n")


def _perform_immort_where(g: GameWorld, ch: Character, arg: str) -> None:
    if not arg:
        mudlog(
            g,
            LogLevel.NORMAL,
            max(AdminLevel.GREATER_GOD, ch.invis_level),
            True,
            "GODCMD: {} has checked where to check player locations",
            ch.display_name(),
        )
        ch.send(
            "Players                  Vnum    Planet        Location\r\n-------                 ------   ----------    ----------------\r\n"
        )
        for d in g.each_connection():
            if not desc_is_playing(d):
                continue
            i = d.original if d.original is not None else d.character
            if i is None or not ch.can_see(i) or i.in_room is None:
                continue
            if d.original is not None:
                body = nn(d.character)
                ch.send(
                    "{:<20} - [{:>5d}]   {} (in {})\r\n",
                    i.display_name(),
                    raw_or_none(body.in_room),
                    room_get_name(g, body.in_room),
                    body.display_name(),
                )
            else:
                ch.send(
                    "{:<20} - [{:>5d}]   {:<14} {}\r\n",
                    i.display_name(),
                    raw_or_none(i.in_room),
                    _planet_name(g, i.in_room),
                    room_get_name(g, i.in_room),
                )
        return

    mudlog(
        g,
        LogLevel.NORMAL,
        max(AdminLevel.GREATER_GOD, ch.invis_level),
        True,
        "GODCMD: {} has checked where for the location of {}",
        ch.display_name(),
        arg,
    )
    num = 0
    for tch in g.each_character():
        if not ch.can_see(tch) or tch.in_room is None or not isname(arg, tch.name):
            continue
        num += 1
        ch.send(
            "M{:>3d}. {:<25} - [{:>5d}] {:<25}",
            num,
            tch.display_name(),
            raw_or_none(tch.in_room),
            room_get_name(g, tch.in_room),
        )
        script = tch.script
        if tch.is_npc() and script is not None:
            first = nn(script.triggers[0] if script.triggers else None)  # (a mob with an empty script: the C++ crashes)
            if len(script.triggers) == 1:
                ch.send("[T{:>5d}] ", first.vnum())
            else:
                ch.send("[TRIGS] ")
        ch.send("\r\n")
    for k in g.each_object():
        if ch.can_see_object(k) and isname(arg, k.name):
            num += 1
            _print_object_location(g, num, k, ch, True)
    if not num:
        ch.send("Couldn't find any such thing.\r\n")
    else:
        ch.send("\r\nFound {:d} matches.\r\n", num)


class CmdWhere(Command):
    names = ("where",)
    min_position = Position.RESTING
    min_level = 1
    min_admin = AdminLevel.IMMORTAL

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if has_flag(ch, AdminFlag.FULLWHERE) or ch.admlevel >= AdminLevel.GREATER_GOD:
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


class CmdToplist(Command):
    names = (Name("toplist", "toplis"),)

    def execute(self) -> None:
        ch = self.ch
        if ch.is_npc():
            return

        path = player_path(INTRO_FILE, "toplist")
        try:
            file = text_reader.open(path if path is not None else "")
        except load_error:
            ch.send("The toplist file does not exist.")
            return

        # 25 places, a line each; any the file is short of are empty
        titles = [""] * 25
        for count in range(len(titles)):
            line = file.line()
            if line is None:
                break
            titles[count] = fields(until_nul(line)).word(titles[count], 49)  # the name, before its number

        ch.send("@D-=[@BDBAT Top Lists for @REra@C {:d}@D]=-@n\r\n", CURRENT_ERA)
        for x in range(len(_TOPLIST_SECTIONS) * 5):
            if x % 5 == 0:
                ch.send("{}", _TOPLIST_SECTIONS[x // 5])
            ch.send("    @D|@c{:d}@W: @C{:>13}@D|@n\r\n", x % 5 + 1, titles[x])


_IMMLEVELS = (
    "[Mortal]",
    "[Enforcer]",
    "[First Class Enforcer]",
    "[High Enforcer]",
    "[Vice Admin]",
    "[Administrator]",
    "[Implementor]",
)


class CmdWhois(Command):
    names = ("whois",)

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        argument = skip_spaces(argument)
        if not argument:
            ch.send("Who?\r\n")
            return

        victim = Character(g)
        clear_char(victim)
        victim.player_specials = player_special_data()
        if load_char(g, argument, victim) < 0:
            ch.send("There is no such player.\r\n")
            victim.free()
            return
        ch.send("@D~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~@n\r\n")
        if victim.admlevel >= AdminLevel.IMMORTAL:
            ch.send("@cName     @D: @G{}\r\n", victim.display_name())
            ch.send("@cImm Level@D: @G{}\r\n", _IMMLEVELS[victim.admlevel])
            ch.send("@cTitle    @D: @G{}\r\n", victim.display_title())
        else:
            ch.send(
                "@cName  @D: @w{}\r\n@cSensei@D: @w{}\r\n@cRace  @D: @w{}\r\n@cTitle @D: @w{}@n\r\n@cClan  @D: @w{}@n\r\n",
                victim.display_name(),
                victim.sensei_name(),
                victim.true_race_name(),
                victim.display_title(),
                "None.",
            )
        ch.send("@D~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~@n\r\n")
        victim.free()

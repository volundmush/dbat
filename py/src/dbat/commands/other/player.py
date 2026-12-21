"""General player commands, as libs/dbat/src/commands/other/player.cpp (split from act.other.c): spar, quit, save,
practice and skills, visible, title, group, ungroup, split, display (prompt), bug/typo/idea, the toggles, and file.

Dying on quitting while unconscious raises until fighting is ported (P5h)."""

from __future__ import annotations

import sys
from typing import ClassVar

from dbat.combat.death import die
from dbat.combat.fighting import offer_spar
from dbat.commands.base import Command, Name
from dbat.commands.informative.look import look_at_room
from dbat.commands.other.dragonballs import dball_count
from dbat.consts import (
    MAX_TITLE_LENGTH,
    AdminLevel,
    AffFlag,
    AuctionState,
    BonusTrait,
    FindFlag,
    LogLevel,
    PlayerFlag,
    Position,
    PrefFlag,
    RoomFlag,
)
from dbat.entities import Character
from dbat.entities.flags import has_flag, set_flag, toggle_flag
from dbat.legacy import text_pages
from dbat.load_error import LoadError
from dbat.net.messages import ActMessages, To, act, act_triple
from dbat.races import Race
from dbat.skills import Spell
from dbat.storage.etc import etc_reader
from dbat.storage.players import save_player, write_aliases
from dbat.storage.reports import add_report, report_lines, report_size
from dbat.storage.text import last_lines
from dbat.structs import GameWorld
from dbat.systems.aliases import do_alias
from dbat.systems.auction import auction_seller, stop_auction
from dbat.systems.guild import list_skills
from dbat.systems.local_limits import set_title
from dbat.systems.rent import rent_out, save_belongings
from dbat.systems.search import SearchTarget, get_char_vis
from dbat.util.args import skip_spaces, take_arg
from dbat.util.asserts import nn
from dbat.util.ctype import lower
from dbat.util.log import mudlog
from dbat.util.stringutils import (
    add_commas,
    asctime_text,
    delete_doubledollar,
    is_number,
    parse_int,
)
from dbat.vnum import room_vnum, vnum_range

__all__ = [
    "CmdBug",
    "CmdDisplay",
    "CmdFile",
    "CmdGroup",
    "CmdPractice",
    "CmdQuit",
    "CmdReport",
    "CmdSave",
    "CmdSkills",
    "CmdSpar",
    "CmdSplit",
    "CmdTitle",
    "CmdTypo",
    "CmdUngroup",
    "CmdVisible",
    "Report",
]


class CmdSpar(Command):
    names = (Name("spar", "spa"),)
    min_position = Position.FIGHTING

    def execute(self) -> None:
        ch = self.ch
        if ch.is_npc():
            return
        if has_flag(ch, PlayerFlag.SPAR):
            act("@wYou cease your sparring stance.@n", ch, to=To.ACTOR)
            act("@C$n@w ceases $s sparring stance.@n", ch, hide_invisible=False)
        else:
            act("@wYou move into your sparring stance.@n", ch, to=To.ACTOR)
            act("@C$n@w moves into $s sparring stance.@n", ch, hide_invisible=False)
        toggle_flag(ch, PlayerFlag.SPAR)
        if ch.fighting is not None:
            offer_spar(ch, ch.fighting)


def _cannot_quit(ch: Character) -> str:
    """Why ch can't quit here, if they can't."""
    g = ch.world
    room = ch.location
    if RoomFlag.PAST in room.room_flags:
        return "This is the past, you can't quit here!\r\n"
    if room.vnum in vnum_range(2002, 2011):
        return "You can't quit in the arena!\r\n"
    if room.vnum in vnum_range(101, 139):
        return "You can't quit in the mud school!\r\n"
    if room.vnum in vnum_range(19800, 19899):
        return "You can't quit in a pocket dimension!\r\n"
    if room == g.at(2069):
        return "You can't quit here!\r\n"
    return ""


def _remember_load_room(ch: Character) -> None:
    """Where ch loads back in next time, if not where they were: anywhere but the void, the past or a pocket
    dimension."""
    here = ch.location
    if here and here.vnum not in (room_vnum(0), room_vnum(1)) and here.vnum not in vnum_range(19800, 19899):
        ch.load_room = here


class CmdQuit(Command):
    names = ("quit", "qui")  # qui takes the abbreviations: only the whole word quits

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if ch.is_npc() or ch.desc is None:
            return
        why = _cannot_quit(ch)
        if why:
            ch.send(why)
            return
        mind = ch.mindlink
        if mind is not None and not ch.linker:
            ch.send("@RYou feel like the mind that is linked with yours is preventing you from quiting!@n\r\n")
            if mind.location:
                look_at_room(mind.location, ch, 0)
                ch.send("You get an impression of where this interference is originating from.\r\n")
            return
        if ch.location == g.at(2070):
            ch.send("You can't quit here!\r\n")
            return
        if dball_count(ch):
            ch.send("You can not quit while you have dragon balls! Place them somewhere first.")
            return

        desc = nn(ch.desc)
        if self.name != self.key():
            ch.send("You have to type quit--no less, to quit!\r\n")
        elif ch.position == Position.FIGHTING:
            ch.send("No way!  You're fighting for your life!\r\n")
        elif ch.position < Position.STUNNED:
            ch.send("You die before your time...\r\n")
            die(ch, None)
        else:
            act("$n has left the game.", ch)
            mudlog(
                g,
                LogLevel.NORMAL,
                max(AdminLevel.IMMORTAL, ch.invis_level),
                True,
                f"{ch.display_name()} has quit the game.",
            )
            ch.send("Goodbye, friend.. Come back soon!\r\n")
            if ch.follower_ids or ch.master is not None:
                ch.drop_followers()
            if ch is auction_seller(g):
                stop_auction(g, AuctionState.QUIT_CANCEL, None)
            # If someone is quitting in their house, let them load back here. (The past was refused above.)
            _remember_load_room(ch)
            rent_out(ch, 0)
            ch.extract()  # Char is saved before extracting.
        # Remove any snoopers
        if desc.snoop_by is not None:
            desc.snoop_by.send("Your victim is no longer among us.\r\n")
            desc.snoop_by.snooping = None
            desc.snoop_by = None


class CmdSave(Command):
    names = (Name("save", "sav"),)
    min_position = Position.SLEEPING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if ch.is_npc() or ch.desc is None:
            return
        # Only tell the char we're saving if they actually typed "save"
        if self.match is not None:
            ch.send("Saving.\r\n")
            # This prevents item duplication by two PC's using coordinated saves (or one PC with a house) and system
            # crashes. Note that houses are still automatically saved without this enabled. This code assumes that guest
            # immortals aren't trustworthy.
            if g.config_info.csd.auto_save and ch.admlevel < AdminLevel.IMMORTAL:
                write_aliases(ch)
                save_player(ch)
                save_belongings(ch)
                _remember_load_room(ch)
                return
        write_aliases(ch)
        _remember_load_room(ch)
        save_player(ch)
        save_belongings(ch)


class CmdPractice(Command):
    names = (Name("practice", "pra"),)
    min_position = Position.RESTING
    min_level = 1

    def execute(self) -> None:
        ch, argument = self.ch, self.args
        arg, _ = take_arg(argument)
        if arg:
            ch.send("You can only practice skills with your trainer.\r\n")
        else:
            ch.send("Use the skills command unless you are at your trainer.\r\n")


class CmdSkills(Command):
    names = ("skills",)
    min_position = Position.SLEEPING

    def execute(self) -> None:
        ch, argument = self.ch, self.args
        arg, _ = take_arg(argument)
        if not ch.is_npc():
            list_skills(ch, arg)


def _appear(ch: Character) -> None:
    """(fight.cpp) ch visible again."""
    if ch.is_affected_by(Spell.INVISIBILITY):
        ch.remove_affects_of(Spell.INVISIBILITY)
    if has_flag(ch, AffFlag.INVISIBLE):
        set_flag(ch, AffFlag.INVISIBLE, False)
    if has_flag(ch, AffFlag.HIDE):
        set_flag(ch, AffFlag.HIDE, False)
    act("$n slowly fades into existence.", ch, hide_invisible=False)


class CmdVisible(Command):
    names = (Name("visible", "vis"),)
    min_position = Position.RESTING
    min_level = 1

    def execute(self) -> None:
        ch = self.ch
        if ch.admlevel:
            ch.invis_level = 0  # perform_immort_vis()
        elif has_flag(ch, AffFlag.INVISIBLE):
            _appear(ch)
            ch.send("You break the spell of invisibility.\r\n")
        else:
            ch.send("You are already visible.\r\n")


class CmdTitle(Command):
    names = ("title",)
    priority = 10

    def execute(self) -> None:
        ch, argument = self.ch, self.args
        text = delete_doubledollar(skip_spaces(argument))
        if ch.is_npc():
            ch.send("Your title is fine... go away.\r\n")
        elif has_flag(ch, PlayerFlag.NOTITLE):
            ch.send("You can't title yourself -- you shouldn't have abused it!\r\n")
        elif "(" in text or ")" in text:
            ch.send("Titles can't contain the ( or ) characters.\r\n")
        elif len(text) > MAX_TITLE_LENGTH:
            ch.send(f"Sorry, titles can't be longer than {MAX_TITLE_LENGTH} characters.\r\n")
        else:
            set_title(ch, text)
            ch.send(f"Okay, you're now {ch.display_name()} {ch.display_title()}.\r\n")


def _perform_group(ch: Character, vict: Character) -> bool:
    """vict joins ch's group, if they will."""
    if has_flag(vict, AffFlag.GROUP) or not ch.can_see(vict):
        return False
    if vict.has_bonus(BonusTrait.LONER):
        act("$n is the loner type and refuses to be in your group.", vict, vict=ch, to=To.VICT)
        return False
    set_flag(vict, AffFlag.GROUP, True)
    act_triple(
        ActMessages(
            "$N is now a member of your group." if ch is not vict else "",
            "You are now a member of $n's group.",
            "$N is now a member of $n's group.",
        ),
        ch,
        None,
        vict,
    )
    return True


def _kicked_out(ch: Character, vict: Character) -> None:
    act_triple(
        ActMessages(
            "$N is no longer a member of your group." if ch is not vict else "",
            "You have been kicked out of $n's group!",
            "$N has been kicked out of $n's group!",
        ),
        ch,
        None,
        vict,
    )


def _group_line(k: Character, role: str, low: bool) -> str:
    """A member's line in the group list: L for the leader, F for a follower; red powerlevel when they're low."""
    return (
        f"@g{role}@D: @w$N @W- @D[@RPL@Y: @{'r' if low else 'c'}{add_commas(k.current_power_level())} @CKi@Y: "
        f"@c{add_commas(k.current_ki())} @GST@Y: @c{add_commas(k.current_stamina())}@D] [@w{k.total_level():>2} "
        f"{k.sensei_abbreviation()} {k.race_abbreviation()}@D]{'@n' if role == 'L' else ''}"
    )


def _print_group(ch: Character) -> None:
    if not has_flag(ch, AffFlag.GROUP):
        ch.send("But you are not the member of a group!\r\n")
        return
    ch.send("Your group consists of:\r\n")
    k = ch.master or ch

    def low(c: Character) -> bool:
        return c.current_power_level() <= (c.effective_maximum_power_level() - c.carried_weight()) // 10

    if has_flag(k, AffFlag.GROUP):
        ch.send("@D----------------@n\r\n")
        act(_group_line(k, "L", low(k)), ch, vict=k, to=To.ACTOR)
    for fol in k.followers:
        if not has_flag(fol, AffFlag.GROUP):
            continue
        ch.send("@D----------------@n\r\n")
        act(_group_line(fol, "F", low(fol)), ch, vict=fol, to=To.ACTOR)
    ch.send("@D----------------@n\r\n")


class CmdGroup(Command):
    names = (Name("group", "gro"),)
    priority = 20
    min_position = Position.RESTING
    min_level = 1

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        buf, _ = take_arg(argument)

        if ch.has_bonus(BonusTrait.LONER):
            ch.send("You can not group as you prefer to be alone.\r\n")
            return
        if not buf:
            _print_group(ch)
            return
        if ch.master is not None:
            act("You cannot enroll group members without being head of a group.", ch, to=To.ACTOR)
            return
        if buf.lower() == "all":
            _perform_group(ch, ch)
            found = 0
            for foll in ch.followers:
                found += _perform_group(ch, foll)
            if not found:
                ch.send("Everyone following you is already in your group.\r\n")
            return
        vict = get_char_vis(ch, SearchTarget(buf), FindFlag.CHAR_ROOM)
        if vict is None:
            ch.send(g.config_info.play.NOPERSON)
        elif vict.master is not ch and vict is not ch:
            act("$N must follow you to enter your group.", ch, vict=vict, to=To.ACTOR)
        elif has_flag(vict, AffFlag.GROUP):
            _kicked_out(ch, vict)
            set_flag(vict, AffFlag.GROUP, False)
        else:
            if not has_flag(ch, AffFlag.GROUP):
                ch.send("You form a group, with you as leader.\r\n")
                set_flag(ch, AffFlag.GROUP, True)
            _perform_group(ch, vict)


class CmdUngroup(Command):
    names = ("ungroup",)

    def execute(self) -> None:
        ch, argument = self.ch, self.args
        buf, _ = take_arg(argument)

        if not buf:
            if ch.master is not None or not has_flag(ch, AffFlag.GROUP):
                ch.send("But you lead no group!\r\n")
                return
            for fol in ch.followers:
                if not has_flag(fol, AffFlag.GROUP):
                    continue
                set_flag(fol, AffFlag.GROUP, False)
                act("$N has disbanded the group.", fol, vict=ch, to=To.ACTOR)
                fol.combatexpertise = 0
                if not has_flag(fol, AffFlag.CHARM):
                    fol.stop_following()
            set_flag(ch, AffFlag.GROUP, False)
            ch.combatexpertise = 0
            ch.send("You disband the group.\r\n")
            return
        tch = self.find_char(SearchTarget(buf), FindFlag.CHAR_ROOM, "There is no such person!\r\n")
        if self.reject(tch):
            return
        if tch.master is not ch:
            ch.send("That person is not following you!\r\n")
            return
        if not has_flag(tch, AffFlag.GROUP):
            ch.send("That person isn't in your group.\r\n")
            return
        set_flag(tch, AffFlag.GROUP, False)
        tch.combatexpertise = 0
        _kicked_out(ch, tch)
        if not has_flag(tch, AffFlag.CHARM):
            tch.stop_following()


class CmdSplit(Command):
    names = ("split",)
    min_position = Position.SITTING
    min_level = 1
    min_admin = AdminLevel.IMMORTAL

    def execute(self) -> None:
        ch, argument = self.ch, self.args
        if ch.is_npc():
            return
        buf, _ = take_arg(argument)
        if not is_number(buf):
            ch.send("How much zenni do you wish to split with your group?\r\n")
            return
        amount = parse_int(buf)
        if amount <= 0:
            ch.send("Sorry, you can't do that.\r\n")
            return
        if amount > ch.gold:
            ch.send("You don't seem to have that much gold to split.\r\n")
            return
        # Everyone in the group here shares: the leader, and the players following them (but ch, counted with the
        # leader)
        k = ch.master or ch

        def shares_here(fol: Character) -> bool:
            return has_flag(fol, AffFlag.GROUP) and not fol.is_npc() and fol is not ch and fol.location == ch.location

        num = (1 if has_flag(k, AffFlag.GROUP) and k.location == ch.location else 0) + sum(
            1 for fol in k.followers if shares_here(fol)
        )
        if num <= 0 or not has_flag(ch, AffFlag.GROUP):
            ch.send("With whom do you wish to share your gold?\r\n")
            return
        ch.gold -= amount
        share, rest = amount // num, amount % num
        ch.gold += share

        msg = f"{ch.display_name()} splits {amount} zenni; you receive {share}.\r\n"
        if rest:
            msg += (
                f"{rest} zenni {'was' if rest == 1 else 'were'} not splitable, so {ch.display_name()} keeps the "
                "money.\r\n"
            )
        if has_flag(k, AffFlag.GROUP) and k.location == ch.location and not k.is_npc() and k is not ch:
            k.gold += share
            k.send(f"{msg}")
        for foll in k.followers:
            if not shares_here(foll):
                continue
            foll.gold += share
            foll.send(f"{msg}")
        ch.send(f"You split {amount} zenni among {num} members -- {share} zenni each.\r\n")
        if rest:
            ch.send(f"{rest} zenni {'was' if rest == 1 else 'were'} not splitable, so you keep the money.\r\n")
            ch.gold += rest


# What each letter of prompt shows, in the order all/on and none/off set them
_PROMPT_PARTS: tuple[tuple[str, PrefFlag], ...] = (
    ("p", PrefFlag.DISPHP),
    ("s", PrefFlag.DISPMOVE),
    ("k", PrefFlag.DISPKI),
    ("t", PrefFlag.DISPTNL),
    ("f", PrefFlag.FURY),
    ("h", PrefFlag.DISTIME),
    ("g", PrefFlag.DISGOLD),
    ("l", PrefFlag.DISPRAC),
    ("m", PrefFlag.DISHUTH),
    ("c", PrefFlag.DISPERC),
)


class CmdDisplay(Command):
    names = (Name("display", "disp"), Name("prompt", "pro"))

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if ch.is_npc():
            ch.send("Mosters don't need displays.  Go away.\r\n")
            return
        argument = skip_spaces(argument)
        if not argument:
            ch.send("Usage: prompt { P | K | T | S | F | H | G | L | C | M | all/on | none/off }\r\n")
            return
        all_ = argument.lower() == "on" or argument.lower() == "all"
        if all_ or argument.lower() == "off" or argument.lower() == "none":
            for _, flag in _PROMPT_PARTS:
                set_flag(ch, flag, all_)
        else:
            for c in argument:
                flag = next((f for letter, f in _PROMPT_PARTS if letter == lower(c)), None)
                if flag is None:
                    ch.send("Usage: prompt { P | K | T | S | F | H | G | L | all/on | none/off }\r\n")
                    return
                if flag == PrefFlag.FURY and ch.race is not Race.HALFBREED:
                    ch.send("Only halfbreeds use fury.\r\n")
                toggle_flag(ch, flag)
        ch.send(g.config_info.play.OK)


class Report(Command):
    """Files a bug, typo or idea (report) in its log."""

    log: ClassVar[str]

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        tmp = asctime_text(g.now())
        if ch.is_npc():
            ch.send("Monsters can't have ideas - Go away.\r\n")
            return
        text = delete_doubledollar(skip_spaces(argument))
        if not text:
            ch.send("That must be a mistake...\r\n")
            return
        g.send_to_imm(f"[A new {self.name} has been filed by: {ch.display_name()}]\r\n")

        if report_size(g, self.log) >= g.config_info.operation.max_filesize:
            ch.send("Sorry, the file is full right now.. try again later.\r\n")
            return
        entry = (
            f"@D[@WUser: @c{ch.account_name():<10}@D] [@WChar: @C{ch.display_name():<10}@D] [@WRoom: "
            f"@G{ch.location.shown:<4}@D] [@WDate: @Y{tmp[4:]:>6.6}@D]@b \n-----------@w\n{text}\n"
            "@D-------------------------------@n\n"
        )
        if not add_report(g, self.log, entry):
            print("SYSERR: do_gen_write", file=sys.stderr)
            ch.send("Could not open the file.  Sorry.\r\n")
            return
        ch.send("Okay.  Thanks!\r\n")


class CmdBug(Report):
    names = ("bug",)
    log = "bugs"


class CmdTypo(Report):
    names = ("typo",)
    log = "typos"


class CmdReport(Report):
    names = (Name("report", "repor"),)
    log = "ideas"


# What file can show, to immortals of at least the level (the logs players write to, and the invalid names, are in
# the database: _IN_DATABASE)
_FILES: tuple[tuple[str, int, str], ...] = (
    ("none", 6, "Does Nothing"),
    ("bug", AdminLevel.IMMORTAL, "../data/misc/bugs"),
    ("typo", AdminLevel.IMMORTAL, "../data/misc/typos"),
    ("report", AdminLevel.IMMORTAL, "../data/misc/ideas"),
    ("xnames", 4, "../data/misc/xnames"),
    ("levels", 4, "../log/levels"),
    ("rip", 4, "../log/rip"),
    ("players", 4, "../log/newplayers"),
    ("rentgone", 4, "../log/rentgone"),
    ("errors", 4, "../log/errors"),
    ("godcmds", 4, "../log/godcmds"),
    ("syslog", AdminLevel.IMMORTAL, "../syslog"),
    ("crash", AdminLevel.IMMORTAL, "../syslog.CRASH"),
    ("immlog", AdminLevel.IMMORTAL, "../data/misc/request"),
    ("customs", AdminLevel.IMMORTAL, "../data/misc/customs"),
    ("todo", 5, "../todo"),
)


_IN_DATABASE = {"bug": "bugs", "typo": "typos", "report": "ideas", "immlog": "request", "customs": "customs"}


def _file_lines(g: GameWorld, name: str, path: str, wanted: int) -> str | None:
    if name in _IN_DATABASE:
        return report_lines(g, _IN_DATABASE[name], wanted)
    if name == "xnames":
        try:
            return text_pages.last_lines(etc_reader(g, "invalid_names"), wanted)
        except LoadError:
            return None
    return last_lines(path, wanted)


class CmdFile(Command):
    names = (Name("file", "fi"),)
    min_position = Position.SLEEPING
    min_admin = AdminLevel.IMMORTAL

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        argument = skip_spaces(argument)
        if not argument:
            buf = "USAGE: file <option> <num lines>\r\n\r\nFile options:\r\n"
            for name, level, path in _FILES[1:]:
                if level <= ch.admlevel:
                    buf += f"{name:<15}{path}\r\n"
            ch.send(buf)
            return
        field_, rest = take_arg(argument)
        value, rest = take_arg(rest)

        f = next((row for row in _FILES if row[0].startswith(field_)), None)
        if f is None:
            ch.send("That is not a valid option!\r\n")
            return
        if ch.admlevel < f[1]:
            ch.send("You are not godly enough to view that file!\r\n")
            return
        req_lines = parse_int(value) if value else 15  # default is the last 15 lines

        buf = _file_lines(g, f[0], f[2], req_lines)
        if buf is None:
            mudlog(
                g,
                LogLevel.BRIEF,
                AdminLevel.IMPLEMENTOR,
                True,
                f"SYSERR: Error opening file {f[2]} using 'file' command.",
            )
            return
        ch.send(buf)


class CmdAlias(Command):
    names = (Name("alias", "ali"),)

    def execute(self) -> None:
        do_alias(self.ch, self.args)

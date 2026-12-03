"""General player commands, as libs/dbat/src/commands/other/player.cpp (split from act.other.c): spar, quit, save,
practice and skills, visible, title, group, ungroup, split, display (prompt), bug/typo/idea, the toggles, and file.

Dying on quitting while unconscious raises until fighting is ported (P5h)."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

import sys
from typing import ClassVar

from dbat.commands.base import Command, Name
from dbat.commands.informative.look import look_at_room
from dbat.commands.objects import auction_seller, stop_auction
from dbat.commands.other.dragonballs import dball_count
from dbat.consts import (
    BUG_FILE,
    IDEA_FILE,
    MAX_TITLE_LENGTH,
    TYPO_FILE,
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
    act_to,
)
from dbat.db.objsave import Crash_crashsave, Crash_rentsave
from dbat.db.players.aliases import do_alias, write_aliases
from dbat.db.players.pfile import save_char
from dbat.entities import Character
from dbat.entities.character_utils import (
    send_to_imm,
)
from dbat.entities.flags import has_flag, set_flag, toggle_flag
from dbat.entities.game_world import game_now
from dbat.entities.room_utils import room_of
from dbat.io.load_error import load_error
from dbat.io.paths import file_size
from dbat.io.reader import line_cursor, text_reader
from dbat.io.writer import append_file
from dbat.net.messages import act, act_msgs, act_target, act_triple
from dbat.net.output import write_to_output
from dbat.races import Race
from dbat.skills import Spell
from dbat.structs import GameWorld, room_vnum
from dbat.systems.fight import die
from dbat.systems.guild import list_skills
from dbat.systems.local_limits import set_title
from dbat.systems.search import get_char_vis, search_target
from dbat.util.args import skip_spaces, take_arg
from dbat.util.asserts import nn
from dbat.util.ctype import lower
from dbat.util.formatting import str_format
from dbat.util.log import mudlog
from dbat.util.stringutils import (
    add_commas,
    asctime_text,
    delete_doubledollar,
    is_number,
    parse_int,
    str_eq_nocase,
    until_nul,
)
from dbat.vnum import opt_ge, opt_gt, opt_le, opt_lt, raw_or_none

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
        g, ch = self.g, self.ch
        if ch.is_npc():
            return
        if has_flag(ch, PlayerFlag.SPAR):
            act(g, "@wYou cease your sparring stance.@n", False, ch, None, None, act_target(act_to.actor))
            act(g, "@C$n@w ceases $s sparring stance.@n", False, ch, None, None, act_target(act_to.room))
        else:
            act(g, "@wYou move into your sparring stance.@n", False, ch, None, None, act_target(act_to.actor))
            act(g, "@C$n@w moves into $s sparring stance.@n", False, ch, None, None, act_target(act_to.room))
        toggle_flag(ch, PlayerFlag.SPAR)


def _cannot_quit(g: GameWorld, ch: Character) -> str:
    """Why ch can't quit here, if they can't."""
    room = ch.in_room
    if has_flag(room_of(g, room), RoomFlag.PAST):
        return "This is the past, you can't quit here!\r\n"
    if opt_ge(room, room_vnum(2002)) and opt_le(room, room_vnum(2011)):
        return "You can't quit in the arena!\r\n"
    if opt_ge(room, room_vnum(101)) and opt_le(room, room_vnum(139)):
        return "You can't quit in the mud school!\r\n"
    if opt_ge(room, room_vnum(19800)) and opt_le(room, room_vnum(19899)):
        return "You can't quit in a pocket dimension!\r\n"
    if room == room_vnum(2069):
        return "You can't quit here!\r\n"
    return ""


def _remember_load_room(g: GameWorld, ch: Character) -> None:
    """Where ch loads back in next time, if not where they were: anywhere but the void, the past or a pocket
    dimension."""
    room = ch.in_room
    if (
        room is not None
        and room not in (room_vnum(0), room_vnum(1))
        and (opt_lt(room, room_vnum(19800)) or opt_gt(room, room_vnum(19899)))
    ):
        ch.load_room = room


class CmdQuit(Command):
    names = ("quit", "qui")  # qui takes the abbreviations: only the whole word quits

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if ch.is_npc() or ch.desc is None:
            return
        why = _cannot_quit(g, ch)
        if why:
            ch.send(why)
            return
        mind = ch.mindlink
        if mind is not None and not ch.linker:
            ch.send("@RYou feel like the mind that is linked with yours is preventing you from quiting!@n\r\n")
            if mind.in_room is not None:
                look_at_room(g, mind.in_room, ch, 0)
                ch.send("You get an impression of where this interference is originating from.\r\n")
            return
        if ch.in_room == room_vnum(2070):
            ch.send("You can't quit here!\r\n")
            return
        if dball_count(g, ch):
            ch.send("You can not quit while you have dragon balls! Place them somewhere first.")
            return

        desc = nn(ch.desc)
        if self.name != self.key():
            ch.send("You have to type quit--no less, to quit!\r\n")
        elif ch.position == Position.FIGHTING:
            ch.send("No way!  You're fighting for your life!\r\n")
        elif ch.position < Position.STUNNED:
            ch.send("You die before your time...\r\n")
            die(g, ch, None)
        else:
            act(g, "$n has left the game.", True, ch, None, None, act_target(act_to.room))
            mudlog(
                g,
                LogLevel.NORMAL,
                max(AdminLevel.IMMORTAL, ch.invis_level),
                True,
                "{} has quit the game.",
                ch.display_name(),
            )
            ch.send("Goodbye, friend.. Come back soon!\r\n")
            if ch.follower_ids or ch.master is not None:
                ch.drop_followers()
            if ch is auction_seller(g):
                stop_auction(g, AuctionState.QUIT_CANCEL, None)
            # If someone is quitting in their house, let them load back here. (The past was refused above.)
            _remember_load_room(g, ch)
            Crash_rentsave(g, ch, 0)
            ch.extract()  # Char is saved before extracting.
        # Remove any snoopers
        if desc.snoop_by is not None:
            write_to_output(g, desc.snoop_by, "Your victim is no longer among us.\r\n")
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
                write_aliases(g, ch)
                save_char(g, ch)
                Crash_crashsave(g, ch)
                _remember_load_room(g, ch)
                return
        write_aliases(g, ch)
        _remember_load_room(g, ch)
        save_char(g, ch)
        Crash_crashsave(g, ch)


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
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)
        if not ch.is_npc():
            list_skills(g, ch, arg)


def _appear(g: GameWorld, ch: Character) -> None:
    """(fight.cpp) ch visible again."""
    if ch.is_affected_by(Spell.INVISIBILITY):
        ch.remove_affects_of(Spell.INVISIBILITY)
    if has_flag(ch, AffFlag.INVISIBLE):
        set_flag(ch, AffFlag.INVISIBLE, False)
    if has_flag(ch, AffFlag.HIDE):
        set_flag(ch, AffFlag.HIDE, False)
    act(g, "$n slowly fades into existence.", False, ch, None, None, act_target(act_to.room))


class CmdVisible(Command):
    names = (Name("visible", "vis"),)
    min_position = Position.RESTING
    min_level = 1

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if ch.admlevel:
            ch.invis_level = 0  # perform_immort_vis()
        elif has_flag(ch, AffFlag.INVISIBLE):
            _appear(g, ch)
            ch.send("You break the spell of invisibility.\r\n")
        else:
            ch.send("You are already visible.\r\n")


class CmdTitle(Command):
    names = ("title",)
    priority = 10

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        text = delete_doubledollar(skip_spaces(argument))
        if ch.is_npc():
            ch.send("Your title is fine... go away.\r\n")
        elif has_flag(ch, PlayerFlag.NOTITLE):
            ch.send("You can't title yourself -- you shouldn't have abused it!\r\n")
        elif "(" in text or ")" in text:
            ch.send("Titles can't contain the ( or ) characters.\r\n")
        elif len(text) > MAX_TITLE_LENGTH:
            ch.send("Sorry, titles can't be longer than {:d} characters.\r\n", MAX_TITLE_LENGTH)
        else:
            set_title(g, ch, until_nul(text))
            ch.send("Okay, you're now {} {}.\r\n", ch.display_name(), ch.display_title())


def _perform_group(g: GameWorld, ch: Character, vict: Character) -> bool:
    """vict joins ch's group, if they will."""
    if has_flag(vict, AffFlag.GROUP) or not ch.can_see(vict):
        return False
    if vict.has_bonus(BonusTrait.LONER):
        act(g, "$n is the loner type and refuses to be in your group.", True, vict, None, ch, act_target(act_to.vict))
        return False
    set_flag(vict, AffFlag.GROUP, True)
    act_triple(
        g,
        act_msgs(
            "$N is now a member of your group." if ch is not vict else "",
            "You are now a member of $n's group.",
            "$N is now a member of $n's group.",
        ),
        ch,
        None,
        vict,
    )
    return True


def _kicked_out(g: GameWorld, ch: Character, vict: Character) -> None:
    act_triple(
        g,
        act_msgs(
            "$N is no longer a member of your group." if ch is not vict else "",
            "You have been kicked out of $n's group!",
            "$N has been kicked out of $n's group!",
        ),
        ch,
        None,
        vict,
    )


def _group_line(g: GameWorld, k: Character, role: str, low: bool) -> str:
    """A member's line in the group list: L for the leader, F for a follower; red powerlevel when they're low."""
    return str_format(
        "@g{}@D: @w$N @W- @D[@RPL@Y: @{}{} @CKi@Y: @c{} @GST@Y: @c{}@D] [@w{:>2d} {} {}@D]{}",
        role,
        "r" if low else "c",
        add_commas(k.current_power_level()),
        add_commas(k.current_ki()),
        add_commas(k.current_stamina()),
        k.total_level(),
        k.sensei_abbreviation(),
        k.race_abbreviation(),
        "@n" if role == "L" else "",
    )


def _print_group(g: GameWorld, ch: Character) -> None:
    if not has_flag(ch, AffFlag.GROUP):
        ch.send("But you are not the member of a group!\r\n")
        return
    ch.send("Your group consists of:\r\n")
    k = ch.master or ch
    # quirk: the leader is measured two ways, so between them gets no line, and when both hold, the red one
    buf = ""
    if has_flag(k, AffFlag.GROUP):
        ch.send("@D----------------@n\r\n")
        if k.current_power_level() > k.effective_maximum_power_level() // 10:
            buf = _group_line(g, k, "L", False)
        if k.current_power_level() <= (k.effective_maximum_power_level() - k.carried_weight()) // 10:
            buf = _group_line(g, k, "L", True)
        act(g, buf, False, ch, None, k, act_target(act_to.actor))
    for fol in k.followers:
        if not has_flag(fol, AffFlag.GROUP):
            continue
        ch.send("@D----------------@n\r\n")
        low = fol.current_power_level() <= (fol.effective_maximum_power_level() - fol.carried_weight()) // 10
        act(g, _group_line(g, fol, "F", low), False, ch, None, fol, act_target(act_to.actor))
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
            _print_group(g, ch)
            return
        if ch.master is not None:
            act(
                g,
                "You cannot enroll group members without being head of a group.",
                False,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            return
        if str_eq_nocase(buf, "all"):
            _perform_group(g, ch, ch)
            found = 0
            for foll in ch.followers:
                found += _perform_group(g, ch, foll)
            if not found:
                ch.send("Everyone following you is already in your group.\r\n")
            return
        vict = get_char_vis(g, ch, search_target(buf), FindFlag.CHAR_ROOM)
        if vict is None:
            ch.send(g.config_info.play.NOPERSON)
        elif vict.master is not ch and vict is not ch:
            act(g, "$N must follow you to enter your group.", False, ch, None, vict, act_target(act_to.actor))
        elif has_flag(vict, AffFlag.GROUP):
            _kicked_out(g, ch, vict)
            set_flag(vict, AffFlag.GROUP, False)
        else:
            if not has_flag(ch, AffFlag.GROUP):
                ch.send("You form a group, with you as leader.\r\n")
                set_flag(ch, AffFlag.GROUP, True)
            _perform_group(g, ch, vict)


class CmdUngroup(Command):
    names = ("ungroup",)

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        buf, _ = take_arg(argument)

        if not buf:
            if ch.master is not None or not has_flag(ch, AffFlag.GROUP):
                ch.send("But you lead no group!\r\n")
                return
            for fol in ch.followers:
                if not has_flag(fol, AffFlag.GROUP):
                    continue
                set_flag(fol, AffFlag.GROUP, False)
                act(g, "$N has disbanded the group.", True, fol, None, ch, act_target(act_to.actor))
                fol.combatexpertise = 0
                if not has_flag(fol, AffFlag.CHARM):
                    fol.stop_following()
            set_flag(ch, AffFlag.GROUP, False)
            ch.combatexpertise = 0
            ch.send("You disband the group.\r\n")
            return
        tch = self.find_char(search_target(buf), FindFlag.CHAR_ROOM, "There is no such person!\r\n")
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
        _kicked_out(g, ch, tch)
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
        ch.gold = ch.gold - amount  # quirk: before knowing there's anyone to share it with, so it's lost if not

        # Everyone in the group here shares: the leader, and the players following them (but ch, counted with the leader)
        k = ch.master or ch

        def shares_here(fol: Character) -> bool:
            return has_flag(fol, AffFlag.GROUP) and not fol.is_npc() and fol is not ch and fol.in_room == ch.in_room

        num = (1 if has_flag(k, AffFlag.GROUP) and k.in_room == ch.in_room else 0) + sum(
            1 for fol in k.followers if shares_here(fol)
        )
        if num <= 0 or not has_flag(ch, AffFlag.GROUP):
            ch.send("With whom do you wish to share your gold?\r\n")
            return
        share, rest = amount // num, amount % num
        ch.gold = ch.gold + share

        msg = str_format("{} splits {:d} zenni; you receive {:d}.\r\n", ch.display_name(), amount, share)
        if rest:
            msg += str_format(
                "{:d} zenni {} not splitable, so {} keeps the money.\r\n",
                rest,
                "was" if rest == 1 else "were",
                ch.display_name(),
            )
        if has_flag(k, AffFlag.GROUP) and k.in_room == ch.in_room and not k.is_npc() and k is not ch:
            k.gold = k.gold + share
            k.send("{}", msg)
        for foll in k.followers:
            if not shares_here(foll):
                continue
            foll.gold = foll.gold + share
            foll.send("{}", msg)
        ch.send("You split {:d} zenni among {:d} members -- {:d} zenni each.\r\n", amount, num, share)
        if rest:
            ch.send("{:d} zenni {} not splitable, so you keep the money.\r\n", rest, "was" if rest == 1 else "were")
            ch.gold = ch.gold + rest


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
        all_ = str_eq_nocase(argument, "on") or str_eq_nocase(argument, "all")
        if all_ or str_eq_nocase(argument, "off") or str_eq_nocase(argument, "none"):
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
    """Files a bug, typo or idea (report) in its file."""

    filename: ClassVar[str]

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        tmp = asctime_text(game_now(g))
        if ch.is_npc():
            ch.send("Monsters can't have ideas - Go away.\r\n")
            return
        text = delete_doubledollar(skip_spaces(argument))
        if not text:
            ch.send("That must be a mistake...\r\n")
            return
        send_to_imm(g, str_format("[A new {} has been filed by: {}]\r\n", self.name, ch.display_name()))

        try:
            size = file_size(self.filename)
        except OSError as e:
            print(f"SYSERR: Can't stat() file: {e.strerror}", file=sys.stderr)
            return
        if size >= g.config_info.operation.max_filesize:
            ch.send("Sorry, the file is full right now.. try again later.\r\n")
            return
        entry = str_format(
            "@D[@WUser: @c{:<10}@D] [@WChar: @C{:<10}@D] [@WRoom: @G{:<4d}@D] [@WDate: @Y{:>6.6}@D]@b \n-----------@w\n{}\n@D-------------------------------@n\n",
            ch.account_name(),
            ch.display_name(),
            raw_or_none(ch.in_room),
            tmp[4:],
            text,
        )
        if not append_file(self.filename, entry):
            print("SYSERR: do_gen_write", file=sys.stderr)
            ch.send("Could not open the file.  Sorry.\r\n")
            return
        ch.send("Okay.  Thanks!\r\n")


class CmdBug(Report):
    names = ("bug",)
    filename = BUG_FILE


class CmdTypo(Report):
    names = ("typo",)
    filename = TYPO_FILE


class CmdReport(Report):
    names = (Name("report", "repor"),)
    filename = IDEA_FILE


# What file can show, to immortals of at least the level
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


class CmdFile(Command):
    names = (Name("file", "fi"),)
    min_position = Position.SLEEPING
    min_admin = AdminLevel.IMMORTAL

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        argument = skip_spaces(argument)
        if not argument:
            buf = "USAGE: file <option> <num lines>\r\n\r\nFile options:\r\n"
            for name, level, path in _FILES[1:]:  # quirk: listed by level, not admin level
                if level <= ch.total_level():
                    buf += str_format("{:<15}{}\r\n", name, path)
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

        try:
            req_file = text_reader.open(f[2])
        except load_error:
            mudlog(
                g,
                LogLevel.BRIEF,
                AdminLevel.IMPLEMENTOR,
                True,
                "SYSERR: Error opening file {} using 'file' command.",
                f[2],
            )
            return
        # Counted as the get_line() loop counted them: a line with no line end at the end of the file isn't (quirk)
        start = req_file.here()
        lines = line_cursor(req_file)
        num_lines = 0
        lines.next()
        while not lines.eof:
            num_lines += 1
            lines.next()
        req_file.go_back(start)
        req_lines = min(req_lines, num_lines, 5000)

        buf = ""
        cur_line = 0
        again = line_cursor(req_file)
        again.next()
        while not again.eof:
            cur_line += 1
            if cur_line > num_lines - req_lines:
                buf += str_format("{}\r\n", again.line)
            again.next()
        ch.send(buf)


class CmdAlias(Command):
    names = (Name("alias", "ali"),)

    def execute(self) -> None:
        do_alias(self.g, self.ch, self.args)

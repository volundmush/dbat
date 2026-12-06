"""God commands that change players, as libs/dbat/src/commands/wizard/players.cpp: approve, reward, permission,
interest, hell (lockout), advance, handout, restore, invis, wizutil (reroll, pardon, notitle, squelch, freeze, thaw,
unaffect), set and chown; perform_immort_vis().

Advancing a player gains them levels, which raises until levelling is ported (P5i)."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dbat.commands.base import Command, Name
from dbat.consts import (
    AEDIT_PERMISSION,
    HEDIT_PERMISSION,
    SECS_PER_MUD_YEAR,
    SKILL_TABLE_SIZE,
    AdminLevel,
    AffFlag,
    AuraColor,
    Condition,
    ConnectionState,
    EyeColor,
    FindFlag,
    HairColor,
    HairLength,
    HairStyle,
    LogLevel,
    PlayerFlag,
    Position,
    PrefFlag,
    Sex,
    SkillKind,
    SkinColor,
    WearSlot,
    act_to,
)
from dbat.entities import Character
from dbat.entities.characters import clear_char, desc_is_playing
from dbat.entities.field_paths import set_path, setter
from dbat.entities.flags import has_flag, set_flag, toggle_flag
from dbat.entities.relocate import char_to_room
from dbat.game_enum import GameEnum
from dbat.net.accounts import reward_offline_user, save_account
from dbat.net.messages import act, act_target
from dbat.skills import UNUSED_LABEL, Skill, label_of
from dbat.storage.players import account_exists, load_player, lockout_names, lockout_path, save_player, write_lockout
from dbat.structs import GameWorld, player_special_data, room_vnum, zone_vnum
from dbat.systems.class_ import level_exp, sensei_find
from dbat.systems.local_limits import gain_exp_regardless, set_title
from dbat.systems.races import race_find, racial_body_parts
from dbat.systems.rent import Crash_rentsave
from dbat.systems.search import get_char_vis, get_obj_in_list_vis, get_player_vis, isname, search_target
from dbat.systems.weather import star_phase
from dbat.util.args import skip_spaces, take_arg, take_word
from dbat.util.asserts import nn
from dbat.util.ctype import is_digit, is_space
from dbat.util.formatting import str_format
from dbat.util.log import mud_log, mudlog
from dbat.util.stringutils import (
    CAP,
    asctime_text,
    is_abbrev,
    is_number,
    parse_int,
    str_eq_nocase,
)
from dbat.vnum import raw_or_none, vnum_or_none
lazy from dbat.systems.guild import print_skills_by_type

__all__ = [
    "CmdAdvance",
    "CmdApprove",
    "CmdChown",
    "CmdFreeze",
    "CmdHandout",
    "CmdInterest",
    "CmdInvis",
    "CmdLockout",
    "CmdMute",
    "CmdNotitle",
    "CmdPermission",
    "CmdReroll",
    "CmdRestore",
    "CmdReward",
    "CmdSet",
    "CmdThaw",
    "CmdUnaffect",
    "WizUtil",
    "perform_immort_vis",
]


def _onoff(a: bool) -> str:
    """ONOFF()"""
    return "ON" if a else "OFF"


def _print_lockout(ch: Character) -> None:
    if ch.is_npc():
        return

    names = lockout_names()
    if names is None:
        ch.send("The lockout file does not exist.")
        return
    # Two names to a line, each once
    buf = "@b------------------[ @RLOCKOUT @b]------------------@n\n"
    first, odd = True, False
    for filler in names:
        if first or filler not in buf:
            if odd and not first:
                buf += str_format("{:<23}\n", filler)
            else:
                buf += str_format("{:<23}@D|@n", filler)
            odd = first or not odd
            first = False
    if odd:
        buf += "\n"
    buf += "@b------------------[ @RLOCKOUT @b]------------------@n\n"
    ch.send(buf)


def _lock_write(ch: Character, name: str) -> None:
    """Locks name out, or lets them back in if they were"""
    g = ch.world
    capped = CAP(name)

    names = lockout_names()
    if names is None:
        ch.send("The lockout file does not exist.")
        return
    kept: list[str] = []
    found = False
    for x, entry in enumerate(names):
        if x > 0 and str_eq_nocase(names[x - 1], entry):
            continue
        if not str_eq_nocase(entry, capped):
            names[x] = CAP(entry)  # CAP() capitalises in place
            kept.append(names[x])
        else:
            found = True
    if not found:
        kept.append(capped)
        g.send_to_all(
            str_format(
                "@rLOCKOUT@D: @WThe character, @C{}@W, was locked out of the MUD by @c{}@W.@n\r\n",
                capped,
                ch.display_name(),
            ),
        )
    else:
        g.send_to_all(
            str_format(
                "@rLOCKOUT@D: @WThe character, @C{}@W, has had lockout removed by @c{}@W.@n\r\n",
                capped,
                ch.display_name(),
            ),
        )
    mud_log("LOCKOUT: {} sentenced by {}.", capped, ch.display_name())
    g.log_imm_action(str_format("LOCKOUT: {} sentenced by {}.", capped, ch.display_name()))
    if not write_lockout(kept):
        mud_log("ERROR: could not save Lockout File, {}.", lockout_path() or "")


def _perform_immort_invis(ch: Character, level: int) -> None:
    g = ch.world
    for tch in g.room_people(ch.in_room):
        if tch is ch:
            continue
        if ch.invis_level <= tch.admlevel < level:
            act("You blink and suddenly realize that $n is gone.", False, ch, None, tch, act_target(act_to.vict))
        if tch.admlevel < ch.invis_level and tch.admlevel >= level:
            act("You suddenly realize that $n is standing beside you.", False, ch, None, tch, act_target(act_to.vict))
    ch.invis_level = level
    ch.send("Your invisibility level is {:d}.\r\n", level)


# The senior immortals, whom no one can lock out
_SENIOR_IMMORTALS = ("Iovan", "Fahl", "Xyron", "Samael")


class CmdApprove(Command):
    names = ("approve",)
    min_position = Position.STANDING
    min_admin = AdminLevel.IMMORTAL

    def execute(self) -> None:
        ch, argument = self.ch, self.args
        arg, _ = take_arg(argument)

        if not arg:
            ch.send("What player do you want to approve as having an acceptable bio?\r\n")
            return
        found = self.find_char(search_target(arg), FindFlag.CHAR_WORLD, "That player is not in the game.\r\n")
        if self.reject(found):
            return
        if has_flag(found, PlayerFlag.BIOGR):
            ch.send("They have already been approved. If this was made in error inform Iovan.\r\n")
            return
        set_flag(found, PlayerFlag.BIOGR, True)
        ch.send("They have now been approved.\r\n")


class CmdReward(Command):
    names = (Name("reward", "rewar"),)
    min_position = Position.RESTING
    min_admin = AdminLevel.IMMORTAL

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, rest = take_arg(argument)
        arg2, rest = take_arg(rest)

        if not arg or not arg2:
            ch.send("Syntax: reward (target) (amount)\r\nThis is either a positive number or a negative.\r\n")
            return
        if not account_exists(arg):
            ch.send("That is not a recognised user file.\r\n")
            return
        amt = parse_int(arg2)
        if amt == 0:
            ch.send("That is pointless don't you think? Try an amount higher than 0.\r\n")
            return

        vict: Character | None = None  # the last of the user's characters playing
        for k in g.each_connection():
            if (
                k.connected == ConnectionState.PLAYING
                and k.character is not None
                and not k.character.is_npc()
                and str_eq_nocase(k.account.user, arg)
            ):
                vict = k.character

        if vict is None:  # offline: the user file takes it
            if amt > 0:
                ch.send("@WYou award user @C{} @D(@G{:d}@D)@W RP points.@n\r\n", arg, amt)
                g.send_to_imm(
                    str_format("ROLEPLAY: User {} has been awarded {:d} RP points by {}.", arg, amt, ch.display_name()),
                )
            else:
                ch.send("@WYou deduct @D(@G{:d}@D)@W RP points from user @C{}@W.@n\r\n", amt, arg)
                g.send_to_imm(
                    str_format("ROLEPLAY: User {} has had {:d} RP points deducted by {}.", arg, amt, ch.display_name()),
                )
            g.log_imm_action(
                str_format("ROLEPLAY: {} has been awarded {:d} RP points by {}.", arg, amt, ch.display_name())
            )  # quirk: says awarded for a deduction too
            reward_offline_user(g, arg, amt)
            return

        if amt > 0:
            ch.send("@WYou award @C{} @D(@G{:d}@D)@W RP points.@n\r\n", vict.display_name(), amt)
            vict.send(
                "@D[@YROLEPLAY@D] @WYou have been awarded @D(@G{:d}@D)@W RP points by @C{}@W.@n\r\n",
                amt,
                ch.display_name(),
            )
            g.send_to_imm(
                str_format("ROLEPLAY: {} has been awarded {:d} RP points by {}.", arg, amt, ch.display_name())
            )
            g.log_imm_action(
                str_format("ROLEPLAY: {} has been awarded {:d} RP points by {}.", arg, amt, ch.display_name())
            )
        else:
            ch.send("@WYou deduct @D(@G{:d}@D)@W RP points from @C{}@W.@n\r\n", amt, vict.display_name())
            vict.send(
                "@D[@YROLEPLAY@D] @C{}@W deducts @D(@G{:d}@D)@W RP points from you.@n\r\n", ch.display_name(), amt
            )
            g.send_to_imm(
                str_format(
                    "ROLEPLAY: {} has had {:d} RP points deducted by {}.", vict.display_name(), amt, ch.display_name()
                ),
            )
            g.log_imm_action(
                str_format(
                    "ROLEPLAY: {} has had {:d} RP points deducted by {}.", vict.display_name(), amt, ch.display_name()
                ),
            )
        vict.rp = vict.rp + amt
        if 0 < amt <= 29:
            vict.trp = vict.trp + amt
        d = nn(vict.desc)
        d.account.rpp += amt
        save_account(d)


class CmdPermission(Command):
    names = (Name("permission", "permiss"),)
    min_admin = AdminLevel.IMMORTAL

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, rest = take_arg(argument)
        arg2, rest = take_arg(rest)

        if str_eq_nocase("restrict", arg):
            ch.send("You have restricted character creation to standard race slection.\r\n")
            g.send_to_imm(str_format("PERMISSION: {} restricted races again.", ch.display_name()))
            g.MAJIN_ALLOWED = False  # quirk: saiyans stay allowed
            return
        if not str_eq_nocase("unrestrict", arg):
            ch.send("You want to @Grestrict@n or @Gunrestrict@n?\r\n")
            return
        if str_eq_nocase("saiyan", arg2):
            ch.send("You have unrestricted saiyans for the very next character creation.\r\n")
            g.send_to_imm(str_format("PERMISSION: {} unrestricted saiyans.", ch.display_name()))
            g.SAIYAN_ALLOWED = True
        elif str_eq_nocase("majin", arg2):
            ch.send("You have unrestricted majins for the very next character creation.\r\n")
            g.send_to_imm(str_format("PERMISSION: {} unrestricted majins.", ch.display_name()))
            g.MAJIN_ALLOWED = True
        else:
            ch.send("You want to unrestrict which race? @Gsaiyan @nor @Gmajin@n?\r\n")


class CmdInterest(Command):
    names = (Name("interest", "inter"),)
    min_admin = AdminLevel.IMPLEMENTOR

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if ch.admlevel < AdminLevel.GREATER_GOD:
            ch.send("Huh!?\r\n")
            return
        if g.INTERESTTIME > 0:
            ch.send("INTEREST TIME: [{}]\r\n", asctime_text(g.INTERESTTIME))
            return
        ch.send("Interest time has been initiated!\r\n")
        g.INTERESTTIME = g.now() + 86400
        g.LASTINTEREST = g.now() + 86400


class CmdLockout(Command):
    names = (Name("lockout", "lock"),)
    min_position = Position.STANDING
    min_admin = AdminLevel.IMMORTAL

    def execute(self) -> None:
        ch, argument = self.ch, self.args
        arg, _ = take_arg(argument)

        if not arg:
            ch.send("Syntax: lockout (character)\n        lockout list\r\n")
            return
        if any(str_eq_nocase(arg, name) for name in _SENIOR_IMMORTALS):
            ch.send("What are you smoking? You can't lockout senior imms.\r\n")
            return
        if str_eq_nocase(arg, "list"):
            _print_lockout(ch)
            return

        vict = get_char_vis(ch, search_target(arg), FindFlag.CHAR_WORLD)
        if vict is None:
            _lock_write(ch, arg)
            return
        d = vict.desc
        Crash_rentsave(vict, 0)
        vict.extract()
        _lock_write(ch, vict.display_name())
        if d is not None and d.connected != ConnectionState.PLAYING:
            d.connected = ConnectionState.CLOSE
            d.character = None
            vict.desc = None


class CmdAdvance(Command):
    names = (Name("advance", "adv"),)
    min_admin = AdminLevel.GREATER_GOD

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        name, rest = take_arg(argument)
        level, rest = take_arg(rest)

        if not name:
            ch.send("Advance who?\r\n")
            return
        victim = get_char_vis(ch, search_target(name), FindFlag.CHAR_WORLD)
        if victim is None:
            ch.send("That player is not here.\r\n")
            return

        if victim.is_npc():
            ch.send("NO!  Not on NPC's.\r\n")
            return
        if not level:
            ch.send("[ 1 - 100 | demote ]\r\n")
            return
        newlevel = parse_int(level)
        if newlevel <= 0:
            if str_eq_nocase("demote", level):
                victim.level = 1
                victim.basepl = 150
                victim.baseki = 150
                victim.basest = 150
                ch.send("They have now been demoted!\r\n")
                victim.send("You were demoted to level 1!\r\n")
                return
            ch.send("That's not a level!\r\n")
            return
        if newlevel > 100:
            ch.send("100 is the highest possible level.\r\n")
            return
        if newlevel == victim.total_level():
            ch.send("They are already at that level.\r\n")
            return
        oldlevel = victim.total_level()
        if newlevel < victim.total_level():
            ch.send("You cannot demote a player.\r\n")
        else:
            act("$n makes some strange gestures.\r\n"
                "A strange feeling comes upon you, like a giant hand, light comes down\r\n"
                "from above, grabbing your body, which begins to pulse with colored\r\n"
                "lights from inside.\r\n\r\n"
                "Your head seems to be filled with demons from another plane as your\r\n"
                "body dissolves to the elements of time and space itself.\r\n\r\n"
                "Suddenly a silent explosion of light snaps you back to reality.\r\n\r\n"
                "You feel slightly different.", False, ch, None, victim, act_target(act_to.vict))  # fmt: skip

        ch.send(g.config_info.play.OK)

        if newlevel < oldlevel:
            mud_log(
                "(GC) {} demoted {} from level {:d} to {:d}.",
                ch.display_name(),
                victim.display_name(),
                oldlevel,
                newlevel,
            )
        else:
            mud_log(
                "(GC) {} has advanced {} to level {:d} (from {:d})",
                ch.display_name(),
                victim.display_name(),
                newlevel,
                oldlevel,
            )

        gain_exp_regardless(victim, level_exp(victim, newlevel) - victim.exp)
        save_player(victim)


class CmdHandout(Command):
    names = (Name("handout", "hand"),)
    min_position = Position.STANDING
    min_admin = AdminLevel.GOD

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if ch.admlevel < AdminLevel.GOD:
            ch.send("You can't do that.\r\n")
            return
        for j in g.each_connection():
            who = j.character
            if (
                desc_is_playing(j)
                and who is not None
                and ch is not who
                and who.admlevel < AdminLevel.IMMORTAL
                and not who.is_npc()
            ):
                who.practice_points = who.practice_points + 10

        g.send_to_all(str_format("@g{}@G hands out 10 practice sessions to everyone!@n\r\n", ch.display_name()))
        mud_log("{} gave a handout of 10 PS to everyone.", ch.display_name())
        g.log_imm_action(str_format("HANDOUT: {} has handed out 10 PS to everyone.", ch.display_name()))


class CmdRestore(Command):
    names = (Name("restore", "resto"),)
    min_admin = AdminLevel.GOD

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        buf, _ = take_arg(argument)

        if not buf:
            ch.send("Whom do you wish to restore?\r\n")
            return
        if is_abbrev(buf, "all"):
            g.send_to_imm(str_format("[Log: {} restored all.]", ch.display_name()))
            g.log_imm_action(str_format("RESTORE: {} has restored all players.", ch.display_name()))
            for j in g.each_connection():
                if desc_is_playing(j) and j.character is not None:
                    j.character.restore_by(ch)
            ch.send("Okay.\r\n")
            return
        vict = self.find_char(search_target(buf), FindFlag.CHAR_WORLD, g.config_info.play.NOPERSON)
        if self.reject(vict):
            return
        if not vict.is_npc() and ch is not vict and vict.admlevel >= ch.admlevel:
            ch.send("They don't need your help.\r\n")
            return
        vict.restore_by(ch)
        ch.send(g.config_info.play.OK)
        g.send_to_imm(str_format("[Log: {} restored {}.]", ch.display_name(), vict.display_name()))
        g.log_imm_action(str_format("RESTORE: {} has restored {}.", ch.display_name(), vict.display_name()))


def perform_immort_vis(ch: Character) -> None:
    ch.invis_level = 0


class CmdInvis(Command):
    names = (Name("invis", "invi"),)
    min_admin = AdminLevel.IMMORTAL

    def execute(self) -> None:
        ch, argument = self.ch, self.args
        if ch.is_npc():
            ch.send("You can't do that!\r\n")
            return

        arg, _ = take_arg(argument)
        if not arg:
            if ch.invis_level > 0:
                perform_immort_vis(ch)
            else:
                _perform_immort_invis(ch, ch.admlevel)
            return
        level = parse_int(arg)
        if level > ch.admlevel:
            ch.send("You can't go invisible above your own level.\r\n")
        elif level < 1:
            perform_immort_vis(ch)
        else:
            _perform_immort_invis(ch, level)


def _wiz_log_level(ch: Character) -> int:
    return max(AdminLevel.GOD, ch.invis_level)


class WizUtil(Command):
    """General base for wizcommands of the sort: cmd <player>"""

    def change(self, vict: Character) -> bool:
        """What the command does to vict: False if nothing was done, and nothing is to be saved."""
        raise NotImplementedError

    def execute(self) -> None:
        ch, argument = self.ch, self.args
        arg, _ = take_arg(argument)

        if not arg:
            ch.send("Yes, but for whom?!?\r\n")
            return
        vict = self.find_char(search_target(arg), FindFlag.CHAR_WORLD, "There is no such player.\r\n")
        if self.reject(vict):
            return
        if vict.is_npc():
            ch.send("You can't do that to a mob!\r\n")
            return
        if vict.admlevel > ch.admlevel:
            ch.send("Hmmm...you'd better not.\r\n")
            return
        if self.change(vict):
            save_player(vict)


class CmdReroll(WizUtil):
    names = (Name("reroll", "rero"),)
    min_admin = AdminLevel.IMPLEMENTOR

    def change(self, vict: Character) -> bool:
        ch = self.ch
        ch.send("Rerolling is not possible at this time, bug Iovan about it...\r\n")
        mud_log("(GC) {} has rerolled {}.", ch.display_name(), vict.display_name())
        ch.send("New stats: Str {:d}, Int {:d}, Wis {:d}, Dex {:d}, Con {:d}, Cha {:d}\r\n", vict.aff_abils.str, vict.aff_abils.intel, vict.aff_abils.wis, vict.aff_abils.dex, vict.aff_abils.con, vict.aff_abils.cha)  # fmt: skip
        return True


class CmdNotitle(WizUtil):
    names = ("notitle",)
    min_admin = AdminLevel.GOD

    def change(self, vict: Character) -> bool:
        g, ch = self.g, self.ch
        result = toggle_flag(vict, PlayerFlag.NOTITLE)
        mudlog(
            g,
            LogLevel.NORMAL,
            _wiz_log_level(ch),
            True,
            "(GC) Notitle {} for {} by {}.",
            _onoff(result),
            vict.display_name(),
            ch.display_name(),
        )
        ch.send("(GC) Notitle {} for {} by {}.\r\n", _onoff(result), vict.display_name(), ch.display_name())
        return True


class CmdMute(WizUtil):
    names = ("mute",)
    min_admin = AdminLevel.IMMORTAL

    def change(self, vict: Character) -> bool:
        g, ch = self.g, self.ch
        result = toggle_flag(vict, PlayerFlag.NOSHOUT)
        mudlog(
            g,
            LogLevel.BRIEF,
            _wiz_log_level(ch),
            True,
            "(GC) Squelch {} for {} by {}.",
            _onoff(result),
            vict.display_name(),
            ch.display_name(),
        )
        ch.send("(GC) Mute turned {} for {} by {}.\r\n", _onoff(result), vict.display_name(), ch.display_name())
        g.send_to_all(
            str_format(
                "@D[@RMUTE@D] @C{}@W has had mute turned @r{}@W by @C{}@W.\r\n",
                vict.display_name(),
                _onoff(result),
                ch.display_name(),
            ),
        )
        return True


class CmdFreeze(WizUtil):
    names = ("freeze",)
    min_admin = AdminLevel.IMMORTAL

    def change(self, vict: Character) -> bool:
        g, ch = self.g, self.ch
        refusal = ""
        if ch is vict:
            refusal = "Oh, yeah, THAT'S real smart...\r\n"
        elif ch.admlevel <= vict.admlevel:
            refusal = "Pfft...\r\n"
        elif has_flag(vict, PlayerFlag.FROZEN):
            refusal = "Your victim is already pretty cold.\r\n"
        if refusal:
            ch.send(refusal)
            return False
        set_flag(vict, PlayerFlag.FROZEN, True)
        vict.freeze_level = ch.admlevel
        vict.send("A bitter wind suddenly rises and drains every erg of heat from your body!\r\nYou feel frozen!\r\n")
        ch.send("Frozen.\r\n")
        act("A sudden cold wind conjured from nowhere freezes $n!", False, vict, None, None, act_target(act_to.room))
        mudlog(
            g,
            LogLevel.BRIEF,
            _wiz_log_level(ch),
            True,
            "(GC) {} frozen by {}.",
            vict.display_name(),
            ch.display_name(),
        )
        return True


class CmdThaw(WizUtil):
    names = ("thaw",)
    min_admin = AdminLevel.IMMORTAL

    def change(self, vict: Character) -> bool:
        g, ch = self.g, self.ch
        if not has_flag(vict, PlayerFlag.FROZEN):
            ch.send("Sorry, your victim is not morbidly encased in ice at the moment.\r\n")
            return False
        if vict.freeze_level > ch.admlevel:
            ch.send(
                "Sorry, a level {:d} God froze {}... you can't unfreeze {}.\r\n",
                vict.freeze_level,
                vict.display_name(),
                vict.him_her(),
            )
            return False
        mudlog(
            g,
            LogLevel.BRIEF,
            _wiz_log_level(ch),
            True,
            "(GC) {} un-frozen by {}.",
            vict.display_name(),
            ch.display_name(),
        )
        set_flag(vict, PlayerFlag.FROZEN, False)
        vict.send("A fireball suddenly explodes in front of you, melting the ice!\r\nYou feel thawed.\r\n")
        ch.send("Thawed.\r\n")
        act("A sudden fireball conjured from nowhere thaws $n!", False, vict, None, None, act_target(act_to.room))
        return True


class CmdUnaffect(WizUtil):
    names = ("unaffect",)
    min_admin = AdminLevel.GOD

    def change(self, vict: Character) -> bool:
        ch = self.ch
        # quirk: the C++ tested the affects array's address, never null, so never says the victim has none
        while vict.affected:
            vict.remove_affect(vict.affected[0])
        vict.affected_by = AffFlag(0)
        vict.send("There is a brief flash of light!\r\nYou feel slightly different.\r\n")
        ch.send("All spells removed.\r\n")
        return True


# ***************** The do_set function ***********************************

_PC, _NPC, _BOTH = 1, 2, 3
_MISC, _BINARY, _NUMBER = 0, 1, 2


@dataclass(slots=True)
class _setting:
    """One set being done: who to whom, and the value as each kind of field reads it."""

    g: GameWorld
    ch: Character
    vict: Character
    val: str  # as typed
    field: str
    value: int  # a NUMBER field's
    on: bool  # a BINARY field's

    def clamp(self, lo: int, hi: int) -> int:
        self.value = max(lo, min(hi, self.value))
        return self.value

    def says(self, text: str, done: bool) -> bool:
        self.ch.send("{}", text)
        return done

    def logged(self, what: str, totals: bool = False) -> bool:
        """Tells the immortals and the log, then works out the victim's stats again if asked to."""
        g, ch, vict = self.g, self.ch, self.vict
        mudlog(
            g,
            LogLevel.NORMAL,
            max(AdminLevel.GOD, ch.invis_level),
            True,
            "SET: {} has set {} for {}.",
            ch.display_name(),
            what,
            vict.display_name(),
        )
        g.log_imm_action(str_format("SET: {} has set {} for {}.", ch.display_name(), what, vict.display_name()))
        if totals:
            vict.affect_total()
        return True

    def not_godly_enough(self) -> bool:
        if self.ch.admlevel >= AdminLevel.IMPLEMENTOR or self.ch is self.vict:
            return False
        self.ch.send("You aren't godly enough for that!\r\n")
        return True


def _pref(flag: PrefFlag) -> Callable[[_setting], bool]:
    def apply(s: _setting) -> bool:
        set_flag(s.vict, flag, s.on)
        return True

    return apply


def _act_flag(flag: PlayerFlag) -> Callable[[_setting], bool]:
    def apply(s: _setting) -> bool:
        s.vict.set_player_flag(flag, s.on)
        return True

    return apply


def _does_nothing(s: _setting) -> bool:
    return s.says("This does nothing at the moment.\r\n", True)


def _condition(condition: Condition) -> Callable[[_setting], bool]:
    """Drunk, hunger and thirst: off, or 0 to 48."""

    def apply(s: _setting) -> bool:
        if str_eq_nocase(s.val, "off"):
            s.vict.set_condition(condition, -1)
            s.ch.send("{}'s {} now off.\r\n", s.vict.display_name(), s.field)
            return True
        if not is_number(s.val):
            return s.says("Must be 'off' or a value from 0 to 48.\r\n", False)
        s.value = parse_int(s.val)
        s.vict.set_condition(condition, s.clamp(0, 48))
        s.ch.send("{}'s {} set to {:d}.\r\n", s.vict.display_name(), s.field, s.value)
        return True

    return apply


def _look[L: GameEnum](family: type[L], set_: Callable[[Character, L], None]) -> Callable[[_setting], bool]:
    """A look, by its number. (The C++ took one past the last of most: a look with no word.)"""

    def apply(s: _setting) -> bool:
        look = family.by_id(s.value)
        if look is None:
            return s.says("You can't set it to that.\r\n", False)
        set_(s.vict, look)
        return True

    return apply


def _aura(s: _setting) -> bool:
    s.vict.aura = nn(AuraColor.by_id(s.clamp(0, len(AuraColor) - 1)))
    return s.logged("aura")


def _affects_again(s: _setting) -> bool:
    s.vict.affect_total()
    return True


def _cant_set(s: _setting) -> bool:
    return s.says("Can't set that!\r\n", False)


def _practices(s: _setting) -> bool:
    if not s.vict.level:
        return _does_nothing(s)  # race practices (skill_points) no longer exist
    s.vict.practice_points = s.clamp(0, 10000)
    return s.logged("PS")


def _set_title(s: _setting) -> bool:
    set_title(s.vict, s.val)
    s.ch.send("{}'s title is now: {}\r\n", s.vict.display_name(), s.vict.display_title())
    return True


def _set_nosummon(s: _setting) -> bool:
    _pref(PrefFlag.SUMMONABLE)(s)
    s.ch.send("Nosummon {} for {}.\r\n", _onoff(not s.on), s.vict.display_name())
    return True


def _set_invis(s: _setting) -> bool:
    if s.not_godly_enough():
        return False
    s.vict.invis_level = s.clamp(0, s.vict.admlevel)
    return True


def _set_frozen(s: _setting) -> bool:
    if s.ch is s.vict and s.on:
        return s.says("Better not -- could be a long winter!\r\n", False)
    return _act_flag(PlayerFlag.FROZEN)(s)


def _set_level(s: _setting) -> bool:
    if not s.vict.is_npc() and s.value > 100:
        return s.says("You can't do that.\r\n", False)
    s.vict.level = max(0, s.value)
    return True


def _set_room(s: _setting) -> bool:
    rnum = room_vnum(s.value)
    if s.g.room(rnum) is None:
        return s.says("No room exists with that number.\r\n", False)
    if s.vict.in_room is not None:  # Another Eric Green special.
        s.vict.leave()
    char_to_room(s.vict, rnum)
    return True


def _set_class(s: _setting) -> bool:
    sensei = sensei_find(s.val)
    if sensei is None:
        return s.says("That is not a class.\r\n", False)
    s.vict.sensei = sensei
    return True


def _set_loadroom(s: _setting) -> bool:
    if str_eq_nocase(s.val, "off"):
        set_flag(s.vict, PlayerFlag.LOADROOM, False)
        s.vict.load_room = None
        return True
    if not is_number(s.val):
        return s.says("Must be 'off' or a room's virtual number.\r\n", False)
    room = room_vnum(parse_int(s.val))
    if s.g.room(room) is None:
        return s.says("That room does not exist!\r\n", False)
    set_flag(s.vict, PlayerFlag.LOADROOM, True)
    s.vict.load_room = room
    s.ch.send("{} will enter at room #{:d}.\r\n", s.vict.display_name(), raw_or_none(s.vict.load_room))
    return True


def _set_idnum(s: _setting) -> bool:
    if s.ch.idnum == 0 or s.vict.is_npc():
        return False
    s.vict.idnum = s.value
    return True


def _set_passwd(s: _setting) -> bool:
    if s.ch.idnum > 1:
        return s.says("Please don't use this command, yet.\r\n", False)
    if s.ch.admlevel < 10:
        return s.says("NO.\r\n", False)
    return True


def _set_sex(s: _setting) -> bool:
    sex = Sex.find(s.val)
    if sex is None:
        return s.says("Must be 'male', 'female', or 'neutral'.\r\n", False)
    s.vict.sex = sex
    return True


def _set_age(s: _setting) -> bool:
    if s.value < 2 or s.value > 20000:  # Arbitrary limits.
        return s.says("Ages 2 to 20000 accepted.\r\n", False)
    # May not display the exact age specified, due to the integer division used elsewhere. -gg 5/27/98
    s.vict.time.birth = s.g.now() - (s.value * SECS_PER_MUD_YEAR)
    return True


def _set_height(s: _setting) -> bool:
    s.vict.height = s.value
    return _affects_again(s)


def _set_weight(s: _setting) -> bool:
    s.vict.weight = s.value
    return _affects_again(s)


def _set_olc(s: _setting) -> bool:
    if is_abbrev(s.val, "socials") or is_abbrev(s.val, "actions"):
        s.vict.olc_zone = AEDIT_PERMISSION
    elif is_abbrev(s.val, "hedit"):
        s.vict.olc_zone = HEDIT_PERMISSION
    elif is_abbrev(s.val, "off"):
        s.vict.olc_zone = None
    elif not is_number(s.val):
        return s.says("Value must be either 'socials', 'actions', 'hedit', 'off' or a zone number.\r\n", False)
    else:
        s.vict.olc_zone = vnum_or_none(zone_vnum, parse_int(s.val))
    return True


def _set_race(s: _setting) -> bool:
    # quirk: by the setter's sex, not the victim's
    race = race_find(s.val, s.ch.sex, not s.vict.is_npc())
    if race is None:
        return s.says("That is not a valid race for them.\r\n", False)
    s.vict.race = race
    racial_body_parts(s.vict)
    return True


def _set_adminlevel(s: _setting) -> bool:
    if s.vict.admlevel >= s.ch.admlevel and s.vict is not s.ch:
        return s.says("Permission denied.\r\n", False)
    if s.value < AdminLevel.MORTAL or s.value > s.ch.admlevel:
        return s.says("You can't set it to that.\r\n", False)
    s.vict.set_admin_level(AdminLevel(s.value))
    return True


def _set_phase(s: _setting) -> bool:
    if s.vict.desc is None:
        return s.says("They aren't even in the game!\r\n", True)
    star_phase(s.g, s.vict, s.clamp(0, 2))
    return True


def _logged_set(
    set_: Callable[[Character, int], None],
    what: str,
    lo: int | None = None,
    hi: int | None = None,
    totals: bool = False,
) -> Callable[[_setting], bool]:
    """A number set (clamped, if bounds are given) and logged."""

    def apply(s: _setting) -> bool:
        set_(s.vict, s.clamp(lo, hi) if lo is not None and hi is not None else s.value)
        return s.logged(what, totals)

    return apply


def _quiet_set(set_: Callable[[Character, int], None], lo: int, hi: int) -> Callable[[_setting], bool]:
    def apply(s: _setting) -> bool:
        set_(s.vict, s.clamp(lo, hi))
        return True

    return apply


def _done_set(set_: Callable[[Character, int], None], lo: int, hi: int) -> Callable[[_setting], bool]:
    def apply(s: _setting) -> bool:
        set_(s.vict, s.clamp(lo, hi))
        return s.says("Done.\r\n", True)

    return apply


@dataclass(frozen=True, slots=True)
class _set_field:
    name: str
    level: int
    pcnpc: int
    type: int
    apply: Callable[[_setting], bool]  # True if something changed, to be saved


# Matched exactly, then by prefix, in this order.
_SET_FIELDS = (
    _set_field("brief", AdminLevel.GOD, _PC, _BINARY, _pref(PrefFlag.BRIEF)),
    _set_field("invstart", AdminLevel.GOD, _PC, _BINARY, _act_flag(PlayerFlag.INVSTART)),
    _set_field("title", AdminLevel.GOD, _PC, _MISC, _set_title),
    _set_field("nosummon", AdminLevel.GREATER_GOD, _PC, _BINARY, _set_nosummon),
    _set_field("maxpl", AdminLevel.BUILDER, _BOTH, _NUMBER, _logged_set(setter("max_hit"), "maxpl")),
    _set_field("maxki", AdminLevel.BUILDER, _BOTH, _NUMBER, _logged_set(setter("max_mana"), "maxki")),
    _set_field("maxst", AdminLevel.BUILDER, _BOTH, _NUMBER, _logged_set(setter("max_move"), "maxsta")),
    _set_field("pl", AdminLevel.BUILDER, _BOTH, _NUMBER, _does_nothing),  # the legacy hit field it set no longer exists
    _set_field(
        "ki", AdminLevel.BUILDER, _BOTH, _NUMBER, _does_nothing
    ),  # the legacy mana field it set no longer exists
    _set_field(
        "sta", AdminLevel.BUILDER, _BOTH, _NUMBER, _does_nothing
    ),  # the legacy move field it set no longer exists
    _set_field(
        "align", AdminLevel.BUILDER, _BOTH, _NUMBER, _logged_set(setter("alignment"), "align", -1000, 1000, True)
    ),
    _set_field("str", AdminLevel.BUILDER, _BOTH, _NUMBER, _logged_set(setter("real_abils.str"), "str", 0, 100, True)),
    _set_field(
        "stradd",
        AdminLevel.IMPLEMENTOR,
        _BOTH,
        _NUMBER,
        lambda s: s.says("Setting str_add does nothing now.\r\n", True),
    ),
    _set_field(
        "int", AdminLevel.BUILDER, _BOTH, _NUMBER, _logged_set(setter("real_abils.intel"), "intel", 0, 100, True)
    ),
    _set_field("wis", AdminLevel.BUILDER, _BOTH, _NUMBER, _logged_set(setter("real_abils.wis"), "wis", 0, 100, True)),
    _set_field("dex", AdminLevel.BUILDER, _BOTH, _NUMBER, _logged_set(setter("real_abils.dex"), "dex", 0, 100, True)),
    _set_field("con", AdminLevel.BUILDER, _BOTH, _NUMBER, _logged_set(setter("real_abils.con"), "con", 0, 100, True)),
    _set_field("cha", AdminLevel.BUILDER, _BOTH, _NUMBER, _logged_set(setter("real_abils.cha"), "speed", 0, 100, True)),
    _set_field(
        "ac", AdminLevel.IMPLEMENTOR, _BOTH, _NUMBER, _logged_set(setter("armor"), "armor index", -100, 500, True)
    ),
    _set_field("zenni", AdminLevel.BUILDER, _BOTH, _NUMBER, _logged_set(setter("gold"), "zenni", 0, 100000000)),
    _set_field("bank", AdminLevel.BUILDER, _PC, _NUMBER, _logged_set(setter("bank_gold"), "bank", 0, 100000000)),
    _set_field("exp", AdminLevel.BUILDER, _BOTH, _NUMBER, _logged_set(setter("exp"), "exp", 0, 50000000)),
    _set_field("accuracy", AdminLevel.VICE_ADMIN, _BOTH, _NUMBER, _does_nothing),
    _set_field("damage", AdminLevel.VICE_ADMIN, _BOTH, _NUMBER, _does_nothing),  # damage mod no longer exists
    _set_field("invis", AdminLevel.IMPLEMENTOR, _PC, _NUMBER, _set_invis),
    _set_field(
        "nohassle",
        AdminLevel.VICE_ADMIN,
        _PC,
        _BINARY,
        lambda s: not s.not_godly_enough() and _pref(PrefFlag.NOHASSLE)(s),
    ),
    _set_field("frozen", AdminLevel.GREATER_GOD, _PC, _BINARY, _set_frozen),
    _set_field("practices", AdminLevel.BUILDER, _PC, _NUMBER, _practices),
    _set_field("lessons", AdminLevel.IMPLEMENTOR, _PC, _NUMBER, _practices),
    _set_field("drunk", AdminLevel.GOD, _BOTH, _MISC, _condition(Condition.DRUNK)),
    _set_field("hunger", AdminLevel.BUILDER, _BOTH, _MISC, _condition(Condition.HUNGER)),
    _set_field("thirst", AdminLevel.BUILDER, _BOTH, _MISC, _condition(Condition.THIRST)),
    _set_field("killer", AdminLevel.GOD, _PC, _BINARY, _act_flag(PlayerFlag.KILLER)),
    _set_field("thief", AdminLevel.GOD, _PC, _BINARY, _act_flag(PlayerFlag.THIEF)),
    _set_field("level", AdminLevel.GREATER_GOD, _BOTH, _NUMBER, _set_level),
    _set_field("room", AdminLevel.IMPLEMENTOR, _BOTH, _NUMBER, _set_room),
    _set_field("roomflag", AdminLevel.VICE_ADMIN, _PC, _BINARY, _pref(PrefFlag.ROOMFLAGS)),
    _set_field("siteok", AdminLevel.VICE_ADMIN, _PC, _BINARY, _act_flag(PlayerFlag.SITEOK)),
    _set_field("deleted", AdminLevel.IMPLEMENTOR, _PC, _BINARY, _act_flag(PlayerFlag.DELETED)),
    _set_field("class", AdminLevel.VICE_ADMIN, _BOTH, _MISC, _set_class),
    _set_field("nowizlist", AdminLevel.GOD, _PC, _BINARY, _act_flag(PlayerFlag.NOWIZLIST)),
    _set_field("quest", AdminLevel.GOD, _PC, _BINARY, _pref(PrefFlag.QUEST)),
    _set_field("loadroom", AdminLevel.VICE_ADMIN, _PC, _MISC, _set_loadroom),
    _set_field("color", AdminLevel.GOD, _PC, _BINARY, _pref(PrefFlag.COLOR)),
    _set_field("idnum", AdminLevel.IMPLEMENTOR, _PC, _NUMBER, _set_idnum),
    _set_field("passwd", AdminLevel.IMPLEMENTOR, _PC, _MISC, _set_passwd),
    _set_field("nodelete", AdminLevel.GOD, _PC, _BINARY, _act_flag(PlayerFlag.NODELETE)),
    _set_field("sex", AdminLevel.VICE_ADMIN, _BOTH, _MISC, _set_sex),
    _set_field("age", AdminLevel.VICE_ADMIN, _BOTH, _NUMBER, _set_age),
    _set_field("height", AdminLevel.GOD, _BOTH, _NUMBER, _set_height),
    _set_field("weight", AdminLevel.GOD, _BOTH, _NUMBER, _set_weight),
    _set_field("olc", AdminLevel.GREATER_GOD, _PC, _MISC, _set_olc),
    _set_field("race", AdminLevel.VICE_ADMIN, _PC, _MISC, _set_race),
    _set_field(
        "trains",
        AdminLevel.VICE_ADMIN,
        _PC,
        _NUMBER,
        lambda s: (set_path(s.vict, "ability_trains", s.clamp(0, 500)), True)[1],
    ),
    _set_field(
        "feats",
        AdminLevel.VICE_ADMIN,
        _PC,
        _NUMBER,
        lambda s: (set_path(s.vict, "feat_points", s.clamp(0, 500)), True)[1],
    ),
    _set_field("ethic", AdminLevel.GOD, _BOTH, _NUMBER, _affects_again),
    _set_field("unused1", AdminLevel.GREATER_GOD, _BOTH, _NUMBER, _affects_again),
    _set_field("unused2", AdminLevel.GREATER_GOD, _BOTH, _NUMBER, _affects_again),
    _set_field("adminlevel", AdminLevel.GREATER_GOD, _PC, _NUMBER, _set_adminlevel),
    _set_field("hairl", AdminLevel.VICE_ADMIN, _PC, _NUMBER, _look(HairLength, setter("hairl"))),
    _set_field("hairs", AdminLevel.VICE_ADMIN, _PC, _NUMBER, _look(HairStyle, setter("hairs"))),
    _set_field("hairc", AdminLevel.VICE_ADMIN, _PC, _NUMBER, _look(HairColor, setter("hairc"))),
    _set_field("skin", AdminLevel.VICE_ADMIN, _PC, _NUMBER, _look(SkinColor, setter("skin"))),
    _set_field("eye", AdminLevel.VICE_ADMIN, _PC, _NUMBER, _look(EyeColor, setter("eye"))),
    _set_field("basepl", AdminLevel.BUILDER, _BOTH, _NUMBER, _logged_set(setter("basepl"), "basepl")),
    _set_field("baseki", AdminLevel.BUILDER, _BOTH, _NUMBER, _logged_set(setter("baseki"), "baseki")),
    _set_field("basest", AdminLevel.BUILDER, _BOTH, _NUMBER, _logged_set(setter("basest"), "basest")),
    _set_field(
        "droom",
        AdminLevel.GREATER_GOD,
        _BOTH,
        _NUMBER,
        lambda s: (set_path(s.vict, "droom", room_vnum(s.clamp(0, 20000))), True)[1],
    ),
    _set_field("absorbs", AdminLevel.GREATER_GOD, _BOTH, _NUMBER, _logged_set(setter("absorbs"), "absorbs", 0, 3)),
    _set_field(
        "ugp",
        AdminLevel.GREATER_GOD,
        _BOTH,
        _NUMBER,
        lambda s: (set_path(s.vict, "upgrade", s.vict.upgrade + s.clamp(1, 1000)), s.logged("upgrade points"))[1],
    ),
    _set_field("aura", AdminLevel.IMMORTAL, _BOTH, _NUMBER, _aura),
    _set_field("trp", AdminLevel.GREATER_GOD, _BOTH, _NUMBER, lambda s: s.says("Use the reward command.\r\n", True)),
    _set_field("boost", AdminLevel.GREATER_GOD, _BOTH, _NUMBER, _quiet_set(setter("boosts"), -1000, 1000)),
    _set_field("multi", AdminLevel.IMPLEMENTOR, _PC, _BINARY, _act_flag(PlayerFlag.MULTP)),
    _set_field("deaths", AdminLevel.BUILDER, _BOTH, _NUMBER, _logged_set(setter("dcount"), "death count", -1000, 1000)),
    _set_field("user", AdminLevel.IMPLEMENTOR, _PC, _MISC, lambda s: s.says("No.", True)),
    _set_field("phase", AdminLevel.IMMORTAL, _PC, _NUMBER, _set_phase),
    _set_field(
        "racial", AdminLevel.IMMORTAL, _PC, _NUMBER, lambda s: (s.vict.set_racial_preference(s.clamp(1, 3)), True)[1]
    ),
    _set_field("slots", AdminLevel.IMMORTAL, _PC, _NUMBER, _logged_set(setter("skill_slots"), "skill slots", 1, 1000)),
    _set_field("feature", AdminLevel.IMMORTAL, _PC, _BINARY, lambda s: (set_path(s.vict, "feature", ""), True)[1]),
    _set_field(
        "tclass", AdminLevel.VICE_ADMIN, _PC, _NUMBER, _logged_set(setter("transclass"), "transformation class", 1, 3)
    ),
    _set_field("clones", AdminLevel.IMPLEMENTOR, _PC, _NUMBER, _done_set(setter("clones"), 1, 3)),
    _set_field("armor", AdminLevel.IMPLEMENTOR, _PC, _NUMBER, _done_set(setter("armor"), 0, 1000000)),
)

# What a field no one has heard of is taken as.
_UNKNOWN_FIELD = _set_field("", 0, _BOTH, _MISC, _cant_set)


def _find_set_field(field: str) -> _set_field:
    found = next((f for f in _SET_FIELDS if field == f.name), None)
    if found is None:
        found = next((f for f in _SET_FIELDS if f.name.startswith(field)), None)
    return found if found is not None else _UNKNOWN_FIELD


def _strtoll(s: str) -> int:
    """strtoll(s, nullptr, 10): leading spaces, a sign and digits, held to a long long's range; 0 for none."""
    i = 0
    while i < len(s) and is_space(s[i]):
        i += 1
    negative = False
    if i < len(s) and s[i] in "+-":
        negative = s[i] == "-"
        i += 1
    start = i
    while i < len(s) and is_digit(s[i]):
        i += 1
    if i == start:
        return 0
    v = int(s[start:i])
    v = -v if negative else v
    return max(-(2**63), min(2**63 - 1, v))


def _perform_set(ch: Character, vict: Character, f: _set_field, val_arg: str) -> bool:
    # Check to make sure all the levels are correct
    g = ch.world
    if ch.admlevel != AdminLevel.IMPLEMENTOR and not vict.is_npc() and ch.admlevel <= vict.admlevel and vict is not ch:
        ch.send("Maybe that's not such a great idea...\r\n")
        return False
    if ch.admlevel < f.level:
        ch.send("You are not godly enough for that!\r\n")
        return False

    # Make sure the PC/NPC is correct
    if vict.is_npc() and not (f.pcnpc & _NPC):
        ch.send("You can't do that to a beast!\r\n")
        return False
    if not vict.is_npc() and not (f.pcnpc & _PC):
        ch.send("That can only be done to a beast!\r\n")
        return False

    s = _setting(g, ch, vict, val_arg, f.name, 0, False)
    if f.type == _BINARY:
        off = val_arg in ("off", "no")
        s.on = val_arg in ("on", "yes")
        if not s.on and not off:
            ch.send("Value must be 'on' or 'off'.\r\n")
            return False
        ch.send("{} {} for {}.\r\n", f.name, _onoff(s.on), vict.display_name())
    elif f.type == _NUMBER:
        s.value = _strtoll(val_arg)
        ch.send("{}'s {} set to {:d}.\r\n", vict.display_name(), f.name, s.value)
    else:
        ch.send(g.config_info.play.OK)

    return f.apply(s)


class CmdSet(Command):
    names = ("set",)
    min_admin = AdminLevel.IMMORTAL

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        name, rest = take_word(argument)
        rest = skip_spaces(rest)
        is_file = is_player = False

        if name == "file":
            is_file = True
            name, rest = take_word(rest)
            rest = skip_spaces(rest)
        elif str_eq_nocase(name, "player"):
            is_player = True
            name, rest = take_word(rest)
            rest = skip_spaces(rest)
        elif str_eq_nocase(name, "mob"):
            name, rest = take_word(rest)
            rest = skip_spaces(rest)

        field, rest = take_word(rest)
        value = skip_spaces(rest)  # the rest of the line

        if not name or not field:
            ch.send("Usage: set <victim> <field> <value>\r\n")
            return

        # find the target
        player_i = 0
        if is_player:
            found = get_player_vis(ch, search_target(name), FindFlag.CHAR_WORLD)
            if found is None:
                ch.send("There is no such player.\r\n")
                return
            vict = found
        elif not is_file:
            found = get_char_vis(ch, search_target(name), FindFlag.CHAR_WORLD)
            if found is None:
                ch.send("There is no such creature.\r\n")
                return
            vict = found
        else:
            # try to load the player off disk
            vict = Character(g)
            clear_char(vict)
            vict.player_specials = player_special_data()
            player_i = load_player(name, vict)
            if player_i < 0:
                vict.free()
                ch.send("There is no such player.\r\n")
                return
            if vict.admlevel >= ch.admlevel:
                vict.free()
                ch.send("Sorry, you can't do that.\r\n")
                return

        # save the character if a change was made
        if _perform_set(ch, vict, _find_set_field(field), value):
            if is_file:
                vict.pfilepos = player_i
                save_player(vict)
                ch.send("Saved in file.\r\n")
            elif not vict.is_npc():
                save_player(vict)

        # free the memory if we allocated it earlier
        if is_file:
            vict.free()


class CmdChown(Command):
    names = (Name("chown", "cho"),)
    min_level = 1
    min_admin = AdminLevel.IMPLEMENTOR

    def execute(self) -> None:
        ch, argument = self.ch, self.args
        buf2, rest = take_arg(argument)
        buf3, rest = take_arg(rest)

        if not buf2:
            ch.send("Syntax: chown <object> <character>.\r\n")
            return
        victim = self.find_char(search_target(buf3), FindFlag.CHAR_WORLD, "No one by that name here.\r\n")
        if self.reject(victim):
            return
        refusal = ""
        if victim is ch:
            refusal = "Are you sure you're feeling ok?\r\n"
        elif victim.total_level() >= ch.total_level():
            refusal = "That's really not such a good idea.\r\n"
        elif not buf3:
            refusal = "Syntax: chown <object> <character>.\r\n"
        if refusal:
            ch.send(refusal)
            return

        # What they wear by that name comes off first
        taken_off = False
        for i in WearSlot:
            worn = victim.equipment[i]
            if worn is not None and ch.can_see_object(worn) and isname(buf2, worn.name):
                victim.inventory.add(victim.equipment.unequip(i))
                taken_off = True
        # then it's looked for, as the victim sees, among what they carry
        t = search_target(buf2)
        obj = get_obj_in_list_vis(victim, t, victim.carrying)
        buf2 = t.name  # the finder took off any "2."
        if obj is None and not taken_off:
            ch.send("{} does not appear to have the {}.\r\n", victim.display_name(), buf2)
            return
        # quirk: if something came off but can't be found, the gestures are made with nothing

        act(
            "@n$n makes a magical gesture and $p@n flies from $N to $m.",
            False,
            ch,
            obj,
            victim,
            act_target(act_to.notvict),
        )
        act(
            "@n$n makes a magical gesture and $p@n flies away from you to $m.",
            False,
            ch,
            obj,
            victim,
            act_target(act_to.vict),
        )
        act(
            "@nYou make a magical gesture and $p@n flies away from $N to you.",
            False,
            ch,
            obj,
            victim,
            act_target(act_to.actor),
        )
        if obj is None:  # (the quirk above) the C++'s move of nothing, logged
            mud_log("SYSERR: NULL object passed to obj_from_char.")
        else:
            obj.leave()
        ch.inventory.add(obj)
        save_player(ch)
        save_player(victim)


def do_skillset(ch: Character, argument: str) -> None:
    g = ch.world
    name, rest = take_arg(argument)

    if not name:  # no arguments. print an informative text
        ch.send("Syntax: skillset <name> '<skill>' <value>\r\nSkill being one of the following:\r\n")
        qend = 0
        for i in range(SKILL_TABLE_SIZE):
            if label_of(i) == UNUSED_LABEL:  # This is valid.
                continue
            ch.send("{:>18}", label_of(i))
            if qend % 4 == 3:
                ch.send("\r\n")
            qend += 1
        if qend % 4 != 0:
            ch.send("\r\n")
        return

    vict = get_char_vis(ch, search_target(name), FindFlag.CHAR_WORLD)
    if vict is None:
        ch.send(g.config_info.play.NOPERSON)
        return
    if vict.is_npc():
        ch.send("NPCs don't have skills.\r\n")
        return
    rest = skip_spaces(rest)

    # If there is no chars in argument
    if not rest:
        text = "\r\nSkills:\r\n"
        text += print_skills_by_type(vict, SkillKind.SKILL, "")
        text += "\r\nSpells:\r\n"
        text += print_skills_by_type(vict, SkillKind.SPELL, "")
        if g.config_info.play.enable_languages:
            text += "\r\nLanguages:\r\n"
            text += print_skills_by_type(vict, SkillKind.SKILL | SkillKind.LANG, "")
        ch.send(text)
        return

    if rest[0] != "'":
        ch.send("Skill must be enclosed in: ''\r\n")
        return
    # Locate the closing quote; the magic words between are lowercased
    close = rest.find("'", 1)
    if close == -1:
        ch.send("Skill must be enclosed in: ''\r\n")
        return
    skillname = rest[1:close].lower()
    skill = Skill.find(skillname)
    if skill is None:
        ch.send("Unrecognized skill.\r\n")
        return
    rest = rest[close + 1 :]  # skip to next parameter
    buf, rest = take_arg(rest)

    if not buf:
        ch.send("Learned value expected.\r\n")
        return
    value = parse_int(buf)
    if value < 0:
        ch.send("Minimum value for learned is 0.\r\n")
        return

    vict.set_skill_base(skill, value)
    mudlog(g, LogLevel.BRIEF, AdminLevel.IMMORTAL, True, "skillset: {} changed {}'s '{}' to {:d}.", ch.display_name(),
           vict.display_name(), skill.label, value)  # fmt: skip
    ch.send("You change {}'s {} to {:d}.\r\n", vict.display_name(), skill.label, value)


class CmdSkillset(Command):
    names = ("skillset",)
    min_position = Position.SLEEPING
    min_admin = AdminLevel.GREATER_GOD

    def execute(self) -> None:
        do_skillset(self.ch, self.args)

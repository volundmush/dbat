"""Role-play points, immortal action logs, hints and poses, as libs/dbat/src/commands/other/rp.cpp (split from
act.other.c): log_imm_action and log_custom, rpp (the rewards menu), commune, pose, the hints, and think.

Custom equipment and restringing start the custom object editor, which raises until the OLC menus are ported (P6)."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

import sys
from collections.abc import Callable
from dataclasses import dataclass

from dbat.commands.base import Command, Name
from dbat.commands.misc.rpp import disp_rpp_store, handle_rpp_store, rpp_feature
from dbat.consts import (
    BONUS_CLUMSY,
    BONUS_DULL,
    BONUS_FOOLISH,
    BONUS_FRAIL,
    BONUS_GMEMORY,
    BONUS_SLOW,
    BONUS_WIMP,
    CUSTOM_FILE,
    PULSE_2SEC,
    REQUEST_FILE,
    AdminLevel,
    AffFlag,
    ExtraFlag,
    Position,
    act_to,
)
from dbat.db.players.pfile import save_char
from dbat.entities import Character, Object
from dbat.entities.character_utils import (
    send_to_imm,
)
from dbat.entities.field_paths import getter, setter
from dbat.entities.flags import has_flag
from dbat.entities.game_world import game_now
from dbat.entities.objects import read_object
from dbat.io.paths import file_size
from dbat.io.writer import append_file
from dbat.net.accounts import save_account
from dbat.net.messages import act, act_target
from dbat.races import Race
from dbat.skills import Skill
from dbat.structs import GameWorld, descriptor_data, obj_vnum
from dbat.systems.class_ import level_exp
from dbat.systems.races import bring_to_cap
from dbat.systems.search import get_obj_in_list_vis, search_target
from dbat.util.args import skip_spaces, take_word
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import asctime_text, parse_int, str_eq_nocase
lazy from dbat.olc.obj_edit import start_custom_order, start_restring

__all__ = ["CmdCommune", "CmdPose", "CmdRpp", "CmdThink", "hint_system", "log_custom", "log_imm_action"]


def log_imm_action(g: GameWorld, text: str) -> None:
    """An immortal's deed, written to the request file (unless it has grown too big)."""
    try:
        size = file_size(REQUEST_FILE)
    except OSError as e:
        print(f"SYSERR: Can't stat() file: {e.strerror}", file=sys.stderr)
        return
    if size >= g.config_info.operation.max_filesize * 4:
        return
    if not append_file(REQUEST_FILE, str_format("{:<15.15} :: {}\n", asctime_text(game_now(g))[4:], text)):
        print("SYSERR: log_imm_action", file=sys.stderr)


def log_custom(g: GameWorld, d: descriptor_data, obj: Object) -> None:
    """A custom piece of equipment bought, written to the custom file (unless it has grown too big)."""
    try:
        size = file_size(CUSTOM_FILE)
    except OSError as e:
        print(f"SYSERR: Can't stat() file: {e.strerror}", file=sys.stderr)
        return
    if size >= g.config_info.operation.max_filesize * 4:
        return
    assert d.character is not None
    if not append_file(CUSTOM_FILE, str_format("@D[@cUser@W: @R{:<20} @cName@W: @C{:<20} @cCustom@W: @Y{}@D]\n",
                                               d.character.account_name(), d.character.display_name(),
                                               obj.short_description)):  # fmt: skip
        print("SYSERR: log_custom", file=sys.stderr)


_SHORT_OF_RPP = "You do not have enough RPP for that selection.\r\n"
# quirk: the stat and aura choices say this too
_NOT_ACCEPTABLE = "That is not an acceptable option for changing alignment.\r\n"


def _short_of(g: GameWorld, ch: Character, pay: int, why: str = _SHORT_OF_RPP) -> bool:
    """Sends why and returns True when ch can't pay."""
    if ch.rp >= pay:
        return False
    ch.send("{}", why)
    return True


def _pay_rpp(g: GameWorld, ch: Character, pay: int) -> None:
    ch.rp = ch.rp - pay
    d = ch.desc
    assert d is not None
    d.acct.rpp = ch.rp
    save_account(d)
    save_char(g, ch)
    ch.send("@R{:d}@W RPP paid for your selection. Enjoy!@n\r\n", pay)
    send_to_imm(g, str_format("RPP Purchase: {} {:d}", ch.display_name(), pay))


def _experience_price(ch: Character) -> int:
    return max(1, 1 + ch.total_level() // 40)


def _show_rewards(g: GameWorld, ch: Character) -> None:
    ch.send("@C                             Rewards Menu\n")
    ch.send("@b  ------------------------------------------------------------------\n")
    ch.send("  @C1@D)@R Disabled            @D[@G -- RPP @D]  @C2@D)@R Disabled              @D[@G -- RPP @D]@n\n")
    ch.send("  @C3@D)@c Custom Equipment    @D[@G 20 RPP @D]  @C4@D)@c Alignment Change      @D[@G 20 RPP @D]\n")
    ch.send("  @C5@D)@c 7,500 zenni         @D[@G  1 RPP @D]  @C6@D)@c +2 To A Stat          @D[@G  2 RPP @D]\n")
    ch.send("  @C7@D)@c +750 PS             @D[@G  4 RPP @D]  @C8@D)@R Disabled               @D[@G -- RPP @D]\n")
    ch.send(
        "  @C9@D)@c 50{} TNL Exp         @D[@G{:>3d} RPP @D] @C10@D)@c Aura Change           @D[@G  2 RPP @D]\n",
        "%",
        _experience_price(ch),
    )
    ch.send(" @C11@D)@c Reach Softcap       @D[@G  5 RPP @D] @C12@D)@c RPP Store             @D[@G ?? RPP @D]\n")
    ch.send(" @C13@D)@c Extra Feature       @D[@G  1 RPP @D] @C14@D)@c Restring Equipment    @D[@G  1 RPP @D]\n")
    ch.send(" @C15@D)@c Extra Skillslot     @D[@G  3 RPP @D] @C16@D)@R Disabled              @D[@G -- RPP @D]@n\n")
    ch.send("@b  ------------------------------------------------------------------@n\n")
    ch.send("@D                           [@YYour RPP@D:@G {:>3d}@D]@n\n", ch.rp)
    ch.send("\nSyntax: rpp (num)\n")


# A reward does what it can and returns what it costs: 0 when it charged nothing.
type _reward = Callable[[GameWorld, Character, str], int]


def _disabled(g: GameWorld, ch: Character, arg: str) -> int:
    return 0


def _house_capsule(g: GameWorld, ch: Character, arg: str) -> int:
    """quirk: the menu calls this one disabled"""
    if _short_of(g, ch, 6500, "Nice try but you don't have enough RPP for that.\r\n"):
        return 0
    ch.send("You now have an Excel House Capsule!\r\n")
    ch.inventory.add(read_object(g, obj_vnum(6)))
    return 6500


def _custom_equipment(g: GameWorld, ch: Character, arg: str) -> int:
    if _short_of(g, ch, 20, "You need at least 20 RPP to initiate a custom equipment build.\r\n"):
        return 0
    start_custom_order(g, nn(ch.desc))
    return 0


@dataclass(frozen=True, slots=True)
class _alignment_choice:
    word: str
    says: str
    value: int


_ALIGNMENTS = (
    _alignment_choice("evil", "Evil", -750),
    _alignment_choice("sorta-evil", "Sorta Evil", -50),
    _alignment_choice("neutral", "Neutral", 0),
    _alignment_choice("sorta-good", "Sorta Good", 51),
    _alignment_choice("good", "Good", 300),
)


def _alignment(g: GameWorld, ch: Character, arg: str) -> int:
    if _short_of(g, ch, 20):
        return 0
    if not arg:
        ch.send("What do you want to change your alignment to? (evil, sorta-evil, neutral, sorta-good, good)")
        return 0
    it = next((a for a in _ALIGNMENTS if str_eq_nocase(arg, a.word)), None)
    if it is None:
        ch.send("{}", _NOT_ACCEPTABLE)
        return 0
    ch.send("You change your alignment to {}.\r\n", it.says)
    ch.alignment = it.value
    return 20


def _zenni(g: GameWorld, ch: Character, arg: str) -> int:
    if _short_of(g, ch, 1):
        return 0
    ch.bank_gold = ch.bank_gold + 7500
    ch.send("Your bank zenni has been increased by 7,500\r\n")
    return 1


@dataclass(frozen=True, slots=True)
class _raised_stat:
    word: str
    name: str
    negative: int  # the trait that caps it at 70
    real: Callable[[Character], int]
    set_real: Callable[[Character, int], None]
    current: Callable[[Character], int]


_RAISED_STATS = (
    _raised_stat(
        "str", "strength", BONUS_WIMP, getter("real_abils.str"), setter("real_abils.str"), getter("aff_abils.str")
    ),
    _raised_stat(
        "con", "constitution", BONUS_FRAIL, getter("real_abils.con"), setter("real_abils.con"), getter("aff_abils.con")
    ),
    _raised_stat(
        "int",
        "intelligence",
        BONUS_DULL,
        getter("real_abils.intel"),
        setter("real_abils.intel"),
        getter("aff_abils.intel"),
    ),
    _raised_stat(
        "wis", "wisdom", BONUS_FOOLISH, getter("real_abils.wis"), setter("real_abils.wis"), getter("aff_abils.wis")
    ),
    _raised_stat(
        "spd", "speed", BONUS_SLOW, getter("real_abils.cha"), setter("real_abils.cha"), getter("aff_abils.cha")
    ),
    _raised_stat(
        "agl", "speed", BONUS_CLUMSY, getter("real_abils.dex"), setter("real_abils.dex"), getter("aff_abils.dex")
    ),  # quirk: speed
)


def _raise_stat(g: GameWorld, ch: Character, arg: str) -> int:
    if _short_of(g, ch, 2):
        return 0
    if not arg:
        ch.send("What stat? (str, con, int, wis, spd, agl)")
        return 0
    it = next((s for s in _RAISED_STATS if str_eq_nocase(arg, s.word)), None)
    if it is None:
        ch.send("{}", _NOT_ACCEPTABLE)
        return 0
    if ch.bonuses[it.negative] > 0 and it.real(ch) >= 70:
        ch.send("You can't because that stat maxes at 70 due to a trait negative.\r\n")
        return 0
    if it.current(ch) >= 100:
        ch.send("100 is the maximum for any stat.\r\n")
        return 0
    ch.send("You increase your {} by 2.\r\n", it.name)
    it.set_real(ch, it.real(ch) + 2)
    return 2


def _practice(g: GameWorld, ch: Character, arg: str) -> int:
    if _short_of(g, ch, 4):
        return 0
    ch.practice_points = ch.practice_points + 750
    ch.send("Your practices have been increased by 750\r\n")
    return 4


def _experience(g: GameWorld, ch: Character, arg: str) -> int:
    pay = _experience_price(ch)
    if _short_of(g, ch, pay):
        return 0
    if ch.total_level() >= 100:
        ch.send("You can not buy experience anymore at your level. I think you know why.\r\n")
        return 0
    if level_exp(ch, ch.total_level() + 1) - ch.exp < 0:
        ch.send("You can not buy experience anymore UNTIL you level.\r\n")
        return 0
    ch.exp = int(ch.exp + (level_exp(ch, ch.total_level() + 1) * 0.52))
    ch.send("You gained 50{} of the entire experience needed for your next level.\r\n", "%")
    return pay


# An aura's number is its place here.
_AURAS = ("white", "blue", "red", "green", "pink", "purple", "yellow", "black", "orange")


def _aura(g: GameWorld, ch: Character, arg: str) -> int:
    if _short_of(g, ch, 2):
        return 0
    if not arg:
        ch.send("Change your aura to what? (white, blue, red, green, pink, purple, yellow, black, orange)")
        return 0
    it = next((i for i, name in enumerate(_AURAS) if str_eq_nocase(arg, name)), None)
    if it is None:
        ch.send("{}", _NOT_ACCEPTABLE)
        return 0
    ch.aura = it
    ch.send("You change your aura to {}.\r\n", _AURAS[it])
    return 2


def _softcap(g: GameWorld, ch: Character, arg: str) -> int:
    if _short_of(g, ch, 5):
        return 0
    if ch.total_level() >= 100:
        ch.send("You can't use this at level 100.\r\n")
        return 0
    if ch.race is Race.ARLIAN:
        ch.send("This is not available to bugs.\r\n")
        return 0
    if ch.at_soft_cap(0, 1.0) and ch.at_soft_cap(1, 1.0) and ch.at_soft_cap(2, 1.0):
        ch.send("You are already above your softcap for this level.\r\n")
        return 0
    bring_to_cap(ch)
    return 5


def _store(g: GameWorld, ch: Character, arg: str) -> int:
    if not arg:
        disp_rpp_store(g, ch)
        return 0
    choice = parse_int(arg)
    if choice <= 0:
        ch.send("That is not a choice in the RPP store!\r\n")
        return 0
    handle_rpp_store(g, ch, choice)
    return 0


def _feature(g: GameWorld, ch: Character, arg: str) -> int:
    rpp_feature(g, ch, arg)
    return 0


def _restring(g: GameWorld, ch: Character, arg: str) -> int:
    if _short_of(g, ch, 1, "You need at least 1 RPP to initiate an equipment restring.\r\n"):
        return 0
    obj = get_obj_in_list_vis(g, ch, search_target(arg), ch.carrying)
    if obj is None:
        ch.send("You don't have a that equipment to restring in your inventory.\r\n")
        ch.send("Syntax: rpp 14 (obj name)\r\n")
        return 0
    if has_flag(obj, ExtraFlag.CUSTOM):
        ch.send("You can not restring a custom piece. Why? Cause I say so. :P\r\n")
        return 0
    start_restring(g, nn(ch.desc), obj)
    return 0


def _skillslot(g: GameWorld, ch: Character, arg: str) -> int:
    if _short_of(g, ch, 3, "You do not have enough RPP in your bank for that selection.\r\n"):
        return 0
    if ch.skill_slots >= (65 if ch.bonuses[BONUS_GMEMORY] else 60):
        ch.send("You are already at your skillslot cap.\r\n")
        return 0
    ch.skill_slots = ch.skill_slots + 1
    return 3


# By menu number, from 1.
_REWARDS: tuple[_reward, ...] = (
    _house_capsule,
    _disabled,  # custom skills
    _custom_equipment,
    _alignment,
    _zenni,
    _raise_stat,
    _practice,
    _disabled,  # revival
    _experience,
    _aura,
    _softcap,
    _store,
    _feature,
    _restring,
    _skillslot,
)


class CmdRpp(Command):
    """Let's Reward Those Roleplayers! - Iovan"""

    names = ("rpp",)
    min_position = Position.SLEEPING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, rest = take_word(argument)
        arg2 = skip_spaces(rest)

        if ch.is_npc():
            return

        if not arg:
            _show_rewards(g, ch)
            return

        selection = parse_int(arg)
        if selection <= 0 or selection > len(_REWARDS):
            ch.send(
                "You must choose a number from the menu. Enter the command again with no arguments for the menu.\r\n"
            )
            return
        pay = _REWARDS[selection - 1](g, ch, arg2)
        if pay > 0:
            _pay_rpp(g, ch, pay)


class CmdCommune(Command):
    names = (Name("commune", "comm"),)

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if ch.is_npc() or not ch.knows_skill(Skill.COMMUNE):
            return
        if ch.current_stamina() >= ch.maximum_stamina():
            ch.send("Your stamina is already at full.\r\n")
            return
        prob, perc = ch.skill(Skill.COMMUNE), axion_dice(g, 0)
        cost = int(ch.maximum_stamina() * 0.05)
        if ch.current_ki() < cost:
            ch.send("You do not have enough ki to commune with the Eldritch Star.\r\n")
            return
        ch.lose_ki(cost, 0)
        if prob < perc:
            ch.reveal_hiding(0)
            act(
                g,
                "@cYou close your eyes and try to commune with the Eldritch Star. You are unable to concentrate though.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@W$n closes $s eyes for a moment. Then $e reopens them and frowns.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
        else:
            ch.lose_stamina(cost, 0)  # quirk: it takes stamina, while saying it replenishes it
            ch.reveal_hiding(0)
            act(
                g,
                "@cYou close your eyes and commune with the Eldritch Star spiritually. You feel your stamina replenish some.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@W$n closes $s eyes for a moment. Then $e reopens them and smiles.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
        ch.wait = PULSE_2SEC


# The poses struck, as the user and the room see them
_POSES = (
    (
        "@WYou turn around with your back to everyone. You bend forward dramatically and put your head between your legs!@n",
        "@C$n@W turns around with $s back to you. $e bends forward dramatically and puts $s head between $s legs. Strange...@n",
    ),
    (
        "@WYou turn to the side while flexing your muscles and extend your arms up at an angle dramatically!@n",
        "@C$n@W turns to the side while flexing $s muscles and extending $s arms up at an angle dramatically!@n",
    ),
    (
        "@WYou extend one leg outward while you bend forward, balancing on a single leg!@n",
        "@C$n@W extends one leg outward while $e bends forward, balancing on a single leg!@n",
    ),
    (
        "@WYou drop down to one knee while angling your arms up to either side and slanting your hands down like wings!@n",
        "@C$n@W drops down to one knee while angling $s arms up to either side and slanting $s hands down like wings!@n",
    ),
)


class CmdPose(Command):
    names = (Name("pose", "pos"),)
    priority = 10
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if not ch.knows_skill(Skill.SPECIAL_POSE):
            return
        refusal = ""
        if ch.current_stamina() < ch.maximum_stamina() // 40:
            refusal = "You do not have enough stamina to pull off such an exciting pose!\r\n"
        elif ch.has_affect_setting(AffFlag.SPECIAL_POSE):
            refusal = "You are already feeling good and confident from a previous pose.\r\n"
        elif ch.fighting:
            refusal = "You are too busy to pose right now!\r\n"
        if refusal:
            ch.send(refusal)
            return
        prob, perc = ch.skill(Skill.SPECIAL_POSE), rand_number(g, 1, 70)
        if ch.real_abils.str + 8 > 70 and ch.bonuses[BONUS_WIMP] > 0:
            refusal = "You can't handle having your strength increased beyond 70.\r\n"
        elif ch.real_abils.dex + 8 > 70 and ch.bonuses[BONUS_CLUMSY] > 0:
            refusal = "You can't handle having your agility increased beyond 70.\r\n"
        if refusal:
            ch.send(refusal)
            return

        ch.reveal_hiding(0)
        if prob < perc:
            act(
                g,
                "@WYou attempt to strike an awe inspiring pose, but end up falling on your face!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n@W attempts to strike an awe inspiring pose, but ends up falling on $s face!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
        else:
            to_char, to_room = _POSES[rand_number(g, 1, 4) - 1]
            act(g, to_char, True, ch, None, None, act_target(act_to.actor))
            act(g, to_room, True, ch, None, None, act_target(act_to.room))
            ch.send("@WYou feel your confidence increase! @G+8 Str @Wand@G +8 Agl!@n\r\n")
            ch.assign_affect(AffFlag.SPECIAL_POSE, Skill.SPECIAL_POSE, -1, 8, 0, 0, 8, 0, 0)
            save_char(g, ch)
            before = ch.maximum_life_force()
            ch.gain_life_force(
                ch.maximum_life_force() - before, True
            )  # quirk: always nothing, measured after as well as before
        ch.lose_stamina(ch.maximum_stamina() // 40, 0)
        ch.improve_skill(Skill.SPECIAL_POSE, 0)


_HINTS = (
    "Remember to save often.",
    "Remember to eat or drink if you want to stay alive.",
    "It is a good idea to save up PS for learning skills instead of just practicing them.",
    "A good way to save up money is with the bank.",
    "If you want to stay alive in this rough world you will need to be mindful of your surroundings.",
    "Knowing when to rest and recover can be the difference between life and death.",
    "Not every battle can be won. Great warriors know how to pick their fights.",
    "It is a good idea to experiment with skills fully before deciding their worth.",
    "Having a well balanced repertoire of skills can help you out of any situation.",
    "You can become hidden from your enemies on who and ooc with the whohide command.",
    "You can value an item at a shopkeeper with the value command.",
    "There are ways to earn money through jobs, try looking for a job. Bum.",
    "You never know what may be hidden nearby. You should always check out anything you can.",
    "You should check for a help file on any subject you can, you never know how the info may 'help' you.",
    "Until you are capable of taking care of yourself for long periods of time you should stick near your sensei.",
    "You shouldn't travel to other planets until you have a stable supply of money.",
    "There is a vast galaxy out there that you may not be able to reach by public ship.",
    "Score is used to view the various statistics about your character.",
    "Status is used to view what is influencing your character and its characteristics.",
    "You will need a scouter in order to use the Scouter Network (SNET).",
    "The DBAT forum is a great resource for finding out information and for conversing\r\nwith fellow players. http://advent-truth.com/forum",
    "Found a bug or have a suggestion? Log into our forums and post in the relevant section.",
)


def hint_system(g: GameWorld, ch: Character, num: int) -> None:
    """Hint num, or (for 0) one at random"""
    if num == 0:
        num = rand_number(g, 0, 21)
    if num == 1 and (ch.race is Race.ANDROID or ch.race is Race.NAMEK):  # who never eat or drink
        num = 0
    ch.send("@D[@GHint@D] @G{}@n\r\n", _HINTS[num])
    ch.send("@D(@gYou can turn off hints with the command 'hints'@D)@n\r\n")


class CmdThink(Command):
    names = (Name("think", "thin"),)

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        argument = skip_spaces(argument)

        if ch.is_npc():
            return
        refusal = ""
        if ch.in_arena():
            refusal = "Lol, no.\r\n"
        elif ch.skill(Skill.TELEPATHY):
            refusal = "You can just use telepathy.\r\n"
        elif ch.mindlink is None:
            refusal = "No one has linked with your mind.\r\n"
        elif not argument:
            refusal = "Syntax: think (message)\r\n"
        if refusal:
            ch.send(refusal)
            return
        tch = ch.mindlink
        assert tch is not None
        ch.send("@c{}@w reads your thoughts, '@C{}@w'@n\r\n", tch.display_name(), argument)
        tch.send("@c{}@w thinks, '@C{}@w'@n\r\n", ch.display_name(), argument)
        send_to_imm(
            g,
            str_format(
                "@GTELEPATHY: @C{}@G telepaths @c{}, @W'@w{}@W'@n",
                ch.display_name() if ch.admlevel >= AdminLevel.IMMORTAL else ch.account_name(),
                tch.display_name() if tch.admlevel >= AdminLevel.IMMORTAL else tch.account_name(),
                argument,
            ),
        )

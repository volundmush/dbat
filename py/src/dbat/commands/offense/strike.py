"""Strikes (punch, kick, uppercut and the rest) as data, as libs/dbat/src/commands/offense/strike.cpp: what every one of
them does is perform_strike(), and what each does differently is its strike_attack. They cost stamina rather than
charged ki, a parry of one is a counterblow, and a hit can be burned by a fire shield and lead to a multihit."""

# ruff: noqa: SIM102 - made from the C++ one for one

from __future__ import annotations

import enum
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import ClassVar

from dbat.commands.base import Command
from dbat.consts import (
    BonusTrait,
    Limb,
    MobFlag,
    PlayerFlag,
    WearSlot,
    act_to,
)
from dbat.entities import Character, Object
from dbat.entities.character_utils import (
    handle_speed,
)
from dbat.entities.flags import has_flag
from dbat.net.messages import act, act_msgs, act_target, act_triple
from dbat.senseis import Sensei
from dbat.skills import Skill
from dbat.structs import GameWorld
from dbat.systems.combat import (
    calc_critical,
    check_def,
    dam_eq_loc,
    damtype,
    handle_cooldown,
    handle_defender,
    handle_defense,
    handle_multihit,
    hurt,
    roll_accuracy,
    roll_hitloc,
)
from dbat.systems.techniques import (
    tech_handle_fireshield,
    tech_handle_posmodifier,
    tech_handle_targeting,
    tech_handle_zanzoken,
)
from dbat.util.args import take_arg
from dbat.util.asserts import nn
from dbat.util.rng import axion_dice, rand_number

__all__ = [
    "LEG_THEN_ARM",
    "Strike",
    "perform_strike",
    "strike_attack",
    "strike_needs",
    "strike_shot",
    "strike_spot",
]


class strike_spot(enum.Enum):
    """Where a hit landed, which decides how hard it hurts and what equipment it damages"""

    body = 0
    head = 1
    arm = 2
    leg = 3


class strike_needs(enum.Enum):
    """What of the user's a strike needs whole"""

    hands = 0  # arms (limb_ok()), and a hand free of weapons
    legs = 1  # legs, a broken one being hurt further
    tail = 2
    nothing = 3


# Where an elbow, a kick, a knee, a headbutt or a bash lands: its fourth place is a leg and its fifth an arm
LEG_THEN_ARM = (strike_spot.body, strike_spot.head, strike_spot.body, strike_spot.leg, strike_spot.arm)
_STANDARD = (strike_spot.body, strike_spot.head, strike_spot.body, strike_spot.arm, strike_spot.leg)

_NO_MSGS = act_msgs("", "", "", False)


@dataclass(slots=True, eq=False)
class strike_shot:
    """A strike being made, as the hooks see it."""

    g: GameWorld
    ch: Character
    attack: strike_attack
    vict: Character | None = None
    obj: Object | None = None
    skill: int = 0  # init_skill()'s roll
    dmg: int = 0
    stcost: int = 0  # physical_cost()'s, which a hit or a strike at an object costs; anything else, half


@dataclass(slots=True, frozen=True, eq=False)
class strike_attack:
    skill: Skill
    name: str = ""  # as the zanzoken messages name it
    damtype: int = 0  # damtype()'s number for it
    cooldown: int = 0  # handle_cooldown()
    stamina_share: int = 0  # the user needs a 1/this share of their max power level in stamina
    improve_mode: int = 0  # improve_skill()'s last argument for the user
    needs: strike_needs = strike_needs.hands  # what of the user it needs whole
    not_while_singing: bool = False  # refused while playing a song
    skill_before_grav: bool = False  # quirk: the skill is checked before gravity, rather than after
    keeps_combo: bool = False  # quirk: a zanzoken doesn't end the user's combo
    parry_crit: int = 1  # calc_critical()'s argument for a counterblow
    block_damtype: int | None = None  # damtype()'s number for it when blocked, if not damtype
    avoid_die: int = 0  # blocking and dodging it are rolled against rand_number(1, this), if not axion_dice(10)
    limb_hurt: int = 0  # hurt()'s limb argument for a hit on an arm or a leg
    leg_flag: int = 0  # hurt()'s first argument for a hit on a leg
    fireshield: str = ""  # what of the user a fire shield burns when it hits
    spent_hurts_first: bool = False  # quirk: a miss of someone with no stamina left hurts them before the user pays
    spent_free: bool = False  # quirk: and the user then pays nothing

    parry: act_msgs = _NO_MSGS  # a counterblow
    block: act_msgs = _NO_MSGS
    dodge: act_msgs = _NO_MSGS
    miss: act_msgs = _NO_MSGS  # when the victim could have avoided it
    miss_spent: act_msgs = _NO_MSGS  # when the victim had no stamina left to avoid it
    hits: tuple[act_msgs, ...] = field(default=())  # by where roll_hitloc() says it landed (5)
    spots: tuple[strike_spot, ...] = ()  # what each of those is; none for body, head, body, arm, leg
    obj_to_char: str = ""
    obj_to_room: str = ""
    obj_hide: bool = False  # act()'s hide_invisible for those two

    # each may be None
    cooldown_for: Callable[[strike_shot], int] | None = None  # handle_cooldown()'s argument, if not cooldown
    defend: Callable[[strike_shot], tuple[int, int, int]] | None = (
        None  # the victim's (pry, blk, dge), if not handle_defense()'s
    )
    bonus_damage: Callable[[strike_shot], None] | None = (
        None  # after a hit's damage is rolled, before where it lands is
    )
    on_spot: Callable[[strike_shot, int], None] | None = None  # after a hit's messages, before its damage is rolled
    head_crit: Callable[[strike_shot], float] | None = (
        None  # what a hit on the head multiplies its damage by, if not calc_critical()'s
    )
    before_damage: Callable[[strike_shot, int], None] | None = (
        None  # after a hit's damage is rolled, before it is dealt
    )
    after_hit: Callable[[strike_shot], None] | None = None  # after a hit and the fire shield, before the user pays


def _legs_ok(g: GameWorld, ch: Character) -> bool:
    """A kicker's legs: false, saying so, if they can't kick; a broken leg, if the other is gone, is hurt further"""
    if not ch.limbs_usable(1):
        return False
    legs = (
        (
            Limb.RIGHT_LEG,
            Limb.LEFT_LEG,
            "Using your broken right leg has damaged it more!@n\r\n",
            "@RYour right leg has fallen apart!@n",
            "@r$n@R's right leg has fallen apart!@n",
        ),
        (
            Limb.LEFT_LEG,
            Limb.RIGHT_LEG,
            "Using your broken left leg has damaged it more!@n\r\n",
            "@RYour left leg has fallen apart!@n",
            "@r$n@R's left leg has fallen apart!@n",
        ),
    )
    for limb, other, worse, gone_char, gone_room in legs:
        if 0 < ch.limb(limb) < 50 and ch.limb(other) < 0:
            ch.send(worse)
            ch.set_limb(limb, ch.limb(limb) - rand_number(g, 3, 5))
            if ch.limb(limb) < 0:
                act(g, gone_char, True, ch, None, None, act_target(act_to.actor))
                act(g, gone_room, True, ch, None, None, act_target(act_to.room))
            break
    return True


def _pay(s: strike_shot, stamina: int) -> None:
    s.ch.pay_points(0, stamina)


def _land(s: strike_shot) -> None:
    """The victim couldn't avoid it: where it hit, and what that did."""
    g = s.g
    atk = s.attack
    vict = nn(s.vict)

    s.dmg = damtype(g, s.ch, atk.damtype, s.skill, 0)
    if atk.bonus_damage is not None:
        atk.bonus_damage(s)
    where = roll_hitloc(g, s.ch, vict, s.skill)
    if where < 1 or where > 5:
        return
    act_triple(g, atk.hits[where - 1], s.ch, None, vict)
    if atk.on_spot is not None:
        atk.on_spot(s, where)
    leg = limb = eq = 0  # hurt()'s first two arguments; dam_eq_loc(): 1 arms, 2 legs, 3 head, 4 body
    spot = (atk.spots or _STANDARD)[where - 1]
    if spot == strike_spot.body:
        if s.ch.has_bonus(BonusTrait.SOFT):
            s.dmg = int(s.dmg * calc_critical(g, s.ch, 2))
        eq = 4
    elif spot == strike_spot.head:
        s.dmg = int(s.dmg * (atk.head_crit(s) if atk.head_crit is not None else calc_critical(g, s.ch, 0)))
        eq = 3
    elif spot == strike_spot.arm:
        s.dmg = int(s.dmg * calc_critical(g, s.ch, 1))
        limb = atk.limb_hurt
        eq = 1
    else:
        s.dmg = int(s.dmg * calc_critical(g, s.ch, 1))
        leg = atk.leg_flag
        limb = atk.limb_hurt
        eq = 2
    if atk.before_damage is not None:
        atk.before_damage(s, where)
    hurt(g, leg, limb, s.ch, s.vict, None, s.dmg, 0)
    dam_eq_loc(g, s.vict, eq)


def _at_victim(s: strike_shot) -> None:
    g = s.g
    atk = s.attack

    def avoids(chance: int) -> bool:  # the victim blocks or dodges it
        return chance > (rand_number(g, 1, atk.avoid_die) if atk.avoid_die else axion_dice(g, 10))

    if not s.ch.can_kill(s.vict, None, 0):
        return
    vict = nn(s.vict)
    if handle_defender(g, vict, s.ch):
        s.vict = vict = nn(vict.defender)
    s.ch.improve_skill(atk.skill, atk.improve_mode)
    index = check_def(g, vict)  # the victim's parry, block and dodge
    prob = roll_accuracy(g, s.ch, s.skill, False)
    perc = s.ch.chance_to_hit()
    if s.ch.sensei is Sensei.KABITO and not s.ch.is_npc() and s.ch.skill_base(Skill.FIGHTING_ARTS) >= 75:
        perc = int(perc - perc * 0.2)
    index -= handle_speed(g, s.ch, vict)
    avo = index // 4
    pry, blk, dge = atk.defend(s) if atk.defend is not None else handle_defense(g, vict)
    prob -= avo
    pry, blk, dge, prob = tech_handle_posmodifier(vict, pry, blk, dge, prob)

    if not tech_handle_zanzoken(g, s.ch, vict, atk.name):
        if not atk.keeps_combo:
            s.ch.combo = -1
            s.ch.combhits = 0
        _pay(s, s.stcost // 2)
        vict.pay_points(0, vict.effective_maximum_power_level() // 200)
        return

    if prob < perc - 20:
        if vict.current_stamina() <= 0:
            act_triple(g, atk.miss_spent, s.ch, None, vict)
            if atk.spent_hurts_first:
                hurt(g, 0, 0, s.ch, vict, None, 0, 0)
                _pay(s, 0 if atk.spent_free else s.stcost // 2)
            else:
                _pay(s, s.stcost // 2)
                hurt(g, 0, 0, s.ch, vict, None, 0, 0)
            return
        if pry > rand_number(g, 1, 140) and (not vict.is_npc() or not has_flag(vict, MobFlag.DUMMY)):
            act_triple(g, atk.parry, s.ch, None, vict)
            vict.improve_skill(Skill.PARRY, 0)
            _pay(s, s.stcost // 2)
            vict.pay_points(0, vict.effective_maximum_power_level() // 500)
            s.dmg = damtype(g, vict, -2, s.skill, 0)
            s.dmg = int(s.dmg * calc_critical(g, s.ch, atk.parry_crit))
            hurt(g, 0, 0, vict, s.ch, None, s.dmg, -1)  # the counterblow
            return
        if avoids(blk):
            act_triple(g, atk.block, s.ch, None, vict)
            vict.improve_skill(Skill.BLOCK, 0)
            _pay(s, s.stcost // 2)
            vict.pay_points(0, vict.effective_maximum_power_level() // 500)
            s.dmg = (
                damtype(g, s.ch, atk.block_damtype if atk.block_damtype is not None else atk.damtype, s.skill, 0) // 4
            )
            hurt(g, 0, 0, s.ch, vict, None, s.dmg, 0)
            return
        if avoids(dge):
            act_triple(g, atk.dodge, s.ch, None, vict)
            vict.improve_skill(Skill.DODGE, 0)
            _pay(s, s.stcost // 2)
            hurt(g, 0, 0, s.ch, vict, None, 0, 0)
            return
        act_triple(g, atk.miss, s.ch, None, vict)
        _pay(s, s.stcost // 2)
        hurt(g, 0, 0, s.ch, vict, None, 0, 0)
        return

    _land(s)
    tech_handle_fireshield(g, s.ch, vict, atk.fireshield)
    if atk.after_hit is not None:
        atk.after_hit(s)
    _pay(s, s.stcost)
    handle_multihit(g, s.ch, vict)


def _at_object(s: strike_shot) -> None:
    g = s.g

    # can_kill() refuses a broken object, so it is never broken here
    if not s.ch.can_kill(None, s.obj, 0):
        return
    s.dmg = s.ch.current_power_level() // 10000 + s.ch.aff_abils.str
    act(g, s.attack.obj_to_char, s.attack.obj_hide, s.ch, s.obj, None, act_target(act_to.actor))
    act(g, s.attack.obj_to_room, s.attack.obj_hide, s.ch, s.obj, None, act_target(act_to.room))
    hurt(g, 0, 0, s.ch, None, s.obj, s.dmg, 0)
    _pay(s, s.stcost)


def perform_strike(g: GameWorld, ch: Character, argument: str, attack: strike_attack) -> None:
    s = strike_shot(g, ch, attack, stcost=ch.physical_cost(attack.skill))
    arg, _ = take_arg(argument)

    if attack.not_while_singing and ch.is_playing_song():
        return
    if attack.skill_before_grav:
        if not ch.check_skill(attack.skill) or not ch.can_bear_gravity():
            return
    elif not ch.can_bear_gravity() or not ch.check_skill(attack.skill):
        return
    if attack.needs == strike_needs.hands:
        if not ch.limbs_usable(0):
            return
        if ch.equipment[WearSlot.WIELD] is not None and ch.equipment[WearSlot.OFFHAND] is not None:
            ch.send("Your hands are full!\r\n")
            return
    elif attack.needs == strike_needs.legs:
        if not _legs_ok(g, ch):
            return
    elif attack.needs == strike_needs.tail:
        if not has_flag(ch, PlayerFlag.TAIL) and not ch.is_npc():
            ch.send("You have no tail!\r\n")
            return
    if not arg and ch.fighting is None:
        ch.send("Direct it at who?\r\n")
        return
    if not ch.has_points_for(0, ch.effective_maximum_power_level() // attack.stamina_share):
        return
    s.skill = ch.skill_for_attempt(attack.skill)
    found, s.vict, s.obj = tech_handle_targeting(g, ch, arg)
    if not found:
        return
    handle_cooldown(g, ch, attack.cooldown_for(s) if attack.cooldown_for is not None else attack.cooldown)
    if s.vict is not None:
        _at_victim(s)
    elif s.obj is not None:
        _at_object(s)


class Strike(Command):
    """A punch, kick or other blow: what it does is perform_strike() with its attack."""

    attack: ClassVar[strike_attack]

    def execute(self) -> None:
        perform_strike(self.g, self.ch, self.args, self.attack)

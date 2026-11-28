"""Strikes (punch, kick, uppercut and the rest) as data, as libs/dbat/src/commands/offense/strike.cpp: what every one of
them does is perform_strike(), and what each does differently is its strike_attack. They cost stamina rather than
charged ki, a parry of one is a counterblow, and a hit can be burned by a fire shield and lead to a multihit."""

# ruff: noqa: SIM102 - made from the C++ one for one


from __future__ import annotations

import enum
from collections.abc import Callable
from dataclasses import dataclass, field

from dbat.consts import (
    BONUS_SOFT,
    SKILL_BLOCK,
    SKILL_DODGE,
    SKILL_PARRY,
    SKILL_STYLE,
    WEAR_WIELD1,
    WEAR_WIELD2,
    act_to,
    mob_flag,
    player_flag,
)
from dbat.entities.accessors import (
    char_get_aff_abils_str,
    char_get_bonuses,
    char_get_defender,
    char_get_equipment,
    char_get_fighting,
    char_get_limb_condition,
    char_set_limb_condition,
)
from dbat.entities.character_utils import (
    can_grav,
    can_kill,
    chance_to_hit,
    char_get_skills_base,
    char_is_kabito,
    char_is_npc,
    char_mob_flagged,
    char_plr_flagged,
    check_points,
    check_skill,
    getCurPL,
    getCurST,
    getEffMaxPL,
    handle_speed,
    improve_skill,
    init_skill,
    limb_ok,
    pcost,
    physical_cost,
    playing_song,
    send_to_char,
)
from dbat.net.messages import act, act_msgs, act_target, act_triple
from dbat.structs import GameWorld, char_data, obj_data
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
from dbat.util.cfloat import long_double_times
from dbat.util.cint import cdiv, nn
from dbat.util.rng import axion_dice, rand_number

__all__ = ["LEG_THEN_ARM", "perform_strike", "strike_attack", "strike_needs", "strike_shot", "strike_spot"]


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
    ch: char_data
    attack: strike_attack
    vict: char_data | None = None
    obj: obj_data | None = None
    skill: int = 0  # init_skill()'s roll
    dmg: int = 0
    stcost: int = 0  # physical_cost()'s, which a hit or a strike at an object costs; anything else, half


@dataclass(slots=True, frozen=True, eq=False)
class strike_attack:
    skill: int = 0  # SKILL_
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


def _legs_ok(g: GameWorld, ch: char_data) -> bool:
    """A kicker's legs: false, saying so, if they can't kick; a broken leg, if the other is gone, is hurt further"""
    if not limb_ok(g, ch, 1):
        return False
    legs = (
        (
            2,
            3,
            "Using your broken right leg has damaged it more!@n\r\n",
            "@RYour right leg has fallen apart!@n",
            "@r$n@R's right leg has fallen apart!@n",
        ),
        (
            3,
            2,
            "Using your broken left leg has damaged it more!@n\r\n",
            "@RYour left leg has fallen apart!@n",
            "@r$n@R's left leg has fallen apart!@n",
        ),
    )
    for limb, other, worse, gone_char, gone_room in legs:
        if 0 < char_get_limb_condition(ch, limb) < 50 and char_get_limb_condition(ch, other) < 0:
            send_to_char(g, ch, worse)
            char_set_limb_condition(ch, limb, char_get_limb_condition(ch, limb) - rand_number(g, 3, 5))
            if char_get_limb_condition(ch, limb) < 0:
                act(g, gone_char, True, ch, None, None, act_target(act_to.actor))
                act(g, gone_room, True, ch, None, None, act_target(act_to.room))
            break
    return True


def _pay(s: strike_shot, stamina: int) -> None:
    pcost(s.g, s.ch, 0, stamina)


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
        if char_get_bonuses(s.ch, BONUS_SOFT):
            s.dmg = int(long_double_times(s.dmg, calc_critical(g, s.ch, 2)))
        eq = 4
    elif spot == strike_spot.head:
        s.dmg = int(
            long_double_times(s.dmg, atk.head_crit(s) if atk.head_crit is not None else calc_critical(g, s.ch, 0))
        )
        eq = 3
    elif spot == strike_spot.arm:
        s.dmg = int(long_double_times(s.dmg, calc_critical(g, s.ch, 1)))
        limb = atk.limb_hurt
        eq = 1
    else:
        s.dmg = int(long_double_times(s.dmg, calc_critical(g, s.ch, 1)))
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

    if not can_kill(g, s.ch, s.vict, None, 0):
        return
    vict = nn(s.vict)
    if handle_defender(g, vict, s.ch):
        s.vict = vict = nn(char_get_defender(g, vict))
    improve_skill(g, s.ch, atk.skill, atk.improve_mode)
    index = check_def(g, vict)  # the victim's parry, block and dodge
    prob = roll_accuracy(g, s.ch, s.skill, False)
    perc = chance_to_hit(g, s.ch)
    if char_is_kabito(s.ch) and not char_is_npc(s.ch) and char_get_skills_base(s.ch, SKILL_STYLE) >= 75:
        perc = int(perc - perc * 0.2)
    index -= handle_speed(g, s.ch, vict)
    avo = cdiv(index, 4)
    pry, blk, dge = atk.defend(s) if atk.defend is not None else handle_defense(g, vict)
    prob -= avo
    pry, blk, dge, prob = tech_handle_posmodifier(vict, pry, blk, dge, prob)

    if not tech_handle_zanzoken(g, s.ch, vict, atk.name):
        if not atk.keeps_combo:
            s.ch.combo = -1
            s.ch.combhits = 0
        _pay(s, cdiv(s.stcost, 2))
        pcost(g, vict, 0, cdiv(getEffMaxPL(g, vict), 200))
        return

    if prob < perc - 20:
        if getCurST(g, vict) <= 0:
            act_triple(g, atk.miss_spent, s.ch, None, vict)
            if atk.spent_hurts_first:
                hurt(g, 0, 0, s.ch, vict, None, 0, 0)
                _pay(s, 0 if atk.spent_free else cdiv(s.stcost, 2))
            else:
                _pay(s, cdiv(s.stcost, 2))
                hurt(g, 0, 0, s.ch, vict, None, 0, 0)
            return
        if pry > rand_number(g, 1, 140) and (not char_is_npc(vict) or not char_mob_flagged(vict, mob_flag.dummy)):
            act_triple(g, atk.parry, s.ch, None, vict)
            improve_skill(g, vict, SKILL_PARRY, 0)
            _pay(s, cdiv(s.stcost, 2))
            pcost(g, vict, 0, cdiv(getEffMaxPL(g, vict), 500))
            s.dmg = damtype(g, vict, -2, s.skill, 0)
            s.dmg = int(long_double_times(s.dmg, calc_critical(g, s.ch, atk.parry_crit)))
            hurt(g, 0, 0, vict, s.ch, None, s.dmg, -1)  # the counterblow
            return
        if avoids(blk):
            act_triple(g, atk.block, s.ch, None, vict)
            improve_skill(g, vict, SKILL_BLOCK, 0)
            _pay(s, cdiv(s.stcost, 2))
            pcost(g, vict, 0, cdiv(getEffMaxPL(g, vict), 500))
            s.dmg = cdiv(
                damtype(g, s.ch, atk.block_damtype if atk.block_damtype is not None else atk.damtype, s.skill, 0), 4
            )
            hurt(g, 0, 0, s.ch, vict, None, s.dmg, 0)
            return
        if avoids(dge):
            act_triple(g, atk.dodge, s.ch, None, vict)
            improve_skill(g, vict, SKILL_DODGE, 0)
            _pay(s, cdiv(s.stcost, 2))
            hurt(g, 0, 0, s.ch, vict, None, 0, 0)
            return
        act_triple(g, atk.miss, s.ch, None, vict)
        _pay(s, cdiv(s.stcost, 2))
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
    if not can_kill(g, s.ch, None, s.obj, 0):
        return
    s.dmg = cdiv(getCurPL(g, s.ch), 10000) + char_get_aff_abils_str(s.ch)
    act(g, s.attack.obj_to_char, s.attack.obj_hide, s.ch, s.obj, None, act_target(act_to.actor))
    act(g, s.attack.obj_to_room, s.attack.obj_hide, s.ch, s.obj, None, act_target(act_to.room))
    hurt(g, 0, 0, s.ch, None, s.obj, s.dmg, 0)
    _pay(s, s.stcost)


def perform_strike(g: GameWorld, ch: char_data, argument: str, attack: strike_attack) -> None:
    s = strike_shot(g, ch, attack, stcost=physical_cost(g, ch, attack.skill))
    arg, _ = take_arg(argument)

    if attack.not_while_singing and playing_song(g, ch):
        return
    if attack.skill_before_grav:
        if not check_skill(g, ch, attack.skill) or not can_grav(g, ch):
            return
    elif not can_grav(g, ch) or not check_skill(g, ch, attack.skill):
        return
    if attack.needs == strike_needs.hands:
        if not limb_ok(g, ch, 0):
            return
        if char_get_equipment(ch, WEAR_WIELD1) is not None and char_get_equipment(ch, WEAR_WIELD2) is not None:
            send_to_char(g, ch, "Your hands are full!\r\n")
            return
    elif attack.needs == strike_needs.legs:
        if not _legs_ok(g, ch):
            return
    elif attack.needs == strike_needs.tail:
        if not char_plr_flagged(ch, player_flag.tail) and not char_is_npc(ch):
            send_to_char(g, ch, "You have no tail!\r\n")
            return
    if not arg and char_get_fighting(g, ch) is None:
        send_to_char(g, ch, "Direct it at who?\r\n")
        return
    if not check_points(g, ch, 0, cdiv(getEffMaxPL(g, ch), attack.stamina_share)):
        return
    s.skill = init_skill(g, ch, attack.skill)
    found, s.vict, s.obj = tech_handle_targeting(g, ch, arg)
    if not found:
        return
    handle_cooldown(g, ch, attack.cooldown_for(s) if attack.cooldown_for is not None else attack.cooldown)
    if s.vict is not None:
        _at_victim(s)
    elif s.obj is not None:
        _at_object(s)

"""Ki attacks (galik gun, kamehameha and the rest) as data, as libs/dbat/src/commands/offense/ki_attack.cpp: what every
one of them does is perform_ki_attack(), and what each does differently is its ki_attack. A hook covers what only a
few do. Hooks the C++ hands an int to change give the new value back."""

# ruff: noqa: E501 - made from the C++ one for one


from __future__ import annotations

import enum
from collections.abc import Callable
from dataclasses import dataclass

from dbat.consts import (
    BONUS_POWERHIT,
    BONUS_SOFT,
    SKILL_BLOCK,
    SKILL_DODGE,
    TYPE_HIT,
    TYPE_SLASH,
    VAL_WEAPON_DAMTYPE,
    WEAR_WIELD1,
    WEAR_WIELD2,
    act_to,
    aff_flag,
    mob_flag,
)
from dbat.entities.accessors import (
    char_get_bonuses,
    char_get_defender,
    char_get_equipment,
    char_get_fighting,
    obj_get_value,
)
from dbat.entities.character_utils import (
    can_grav,
    can_kill,
    chance_to_hit,
    char_aff_flagged,
    char_get_skill,
    char_get_skills_perf,
    char_is_npc,
    char_mob_flagged,
    check_points,
    check_skill,
    getCurPL,
    getCurST,
    getEffMaxPL,
    getMaxKI,
    handle_speed,
    improve_skill,
    incCurKI,
    init_skill,
    limb_ok,
    pcost,
    playing_song,
    send_to_char,
)
from dbat.entities.room_utils import room_get_dmg, room_set_dmg
from dbat.net.messages import act, act_msgs, act_target, act_triple, send_to_room
from dbat.structs import GameWorld, char_data, obj_data
from dbat.systems.combat import (
    calc_critical,
    check_def,
    dam_eq_loc,
    damtype,
    dodge_ki,
    handle_cooldown,
    handle_defender,
    handle_defense,
    handle_multihit,
    hurt,
    parry_ki,
    roll_accuracy,
    roll_hitloc,
)
from dbat.systems.techniques import (
    tech_handle_android_absorb,
    tech_handle_arms,
    tech_handle_charge,
    tech_handle_posmodifier,
    tech_handle_targeting,
    tech_handle_zanzoken,
)
from dbat.util.args import take_arg
from dbat.util.cfloat import long_double_div, long_double_times
from dbat.util.cint import cdiv, nn
from dbat.util.rng import axion_dice, rand_number

__all__ = ["ki_absorb", "ki_act", "ki_attack", "ki_outcome", "ki_refund", "ki_shot", "ki_spot", "perform_ki_attack"]


class ki_outcome(enum.Enum):
    """How an attack ended, for the hooks that do something after one ends a certain way."""

    zanzoken = 0
    absorbed = 1
    blocked = 2
    dodged = 3
    missed = 4
    spent = 5  # missed someone with no stamina left
    hit = 6
    object = 7


class ki_spot(enum.Enum):
    """Where a hit landed, which decides how hard it hurts and what equipment it damages"""

    body = 0
    head = 1
    arm = 2
    leg = 3


class ki_absorb(enum.Enum):
    """What an attack does if an android absorbs it."""

    none = 0  # androids can't absorb it
    costs_one = 1  # the attacker pays pcost(1)
    costs_all = 2  # the attacker pays as for any other ending


_STANDARD = (ki_spot.body, ki_spot.head, ki_spot.body, ki_spot.arm, ki_spot.leg, ki_spot.body)
_NO_MSGS = act_msgs()


@dataclass(slots=True, eq=False)
class ki_shot:
    """An attack being made, as the hooks see it."""

    g: GameWorld
    ch: char_data
    attack: ki_attack
    attperc: float = 0.0
    minimum: float = 0.0
    vict: char_data | None = None
    obj: obj_data | None = None
    skill: int = 0  # init_skill()'s roll
    dmg: int = 0
    pl_before: int = 0  # the victim's power level before a hit landed
    mastery: int = 0  # for a hook that rolls for a master's bonus before zanzoken: 0 for none
    landings: int = 1  # how many times a hit lands, for a hook that grants more
    tally: int = 0  # for a through hook: how much of it got through; or for any hook's own count
    where: int = 0  # where a hit landed, once it has
    extra: int = 0  # for hooks: whatever one needs to tell a later one


@dataclass(slots=True, frozen=True, eq=False)
class ki_attack:
    skill: int = 0  # SKILL_
    name: str = ""  # as the zanzoken messages name it
    damtype: int = 0  # damtype()'s number for it
    attperc: float = 0.0  # the share of the charge it uses
    minimum: float = 0.0  # the least share it can be made with
    cooldown: int = 0  # handle_cooldown()
    parry_name: str = ""  # as parry_ki() names it, if not name
    stamina_share: int = 0  # the user needs a 1/this share of their max power level in stamina too, if not 0
    ki_accuracy: bool = True  # roll_accuracy()'s last argument
    kill_mode: int = 1  # can_kill()'s mode for a victim
    not_while_singing: bool = False  # refused while playing a song
    needs_arms: bool = True  # limb_ok() first
    sword: bool = False  # the user's arms as tech_handle_arms() checks them, rather than limb_ok(), and a sword in hand
    sword_checked_early: bool = False  # the sword is checked before the charge is, rather than after
    perfection: bool = (
        False  # perfection 1 adds 5% to attperc, 2 adds 5 to accuracy, 3 takes 5% off the minimum and the cost
    )
    absorb: ki_absorb = ki_absorb.none  # what an android absorbing it does
    block_improves: bool = False  # blocking it improves the victim's block skill
    dodge_dmg_cap: int = 95  # dodging it damages the room by dodge_dmg while the room's damage is at most this
    dodge_dmg: int = 5
    limb_hurt: int = 190  # hurt()'s limb argument for a hit on an arm or a leg
    powerhit_crit: bool = False  # a critical hit does 3x damage, 5x with BONUS_POWERHIT, rather than calc_critical()
    head_mult: int = 0  # a critical hit does this many times the damage, if not as powerhit_crit says
    arm_crit: int = 1  # calc_critical()'s argument for a hit on an arm
    blockable: bool = True  # the victim can block it
    avoid_die: int = 0  # blocking and dodging it are rolled against rand_number(1, this), if not axion_dice(10)
    block_damtype: int = 0  # damtype()'s number for it when blocked, if not damtype
    block_tires: bool = True  # blocking it costs the victim stamina
    dodge_damtype: int = 0  # dodge_ki()'s number for it, if not damtype
    dodge_kind: int = 0  # dodge_ki()'s first argument when it is dodged: 0 straight, 1 homing, 2 guided
    steers: int = 0  # a miss is followed on into the room too: dodge_ki() with this, 1 homing or 2 guided
    guided: bool = False  # it also follows a zanzoken that way, a parry of it hurts the victim for nothing, and a miss of someone with no stamina left hurts them for nothing twice
    homing: bool = False  # it follows a zanzoken as dodge_ki() with 1 after the victim pays, and a miss of someone with no stamina left hurts them for nothing before the attacker pays and again after (quirk)
    parry_returns: bool = True  # a parry sends it on (parry_ki())
    parry_scatters: bool = True  # a parry that isn't guided damages the room as a dodge does
    targets_first: bool = False  # the target is found before the charge is checked, rather than after
    soft_crit: bool = True  # BONUS_SOFT can make a hit on the body critical
    leg_flag: int = 1  # hurt()'s first argument for a hit on a leg
    dodge_scatters: bool = True  # dodging it sends it into the room (dodge_ki(), room damage) and improves dodge
    dodge_improves: bool = True  # if it scatters, dodging it improves the victim's dodge
    damages_eq: bool = True  # a hit damages the equipment where it lands
    limb_eq_first: bool = False  # quirk: a hit on an arm or a leg damages the equipment there before it hurts
    no_objects: str = ""  # if not empty, it can't be aimed at an object, and this says so
    obj_damtype: int = 0  # damtype()'s number for it at an object, if not damtype
    multihit: bool = False  # handle_multihit() after a hit
    needs_free_hand: bool = False  # not with both hands holding weapons
    dodge_explosion: str = (
        "@wA bright explosion erupts from the impact!\r\n"  # told to the room when it is dodged; empty for none
    )
    shots: int = 1  # more than one: the attacker pays on the last, or when one leaves the victim down; each after the first is a fifth less likely to land, and only the first checks the victim is up

    parry: act_msgs = _NO_MSGS  # if it can be parried: parry_ki() sends it on
    block: act_msgs = _NO_MSGS
    dodge: act_msgs = _NO_MSGS
    miss: act_msgs = _NO_MSGS  # when the victim could have avoided it
    miss_spent: act_msgs = _NO_MSGS  # when the victim had no stamina left to avoid it
    hits: tuple[
        act_msgs, ...
    ] = ()  # by where it landed, 1-5 from roll_hitloc() (or 1-6 from locate); missing ones are empty
    spots: tuple[ki_spot, ...] = ()  # what each of those is; none for roll_hitloc()'s body, head, body, arm, leg
    obj_to_char: str = ""
    obj_to_room: str = ""
    obj_hide: bool = False  # act()'s hide_invisible for those two

    # each may be None
    cooldown_for: Callable[[ki_shot], int] | None = None  # handle_cooldown()'s argument, if not cooldown
    cost: Callable[[ki_shot, ki_outcome], float] | None = (
        None  # the share of the charge the attacker pays, if not attperc
    )
    victim_ok: Callable[[ki_shot], bool] | None = None  # false, saying so, if it can't be used on the victim
    to_hit: Callable[[ki_shot], int] | None = None  # the attacker's chance to hit, if not chance_to_hit()
    steady: Callable[[ki_shot, int], int] | None = (
        None  # the last word on its accuracy, just before zanzoken: the new prob
    )
    through: Callable[[ki_shot, int, int], bool] | None = (
        None  # whether it got past the victim, if not prob >= perc - 20
    )
    on_parry: Callable[[ki_shot], None] | None = None  # what a parry does after its messages, if not send it on
    bonus_damage: Callable[[ki_shot], None] | None = None  # after the damage of a hit is rolled
    locate: Callable[[ki_shot], int] | None = None  # where a hit lands, instead of roll_hitloc()
    aim: Callable[[ki_shot, int], int] | None = None  # where a hit lands, given roll_hitloc()'s choice
    before_landing: Callable[[ki_shot], None] | None = None  # before a hit lands, after the attack got through
    strike: Callable[[ki_shot, int], bool] | None = None  # after a hit's messages: true if it dealt the hit itself
    after_hit: Callable[[ki_shot], None] | None = None  # after a hit lands, before the attacker pays
    after_paying: Callable[[ki_shot, ki_outcome], None] | None = None  # right after the attacker pays, however it ended
    on_object: Callable[[ki_shot], bool] | None = None  # aimed at an object: true if it dealt with it
    finish: Callable[[ki_shot, ki_outcome], None] | None = None  # last, however it ended at the victim but absorbed


def _hit_msgs(atk: ki_attack, where: int) -> act_msgs:
    return atk.hits[where - 1] if where - 1 < len(atk.hits) else _NO_MSGS


def _holds_sword(g: GameWorld, ch: char_data) -> bool:
    """A sword technique needs a sword: false, saying so, if ch isn't wielding one"""
    weapon = char_get_equipment(ch, WEAR_WIELD1)
    if weapon is None:
        send_to_char(g, ch, "You need to wield a sword to use this.\r\n")
        return False
    if obj_get_value(weapon, VAL_WEAPON_DAMTYPE) != TYPE_SLASH - TYPE_HIT:
        send_to_char(g, ch, "You are not wielding a sword, you need one to use this technique.\r\n")
        return False
    return True


def _dodge_damtype(atk: ki_attack) -> int:
    return atk.dodge_damtype or atk.damtype


def _perfection(s: ki_shot) -> int:
    return char_get_skills_perf(s.ch, s.attack.skill) if s.attack.perfection else 0


def _pay(s: ki_shot, how: ki_outcome) -> None:
    """The attacker pays for the attack: perfection 3 takes 5% off, if that leaves at least the minimum."""
    if s.attack.cost is not None:
        pcost(s.g, s.ch, s.attack.cost(s, how), 0)
    elif _perfection(s) == 3 and s.attperc > s.minimum:
        pcost(s.g, s.ch, s.attperc - 0.05, 0)
    else:
        pcost(s.g, s.ch, s.attperc, 0)
    if s.attack.after_paying is not None:
        s.attack.after_paying(s, how)


def _land(s: ki_shot) -> None:
    """The victim couldn't avoid it: where it hit, and what that did."""
    g = s.g
    atk = s.attack
    vict = nn(s.vict)

    def damage_eq(loc: int) -> None:
        if atk.damages_eq:
            dam_eq_loc(g, vict, loc)

    s.dmg = damtype(g, s.ch, atk.damtype, s.skill, s.attperc)
    if atk.bonus_damage is not None:
        atk.bonus_damage(s)
    s.pl_before = getCurPL(g, vict)
    where = atk.locate(s) if atk.locate is not None else roll_hitloc(g, s.ch, vict, s.skill)
    if atk.aim is not None:
        where = atk.aim(s, where)
    s.where = where
    if where < 1 or where > 6 or not _hit_msgs(atk, where).to_char:
        return
    ki_act(s, _hit_msgs(atk, where))
    if atk.strike is not None and atk.strike(s, where):
        return
    spot = (atk.spots or _STANDARD)[where - 1]
    if spot == ki_spot.body:
        if atk.soft_crit and char_get_bonuses(s.ch, BONUS_SOFT):
            s.dmg = int(long_double_times(s.dmg, calc_critical(g, s.ch, 2)))
        hurt(g, 0, 0, s.ch, vict, None, s.dmg, 1)
        damage_eq(4)  # 1 arms, 2 legs, 3 head, 4 body
    elif spot == ki_spot.head:
        if atk.head_mult:
            s.dmg *= atk.head_mult
        elif not atk.powerhit_crit:
            s.dmg = int(long_double_times(s.dmg, calc_critical(g, s.ch, 0)))
        else:
            s.dmg *= 5 if char_get_bonuses(s.ch, BONUS_POWERHIT) else 3
        hurt(g, 0, 0, s.ch, vict, None, s.dmg, 1)
        damage_eq(3)
    elif spot == ki_spot.arm:
        s.dmg = int(long_double_times(s.dmg, calc_critical(g, s.ch, atk.arm_crit)))
        if atk.limb_eq_first:
            damage_eq(1)
        hurt(g, 0, atk.limb_hurt, s.ch, vict, None, s.dmg, 1)
        if not atk.limb_eq_first:
            damage_eq(1)
    else:
        s.dmg = int(long_double_times(s.dmg, calc_critical(g, s.ch, 1)))
        if atk.limb_eq_first:
            damage_eq(2)
        hurt(g, atk.leg_flag, atk.limb_hurt, s.ch, vict, None, s.dmg, 1)
        if not atk.limb_eq_first:
            damage_eq(2)


def _scatter_damage(g: GameWorld, s: ki_shot) -> None:
    """The room the attacker is in takes the stray blast's damage."""
    here = s.ch.in_room
    if room_get_dmg(g, here) <= s.attack.dodge_dmg_cap:
        room_set_dmg(g, here, room_get_dmg(g, here) + s.attack.dodge_dmg)


def _shoot_once(s: ki_shot, prob: int, perc: int, pry: int, blk: int, dge: int, pays: bool) -> ki_outcome:
    """One shot at the victim, after zanzoken: avoided, or where it landed. pays: whether the attacker pays for the
    attack now, as they do on the last shot. Returns how it ended."""
    g = s.g
    atk = s.attack
    vict = nn(s.vict)

    def pay_if(how: ki_outcome) -> None:
        if pays:
            _pay(s, how)

    def avoids(chance: int) -> bool:  # the victim blocks or dodges it
        return chance > (rand_number(g, 1, atk.avoid_die) if atk.avoid_die else axion_dice(g, 10))

    def steer() -> None:  # a homing or guided attack the victim got away from
        dodge_ki(g, s.ch, vict, atk.steers, _dodge_damtype(atk), s.skill, atk.skill)

    if (not atk.through(s, prob, perc)) if atk.through is not None else prob < perc - 20:
        if getCurST(g, vict) <= 0:
            ki_act(s, atk.miss_spent)
            if atk.steers:
                steer()
            if atk.homing:  # quirk: before paying, and again after
                hurt(g, 0, 0, s.ch, vict, None, 0, 1)
            pay_if(ki_outcome.spent)
            hurt(g, 0, 0, s.ch, vict, None, 0, 1)
            if atk.guided:  # quirk: twice
                hurt(g, 0, 0, s.ch, vict, None, 0, 1)
            return ki_outcome.spent
        if atk.absorb != ki_absorb.none and tech_handle_android_absorb(g, s.ch, vict):
            if atk.absorb == ki_absorb.costs_one:
                pcost(g, s.ch, 1, 0)
            else:
                _pay(s, ki_outcome.absorbed)
            return ki_outcome.absorbed
        if (
            atk.parry.to_char
            and pry > rand_number(g, 1, 140)
            and (not char_is_npc(vict) or not char_mob_flagged(vict, mob_flag.dummy))
        ):
            ki_act(s, atk.parry)
            if atk.on_parry is not None:
                atk.on_parry(s)
                return ki_outcome.blocked
            pcost(g, vict, 0, cdiv(getEffMaxPL(g, vict), 200))
            if atk.parry_returns:
                parry_ki(g, s.attperc, s.ch, vict, atk.parry_name or atk.name, prob, perc, s.skill, atk.damtype)
            pay_if(ki_outcome.blocked)
            if atk.guided:
                hurt(g, 0, 0, s.ch, vict, None, 0, 1)
            elif atk.parry_scatters:
                _scatter_damage(g, s)
            return ki_outcome.blocked
        if atk.blockable and avoids(blk):
            ki_act(s, atk.block)
            if atk.block_improves:
                improve_skill(g, vict, SKILL_BLOCK, 0)
            pay_if(ki_outcome.blocked)
            if atk.block_tires:
                pcost(g, vict, 0, cdiv(getEffMaxPL(g, vict), 500))
            s.dmg = cdiv(damtype(g, s.ch, atk.block_damtype or atk.damtype, s.skill, s.attperc), 4)
            hurt(g, 0, 0, s.ch, vict, None, s.dmg, 1)
            return ki_outcome.blocked
        if avoids(dge):
            ki_act(s, atk.dodge)
            if atk.dodge_scatters:
                if atk.dodge_explosion:
                    send_to_room(g, vict.in_room, atk.dodge_explosion)
                dodge_ki(g, s.ch, vict, atk.dodge_kind, _dodge_damtype(atk), s.skill, atk.skill)
                _scatter_damage(g, s)
                if atk.dodge_improves:
                    improve_skill(g, vict, SKILL_DODGE, 0)
            pay_if(ki_outcome.dodged)
            hurt(g, 0, 0, s.ch, vict, None, 0, 1)
            return ki_outcome.dodged
        ki_act(s, atk.miss)
        if atk.steers:
            steer()
        pay_if(ki_outcome.missed)
        hurt(g, 0, 0, s.ch, vict, None, 0, 1)
        return ki_outcome.missed

    if atk.before_landing is not None:
        atk.before_landing(s)
    for _ in range(s.landings):
        _land(s)
        if getCurPL(g, vict) <= 0:
            break
    if atk.after_hit is not None:
        atk.after_hit(s)
    pay_if(ki_outcome.hit)
    if atk.multihit:
        handle_multihit(g, s.ch, vict)
    return ki_outcome.hit


def _shoot(s: ki_shot, prob: int, perc: int, pry: int, blk: int, dge: int, pays: bool) -> ki_outcome:
    how = _shoot_once(s, prob, perc, pry, blk, dge, pays)
    if s.attack.finish is not None and how != ki_outcome.absorbed:
        s.attack.finish(s, how)
    return how


def _at_victim(s: ki_shot) -> None:
    g = s.g
    atk = s.attack

    if not can_kill(g, s.ch, s.vict, None, atk.kill_mode):
        return
    if atk.victim_ok is not None and not atk.victim_ok(s):
        return
    vict = nn(s.vict)
    if handle_defender(g, vict, s.ch):
        s.vict = vict = nn(char_get_defender(g, vict))
    improve_skill(g, s.ch, atk.skill, 0)
    index = check_def(g, vict)  # the victim's parry, block and dodge
    prob = roll_accuracy(g, s.ch, s.skill, atk.ki_accuracy)
    if _perfection(s) == 2:
        prob += 5
    perc = atk.to_hit(s) if atk.to_hit is not None else chance_to_hit(g, s.ch)
    index -= handle_speed(g, s.ch, vict)
    avo = cdiv(index, 4)
    pry, blk, dge = handle_defense(g, vict)
    prob -= avo
    pry, blk, dge, prob = tech_handle_posmodifier(vict, pry, blk, dge, prob)
    if atk.steady is not None:
        prob = atk.steady(s, prob)

    if not tech_handle_zanzoken(g, s.ch, vict, atk.name):
        if atk.homing:
            pcost(g, vict, 0, cdiv(getEffMaxPL(g, vict), 200))
            dodge_ki(g, s.ch, vict, 1, _dodge_damtype(atk), s.skill, atk.skill)
            hurt(g, 0, 0, s.ch, vict, None, 0, 1)
            _pay(s, ki_outcome.zanzoken)
        else:
            _pay(s, ki_outcome.zanzoken)
            if atk.guided:
                dodge_ki(g, s.ch, vict, 2, _dodge_damtype(atk), s.skill, atk.skill)
                hurt(g, 0, 0, s.ch, vict, None, 0, 1)
            pcost(g, vict, 0, cdiv(getEffMaxPL(g, vict), 200))
        if atk.finish is not None:
            atk.finish(s, ki_outcome.zanzoken)
        return

    for shot in range(1, atk.shots + 1):
        last = shot == atk.shots
        if shot > 1:
            prob -= cdiv(prob, 5)
        elif (
            atk.shots > 1
            and (char_aff_flagged(vict, aff_flag.spirit) or getCurPL(g, vict) <= 0)
            and not char_is_npc(vict)
        ):
            return
        if _shoot(s, prob, perc, pry, blk, dge, last) == ki_outcome.hit and getCurPL(g, vict) <= 0:
            if not last:
                _pay(s, ki_outcome.hit)
            return


def _at_object(s: ki_shot) -> None:
    g = s.g

    if s.attack.no_objects:
        send_to_char(g, s.ch, s.attack.no_objects)
        return
    # can_kill() refuses a broken object, so it is never broken here
    if not can_kill(g, s.ch, None, s.obj, 1):
        return
    if s.attack.on_object is not None and s.attack.on_object(s):
        return
    s.dmg = cdiv(damtype(g, s.ch, s.attack.obj_damtype or s.attack.damtype, s.skill, s.attperc), 10)
    act(g, s.attack.obj_to_char, s.attack.obj_hide, s.ch, s.obj, None, act_target(act_to.actor))
    act(g, s.attack.obj_to_room, s.attack.obj_hide, s.ch, s.obj, None, act_target(act_to.room))
    hurt(g, 0, 0, s.ch, None, s.obj, s.dmg, 0)
    pcost(g, s.ch, s.attperc, 0)
    if s.attack.after_paying is not None:
        s.attack.after_paying(s, ki_outcome.object)


def ki_act(s: ki_shot, m: act_msgs) -> None:
    """For hooks: the three messages of m about shot's victim"""
    act_triple(s.g, m, s.ch, None, s.vict)


def ki_refund(s: ki_shot, share: float) -> None:
    """For hooks: the attacker gets back this share of what the attack cost, at full skill (60 gets 0.1, 40 0.05)"""
    skill = char_get_skill(s.ch, s.attack.skill)
    if skill >= 100:
        incCurKI(s.g, s.ch, int((getMaxKI(s.g, s.ch) * s.attperc) * share), True)
    elif skill >= 60:
        incCurKI(s.g, s.ch, int((getMaxKI(s.g, s.ch) * s.attperc) * 0.1), True)
    elif skill >= 40:
        incCurKI(s.g, s.ch, int((getMaxKI(s.g, s.ch) * s.attperc) * 0.05), True)


def charge_share(g: GameWorld, ch: char_data) -> float:
    """What share of their max ki ch has charged: a long double quotient, kept as a double."""
    return float(long_double_div(ch.charge, getMaxKI(g, ch)))


def perform_ki_attack(g: GameWorld, ch: char_data, argument: str, attack: ki_attack) -> None:
    s = ki_shot(g, ch, attack, attack.attperc, attack.minimum)
    arg, rest = take_arg(argument)
    arg2, _ = take_arg(rest)

    if attack.not_while_singing and playing_song(g, ch):
        return
    if not can_grav(g, ch) or not check_skill(g, ch, attack.skill):
        return
    if (not tech_handle_arms(g, ch)) if attack.sword else (attack.needs_arms and not limb_ok(g, ch, 0)):
        return
    if (
        attack.needs_free_hand
        and char_get_equipment(ch, WEAR_WIELD1) is not None
        and char_get_equipment(ch, WEAR_WIELD2) is not None
    ):
        send_to_char(g, ch, "Your hands are full!\r\n")
        return
    if not arg and char_get_fighting(g, ch) is None:
        send_to_char(g, ch, "Direct it at who?\r\n")
        return
    if attack.sword and attack.sword_checked_early and not _holds_sword(g, ch):
        return
    if attack.targets_first:
        found, s.vict, s.obj = tech_handle_targeting(g, ch, arg)
        if not found:
            return
    if _perfection(s) == 1:
        s.attperc += 0.05
    elif _perfection(s) == 3:
        s.minimum -= 0.05
        if s.minimum <= 0.0:
            s.minimum = 0.01
    ok, s.attperc = tech_handle_charge(g, ch, arg2, s.minimum, s.attperc)
    if not ok:
        return
    if getMaxKI(g, ch) * s.attperc > ch.charge:
        s.attperc = charge_share(g, ch)
    if not check_points(
        g,
        ch,
        int(getMaxKI(g, ch) * s.minimum),
        cdiv(getEffMaxPL(g, ch), attack.stamina_share) if attack.stamina_share else 0,
    ):
        return
    if attack.sword and not attack.sword_checked_early and not _holds_sword(g, ch):
        return
    s.skill = init_skill(g, ch, attack.skill)
    if not attack.targets_first:
        found, s.vict, s.obj = tech_handle_targeting(g, ch, arg)
        if not found:
            return
    handle_cooldown(g, ch, attack.cooldown_for(s) if attack.cooldown_for is not None else attack.cooldown)
    if s.vict is not None:
        _at_victim(s)
    elif s.obj is not None:
        _at_object(s)

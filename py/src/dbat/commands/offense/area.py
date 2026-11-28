"""Attacks on everyone in the room (bakuhatsuha, hell spear, star nova, kakusanha) as data, as
libs/dbat/src/commands/offense/area.cpp: what every one of them does is perform_area_attack(), and what each does
differently is its area_attack. Each of those caught can vanish from it (a zanzoken, or an icer's speed), escape it, or
be hit."""

# ruff: noqa: E501 - made from the C++ one for one


from __future__ import annotations

import enum
from collections.abc import Callable
from dataclasses import dataclass

from dbat.commands.offense.ki_attack import charge_share
from dbat.consts import POS_SLEEPING, POS_STANDING, SKILL_DODGE, act_to, aff_flag, mob_flag, room_flag
from dbat.entities.accessors import char_get_master
from dbat.entities.character_utils import (
    can_grav,
    chance_to_hit,
    char_aff_flagged,
    char_aff_set,
    char_get_level,
    char_get_skills_perf,
    char_is_icer,
    char_is_npc,
    char_mob_flagged,
    check_points,
    check_skill,
    getCurST,
    getEffMaxPL,
    getMaxKI,
    improve_skill,
    init_skill,
    limb_ok,
    pcost,
    send_to_char,
)
from dbat.entities.iterate import room_people
from dbat.entities.room_utils import room_flagged
from dbat.net.messages import act, act_msgs, act_target, act_triple
from dbat.structs import GameWorld, char_data
from dbat.systems.combat import damtype, handle_cooldown, handle_dodge, handle_knockdown, hurt
from dbat.systems.techniques import tech_handle_charge
from dbat.util.args import take_arg
from dbat.util.cint import cdiv
from dbat.util.rng import rand_number

__all__ = [
    "EXPLOSION_ESCAPE",
    "EXPLOSION_HIT",
    "EXPLOSION_VANISH",
    "area_attack",
    "area_fair_game",
    "area_fair_game_no_group",
    "area_fair_game_ungrouped",
    "area_knockdown",
    "area_shot",
    "area_vanishes",
    "perform_area_attack",
]


@dataclass(slots=True, eq=False)
class area_shot:
    """An area attack being made, as the hooks see it"""

    g: GameWorld
    ch: char_data
    attack: area_attack
    attperc: float = 0.0  # the share of the user's max ki it uses
    minimum: float = 0.0  # the least it can
    skill: int = 0  # init_skill()'s roll
    count: int = 0  # how many were worth aiming at
    dmg: int = 0  # each hit's


class area_knockdown(enum.Enum):
    never = 0
    always = 1  # a standing victim who isn't flying is knocked down
    one_in_four = 2


def area_fair_game(g: GameWorld, ch: char_data, vict: char_data) -> bool:
    """Who an area attack is fair game for: anyone else but a player's spirit, a player under the newbie shield or a mob
    no one may kill"""
    if char_aff_flagged(vict, aff_flag.spirit) and not char_is_npc(vict):
        return False
    if char_get_level(vict) <= 8 and not char_is_npc(vict):
        return False
    return not char_mob_flagged(vict, mob_flag.nokill)


def area_fair_game_ungrouped(g: GameWorld, ch: char_data, vict: char_data) -> bool:
    """... nor one grouped with the user who leads them or whom they lead"""
    if char_aff_flagged(vict, aff_flag.group) and (char_get_master(g, vict) is ch or char_get_master(g, ch) is vict):
        return False
    return area_fair_game(g, ch, vict)


def area_fair_game_no_group(g: GameWorld, ch: char_data, vict: char_data) -> bool:
    """... nor one grouped with the user under the same leader either"""
    if char_aff_flagged(vict, aff_flag.group) and char_get_master(g, vict) is char_get_master(g, ch):
        return False
    return area_fair_game_ungrouped(g, ch, vict)


def area_vanishes(g: GameWorld, ch: char_data, vict: char_data, msgs: act_msgs) -> bool:
    """vict vanishes from it with a zanzoken, or as a fast icer might, saying so by msgs and paying for it; or doesn't"""
    if (
        not ((not char_is_npc(vict) and char_is_icer(vict) and rand_number(g, 1, 30) >= 28) or char_aff_flagged(vict, aff_flag.zanzoken))
        or getCurST(g, vict) < 1 or vict.position == POS_SLEEPING
    ):  # fmt: skip
        return False
    act_triple(g, msgs, ch, None, vict)
    char_aff_set(vict, aff_flag.zanzoken, False)
    pcost(g, vict, 0, cdiv(getEffMaxPL(g, vict), 200))
    return True


# What most say of an explosion that catches everyone
EXPLOSION_VANISH = act_msgs(
    "@C$N@c disappears, avoiding the explosion before reappearing elsewhere!@n",
    "@cYou disappear, avoiding the explosion before reappearing elsewhere!@n",
    "@C$N@c disappears, avoiding the explosion before reappearing elsewhere!@n",
)
EXPLOSION_ESCAPE = act_msgs(
    "@c$N@W manages to escape the explosion!@n",
    "@WYou manage to escape the explosion!@n",
    "@c$N@W manages to escape the explosion!@n",
    True,
)
EXPLOSION_HIT = act_msgs(
    "@R$N@r is caught by the explosion!@n",
    "@RYou are caught by the explosion!@n",
    "@R$N@r is caught by the explosion!@n",
    True,
)

_NO_MSGS = act_msgs()


@dataclass(slots=True, frozen=True, eq=False)
class area_attack:
    skill: int = 0  # SKILL_
    damtype: int = 0  # damtype()'s number for it
    attperc: float = 0.0  # the share of the user's max ki it uses, unless they say
    minimum: float = 0.0  # the least it can
    worth: Callable[[GameWorld, char_data, char_data], bool] = area_fair_game  # who is worth making it for
    caught: Callable[[GameWorld, char_data, char_data], bool] = area_fair_game  # who it then catches
    perfections: bool = False  # perfection 1 uses 5% more, 2 is 5 more skill, 3 is a 5% smaller minimum and cost
    in_peace: bool = False  # quirk: it can be made in a peaceful room
    cooldown_first: int = 0  # handle_cooldown() once there is someone to catch, if any
    cooldown_last: int = 0  # and once it has been made, if any
    cooldown_first_early: bool = False  # quirk: the first comes before the roll to hit, not after
    dodge_low: int = 0  # escaping it is handle_dodge() + rand_number(this, 5) beating the skill
    dodge_improves_first: bool = False  # quirk: an escape improves dodge before it hurts, rather than after
    vanish_hurts: bool = False  # a vanish hurts (for nothing), as starting a fight
    knockdown: area_knockdown = area_knockdown.never
    max_hits: int = 0  # it catches at most this many, if any

    fail: act_msgs = _NO_MSGS  # to_char and to_room: the user's skill fails them
    launch: act_msgs = _NO_MSGS  # to_char and to_room
    vanish: act_msgs = _NO_MSGS  # with the victim
    escape: act_msgs = _NO_MSGS
    hit: act_msgs = _NO_MSGS

    # each may be None
    before_roll: Callable[[area_shot], None] | None = None  # once there is someone to catch, before the skill is tested
    damage: Callable[[area_shot], None] | None = None  # after its damage is rolled
    after: Callable[[area_shot], None] | None = None  # after everyone is caught, before the user pays


def _act_pair(g: GameWorld, msgs: act_msgs, ch: char_data) -> None:
    """The user's side of it: to_char, then to_room"""
    act(g, msgs.to_char, True, ch, None, None, act_target(act_to.actor))
    act(g, msgs.to_room, True, ch, None, None, act_target(act_to.room))


def _pay(s: area_shot) -> None:
    if s.attack.perfections and char_get_skills_perf(s.ch, s.attack.skill) == 3 and s.attperc > s.minimum:
        pcost(s.g, s.ch, s.attperc - 0.05, 0)
    else:
        pcost(s.g, s.ch, s.attperc, 0)


def _catch_everyone(s: area_shot) -> None:
    """Each it catches vanishes, escapes or is hit"""
    g = s.g
    ch = s.ch
    atk = s.attack
    caught = 0

    for vict in room_people(g, ch.in_room):
        if vict is ch or not atk.caught(g, ch, vict):
            continue
        if atk.max_hits and caught >= atk.max_hits:
            continue
        caught += 1
        dge = handle_dodge(g, vict)
        if area_vanishes(g, ch, vict, atk.vanish):
            if atk.vanish_hurts:
                hurt(g, 0, 0, ch, vict, None, 0, 1)
            continue
        if dge + rand_number(g, atk.dodge_low, 5) > s.skill:
            act_triple(g, atk.escape, ch, None, vict)
            if atk.dodge_improves_first:
                improve_skill(g, vict, SKILL_DODGE, 0)
            hurt(g, 0, 0, ch, vict, None, 0, 1)
            if not atk.dodge_improves_first:
                improve_skill(g, vict, SKILL_DODGE, 0)
            continue
        act_triple(g, atk.hit, ch, None, vict)
        if (
            atk.knockdown != area_knockdown.never and not char_aff_flagged(vict, aff_flag.flying) and vict.position == POS_STANDING
            and (atk.knockdown == area_knockdown.always or rand_number(g, 1, 4) == 4)
        ):  # fmt: skip
            handle_knockdown(g, vict)
        hurt(g, 0, 0, ch, vict, None, s.dmg, 1)


def perform_area_attack(g: GameWorld, ch: char_data, argument: str, attack: area_attack) -> None:
    s = area_shot(g, ch, attack, attack.attperc, attack.minimum)
    arg, _ = take_arg(argument)  # how much of the charge to use
    perfection = char_get_skills_perf(ch, attack.skill) if attack.perfections else 0

    if not can_grav(g, ch) or not check_skill(g, ch, attack.skill) or not limb_ok(g, ch, 0):
        return
    if perfection == 1:
        s.attperc += 0.05
    elif perfection == 3:
        s.minimum -= 0.05
        if s.minimum <= 0.0:
            s.minimum = 0.01
    ok, s.attperc = tech_handle_charge(g, ch, arg, s.minimum, s.attperc)
    if not ok:
        return
    if getMaxKI(g, ch) * s.attperc > ch.charge:
        s.attperc = charge_share(g, ch)
    if not check_points(g, ch, int(getMaxKI(g, ch) * s.minimum), 0):
        return
    if not attack.in_peace and room_flagged(g, ch.in_room, room_flag.peaceful):
        send_to_char(g, ch, "This room just has such a peaceful, easy feeling...\r\n")
        return
    s.skill = init_skill(g, ch, attack.skill)
    if perfection == 2:
        s.skill += 5

    for vict in room_people(g, ch.in_room):
        if vict is not ch and attack.worth(g, ch, vict):
            s.count += 1
    if s.count <= 0:
        send_to_char(g, ch, "There is no one worth targeting around.\r\n")
        return

    if attack.cooldown_first and attack.cooldown_first_early:
        handle_cooldown(g, ch, attack.cooldown_first)
    perc = chance_to_hit(g, ch)
    if attack.before_roll is not None:
        attack.before_roll(s)
    if attack.cooldown_first and not attack.cooldown_first_early:
        handle_cooldown(g, ch, attack.cooldown_first)
    if s.skill < perc:
        _act_pair(g, attack.fail, ch)
        _pay(s)
        improve_skill(g, ch, attack.skill, 0)
        return

    _act_pair(g, attack.launch, ch)
    s.dmg = damtype(g, ch, attack.damtype, s.skill, s.attperc)
    if attack.damage is not None:
        attack.damage(s)
    _catch_everyone(s)
    if attack.after is not None:
        attack.after(s)
    _pay(s)
    improve_skill(g, ch, attack.skill, 0)
    if attack.cooldown_last:
        handle_cooldown(g, ch, attack.cooldown_last)

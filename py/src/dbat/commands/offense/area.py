"""Attacks on everyone in the room (bakuhatsuha, hell spear, star nova, kakusanha) as data, as
libs/dbat/src/commands/offense/area.cpp: what every one of them does is perform_area_attack(), and what each does
differently is its area_attack. Each of those caught can vanish from it (a zanzoken, or an icer's speed), escape it, or
be hit."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

import enum
from collections.abc import Callable
from dataclasses import dataclass
from typing import ClassVar

from dbat.combat.accuracy import cool_down
from dbat.combat.damage import attack_damage
from dbat.combat.defence import dodge_roll
from dbat.combat.hit import Hit
from dbat.combat.kinds import AttackKind, DamageSort
from dbat.commands.base import Command
from dbat.commands.offense.ki_attack import charge_share
from dbat.consts import AffFlag, MobFlag, Position, RoomFlag, act_to
from dbat.entities import Character
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.iterate import room_people
from dbat.entities.room_utils import room_of
from dbat.net.messages import act, act_msgs, act_target, act_triple
from dbat.races import Race
from dbat.skills import Skill
from dbat.structs import GameWorld
from dbat.systems.combat import handle_knockdown
from dbat.systems.techniques import tech_handle_charge
from dbat.util.args import take_arg
from dbat.util.rng import rand_number

__all__ = [
    "EXPLOSION_ESCAPE",
    "EXPLOSION_HIT",
    "EXPLOSION_VANISH",
    "AreaAttack",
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
    ch: Character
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


def area_fair_game(g: GameWorld, ch: Character, vict: Character) -> bool:
    """Who an area attack is fair game for: anyone else but a player's spirit, a player under the newbie shield or a mob
    no one may kill"""
    if has_flag(vict, AffFlag.SPIRIT) and not vict.is_npc():
        return False
    if vict.total_level() <= 8 and not vict.is_npc():
        return False
    return not has_flag(vict, MobFlag.NOKILL)


def area_fair_game_ungrouped(g: GameWorld, ch: Character, vict: Character) -> bool:
    """... nor one grouped with the user who leads them or whom they lead"""
    if has_flag(vict, AffFlag.GROUP) and (vict.master is ch or ch.master is vict):
        return False
    return area_fair_game(g, ch, vict)


def area_fair_game_no_group(g: GameWorld, ch: Character, vict: Character) -> bool:
    """... nor one grouped with the user under the same leader either"""
    if has_flag(vict, AffFlag.GROUP) and vict.master is ch.master:
        return False
    return area_fair_game_ungrouped(g, ch, vict)


def area_vanishes(g: GameWorld, ch: Character, vict: Character, msgs: act_msgs) -> bool:
    """vict vanishes from it with a zanzoken, or as a fast icer might, saying so by msgs and paying for it; or doesn't"""
    if (
        not ((not vict.is_npc() and vict.race is Race.ICER and rand_number(g, 1, 30) >= 28) or has_flag(vict, AffFlag.ZANZOKEN))
        or vict.current_stamina() < 1 or vict.position == Position.SLEEPING
    ):  # fmt: skip
        return False
    act_triple(g, msgs, ch, None, vict)
    set_flag(vict, AffFlag.ZANZOKEN, False)
    vict.pay_points(0, vict.effective_maximum_power_level() // 200)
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
    skill: Skill
    kind: AttackKind
    attperc: float = 0.0  # the share of the user's max ki it uses, unless they say
    minimum: float = 0.0  # the least it can
    worth: Callable[[GameWorld, Character, Character], bool] = area_fair_game  # who is worth making it for
    caught: Callable[[GameWorld, Character, Character], bool] = area_fair_game  # who it then catches
    perfections: bool = False  # perfection 1 uses 5% more, 2 is 5 more skill, 3 is a 5% smaller minimum and cost
    in_peace: bool = False  # quirk: it can be made in a peaceful room
    cooldown_first: int = 0  # cool_down() once there is someone to catch, if any
    cooldown_last: int = 0  # and once it has been made, if any
    cooldown_first_early: bool = False  # quirk: the first comes before the roll to hit, not after
    dodge_low: int = 0  # escaping it is dodge_roll() + rand_number(this, 5) beating the skill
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


def _act_pair(g: GameWorld, msgs: act_msgs, ch: Character) -> None:
    """The user's side of it: to_char, then to_room"""
    act(g, msgs.to_char, True, ch, None, None, act_target(act_to.actor))
    act(g, msgs.to_room, True, ch, None, None, act_target(act_to.room))


def _pay(s: area_shot) -> None:
    if s.attack.perfections and s.ch.skill_perfection(s.attack.skill) == 3 and s.attperc > s.minimum:
        s.ch.pay_points(s.attperc - 0.05, 0)
    else:
        s.ch.pay_points(s.attperc, 0)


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
        dge = dodge_roll(vict)
        if area_vanishes(g, ch, vict, atk.vanish):
            if atk.vanish_hurts:
                Hit(ch, vict, 0, DamageSort.KI).deal()
            continue
        if dge + rand_number(g, atk.dodge_low, 5) > s.skill:
            act_triple(g, atk.escape, ch, None, vict)
            if atk.dodge_improves_first:
                vict.improve_skill(Skill.DODGE, 0)
            Hit(ch, vict, 0, DamageSort.KI).deal()
            if not atk.dodge_improves_first:
                vict.improve_skill(Skill.DODGE, 0)
            continue
        act_triple(g, atk.hit, ch, None, vict)
        if (
            atk.knockdown != area_knockdown.never and not has_flag(vict, AffFlag.FLYING) and vict.position == Position.STANDING
            and (atk.knockdown == area_knockdown.always or rand_number(g, 1, 4) == 4)
        ):  # fmt: skip
            handle_knockdown(g, vict)
        Hit(ch, vict, s.dmg, DamageSort.KI).deal()


def perform_area_attack(g: GameWorld, ch: Character, argument: str, attack: area_attack) -> None:
    s = area_shot(g, ch, attack, attack.attperc, attack.minimum)
    arg, _ = take_arg(argument)  # how much of the charge to use
    perfection = ch.skill_perfection(attack.skill) if attack.perfections else 0

    if not ch.can_bear_gravity() or not ch.check_skill(attack.skill) or not ch.limbs_usable(0):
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
    if ch.maximum_ki() * s.attperc > ch.charge:
        s.attperc = charge_share(g, ch)
    if not ch.has_points_for(int(ch.maximum_ki() * s.minimum), 0):
        return
    if not attack.in_peace and has_flag(room_of(g, ch.in_room), RoomFlag.PEACEFUL):
        ch.send("This room just has such a peaceful, easy feeling...\r\n")
        return
    s.skill = ch.skill_for_attempt(attack.skill)
    if perfection == 2:
        s.skill += 5

    for vict in room_people(g, ch.in_room):
        if vict is not ch and attack.worth(g, ch, vict):
            s.count += 1
    if s.count <= 0:
        ch.send("There is no one worth targeting around.\r\n")
        return

    if attack.cooldown_first and attack.cooldown_first_early:
        cool_down(ch, attack.cooldown_first)
    perc = ch.chance_to_hit()
    if attack.before_roll is not None:
        attack.before_roll(s)
    if attack.cooldown_first and not attack.cooldown_first_early:
        cool_down(ch, attack.cooldown_first)
    if s.skill < perc:
        _act_pair(g, attack.fail, ch)
        _pay(s)
        ch.improve_skill(attack.skill, 0)
        return

    _act_pair(g, attack.launch, ch)
    s.dmg = attack_damage(ch, attack.kind, s.skill, s.attperc)
    if attack.damage is not None:
        attack.damage(s)
    _catch_everyone(s)
    if attack.after is not None:
        attack.after(s)
    _pay(s)
    ch.improve_skill(attack.skill, 0)
    if attack.cooldown_last:
        cool_down(ch, attack.cooldown_last)


class AreaAttack(Command):
    """An attack on everyone fair game in the room: perform_area_attack() with its attack."""

    attack: ClassVar[area_attack]

    def execute(self) -> None:
        perform_area_attack(self.g, self.ch, self.args, self.attack)

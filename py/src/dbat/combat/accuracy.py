"""How well an attacker aims: accuracy, where a hit lands and what that is worth, and how long until the next."""

from __future__ import annotations

from typing import Final

from dbat.combat.kinds import HitSpot
from dbat.consts import (
    PULSE_CD1,
    PULSE_CD2,
    PULSE_CD3,
    PULSE_CD4,
    PULSE_CD5,
    PULSE_CD6,
    PULSE_CD7,
    PULSE_CD8,
    PULSE_CD9,
    PULSE_CD10,
    PULSE_CD11,
    PULSE_CD12,
    BonusTrait,
    Limb,
    MobFlag,
    PlayerFlag,
)  # fmt: skip
from dbat.entities import Character
from dbat.entities.flags import has_flag, set_flag
from dbat.senseis import Sensei
from dbat.skills import Skill
from dbat.util.rng import rand_number

__all__ = ["accuracy", "cool_down", "critical", "roll_place", "speed_edge"]


def accuracy(ch: Character, skill: int, *, ki: bool) -> int:
    """The attacker's roll of their skill, as their eye makes it."""
    if not ch.is_npc():
        share = 0.10 if ki else 0.20
        if ch.has_bonus(BonusTrait.ACCURATE):
            skill = int(skill + skill * share)
        elif ch.has_bonus(BonusTrait.POOR_DEPTH):
            skill = int(skill - skill * share)
    if skill < 40:
        skill += rand_number(ch.world, 3, 10)
    return skill


def speed_edge(ch: Character, vict: Character) -> int:
    """What being faster takes off the victim's chance to evade, or slower adds."""
    mine, theirs = ch.speed(), vict.speed()
    for edge, times in ((15, 4), (10, 2), (5, 1)):
        if mine > theirs * times:
            return edge
    for edge, times in ((-15, 4), (-10, 2), (-5, 1)):
        if mine * times < theirs:
            return edge
    return 0


def critical(ch: Character, spot: HitSpot) -> float:
    """What a hit there multiplies damage by."""
    roll = rand_number(ch.world, 1, 100)
    soft = ch.has_bonus(BonusTrait.SOFT)
    match spot:
        case HitSpot.HEAD:
            if roll <= 15 and ch.has_bonus(BonusTrait.POWER_HIT):
                return 4.0
            return 1.0 if soft else 2.0
        case HitSpot.ARM | HitSpot.LEG:
            return 0.25 if soft else 0.5
        case HitSpot.BODY:
            return 0.5 if soft else 1.0


def roll_place(ch: Character, vict: Character, skill: int) -> int:
    """Where an attack lands: 1 the body, 2 the head, 3 the body again, 4 an arm, 5 a leg. (Each attack says
    which of its messages is each of those, and what it counts as.)"""
    g = ch.world
    best = 1000
    if ch.is_npc():
        level = ch.total_level()
        skill = rand_number(g, level, level + 10 if level > 100 else 100)
    elif ch.sensei is Sensei.DABURA and ch.skill_base(Skill.FIGHTING_ARTS) >= 75:
        best -= 200
    if skill >= rand_number(g, 80, best) or skill >= rand_number(g, 50, 750):
        place = 2
    elif skill >= rand_number(g, 50, 350):
        place = 1
    elif skill >= rand_number(g, 30, 200):
        place = 3
    else:
        place = rand_number(g, 4, 5)
    if vict.is_npc():
        return _place_on_mob(vict, place)
    return _place_on_player(vict, place)


def _place_on_player(vict: Character, place: int) -> int:
    armless = vict.limb(Limb.RIGHT_ARM) <= 0 and vict.limb(Limb.LEFT_ARM) <= 0
    legless = vict.limb(Limb.RIGHT_LEG) <= 0 and vict.limb(Limb.LEFT_LEG) <= 0
    if place == 4 and armless:
        place = 5
    if place == 5 and legless:
        place = 1 if armless else 4
    return place


def _place_on_mob(vict: Character, place: int) -> int:
    armless = not has_flag(vict, MobFlag.RARM) and not has_flag(vict, MobFlag.LARM)
    legless = not has_flag(vict, MobFlag.RLEG) and not has_flag(vict, MobFlag.LLEG)
    if place == 4 and armless:
        place = 5
    if place == 5:
        if legless:  # quirk: an arm, though it has none
            return 4
        if armless:  # quirk: so a leg is never hit
            return 1
    return place


# How much a fighter's speed takes off their cooldown, by the speed above which it applies
_SPEED_WAITS: Final = (
    (10000000, 9), (5000000, 8), (2500000, 7), (1000000, 6), (500000, 5), (100000, 4), (50000, 3), (25000, 2), (50, 1),
)  # fmt: skip

_PULSE_CDS: Final = (
    PULSE_CD1, PULSE_CD2, PULSE_CD3, PULSE_CD4, PULSE_CD5, PULSE_CD6, PULSE_CD7, PULSE_CD8, PULSE_CD9, PULSE_CD10,
    PULSE_CD11, PULSE_CD12,
)  # fmt: skip


def cool_down(ch: Character, cooldown: int) -> None:
    """How long until ch's next attack: 0 up, by the attack, and less for the fast. (A blow of a multihit costs none)"""
    if ch.is_npc():
        ch.cooldown = 0
    elif has_flag(ch, PlayerFlag.MULTIHIT):
        set_flag(ch, PlayerFlag.MULTIHIT, False)
        return
    ch.reveal_hiding(0)
    speed = int(ch.speed())
    wait = cooldown * (10 - next((cut for above, cut in _SPEED_WAITS if speed > above), 0))
    if cooldown >= 10:
        wait += 30
    elif cooldown >= 7:
        wait += 20
    elif cooldown >= 3:
        wait += 10
    else:
        wait += cooldown * 10
    step = max(1, min(12, wait // 10))
    if ch.is_npc():
        ch.cooldown = step
    else:
        ch.wait = _PULSE_CDS[step - 1]

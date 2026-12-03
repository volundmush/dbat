"""How someone avoids being hit: parrying, blocking and dodging, and whoever steps in for them."""

from __future__ import annotations

from typing import Final, NamedTuple

from dbat.consts import AffFlag, BonusTrait, Mutation, PlayerFlag, Position, PrefFlag, WearSlot
from dbat.entities import Character
from dbat.entities.flags import has_flag
from dbat.net.messages import act_msgs, act_triple
from dbat.senseis import Sensei
from dbat.skills import Skill
from dbat.util.rng import axion_dice, rand_number
lazy from dbat.combat.groups import leader_sensei

__all__ = ["Defences", "block_roll", "defences", "defender_intercepts", "dodge_roll", "evasion", "parry_roll"]


class Defences(NamedTuple):
    """How well someone parries, blocks and dodges one attack."""

    parry: int
    block: int
    dodge: int

    def placed(self, vict: Character, chance: int) -> tuple[Defences, int]:
        """These, and the attack's chance, as vict's position changes them: what holds of sitting holds of resting, and
        of that for sleeping."""
        divisor = 1
        position = vict.position
        if position in (Position.SLEEPING, Position.RESTING):
            divisor = 4
            chance += 25
        if position in (Position.SLEEPING, Position.RESTING, Position.SITTING):
            divisor *= 2
            chance += 10
        if position == Position.SLEEPING:
            return Defences(0, 0, 0), chance + 50
        return Defences(*(n // divisor for n in self)), chance


# A humanoid mob's roll by its level: (at least, low, high)
type _Tiers = tuple[tuple[int, int, int], ...]
_PARRY_TIERS: Final = ((110, 90, 105), (100, 85, 95), (80, 70, 85), (40, 50, 70))
_BLOCK_TIERS: Final = ((110, 95, 105), (100, 85, 95), (90, 70, 85), (75, 50, 70), (40, 40, 50))
_DODGE_TIERS: Final = ((110, 95, 105), (100, 75, 95), (90, 50, 85), (75, 30, 70), (40, 20, 50))


def _style_bonus(ch: Character) -> int:
    """What a player's fighting style adds to each defense."""
    style = ch.skill_base(Skill.FIGHTING_ARTS)
    return next((b for least, b in ((100, 5), (80, 4), (60, 3), (40, 2), (20, 1)) if style >= least), 0)


def _player_roll(ch: Character, skill: int) -> int:
    return skill + (10 if ch.has_mutation(Mutation.EXTREME_REFLEXES) else 0) + _style_bonus(ch)


def _humanoid_roll(ch: Character, tiers: _Tiers) -> int:
    """By the mob's level: one of tiers, else 15 up to its level."""
    level = ch.total_level()
    low, high = next(((low, high) for least, low, high in tiers if level >= least), (15, 16 if level < 15 else level))
    return rand_number(ch.world, low, high)


def _beast_roll(ch: Character, top: int) -> int:
    return rand_number(ch.world, 5, 6 if top < 5 else top)


def _fumbles(ch: Character) -> bool:
    return axion_dice(ch.world, 0) <= 4


def parry_roll(ch: Character) -> int:
    if _fumbles(ch):
        return 1
    if ch.is_npc():
        if not ch.is_humanoid():
            return rand_number(ch.world, 0, 5)
        return _humanoid_roll(ch, _PARRY_TIERS)
    if has_flag(ch, PrefFlag.NOPARRY):
        return -2
    return _player_roll(ch, ch.skill(Skill.PARRY))


def block_roll(ch: Character) -> int:
    if _fumbles(ch):
        return 1
    if ch.is_npc():
        if not ch.is_humanoid():
            return _beast_roll(ch, ch.total_level() // 4)
        return _humanoid_roll(ch, _BLOCK_TIERS)
    skill = ch.skill(Skill.BLOCK)
    return _player_roll(ch, skill) if skill else 0


def dodge_roll(ch: Character) -> int:
    if _fumbles(ch):
        return 1
    if ch.is_npc():
        if not ch.is_humanoid():
            return _beast_roll(ch, (ch.total_level() + 1) // 8)
        return _humanoid_roll(ch, _DODGE_TIERS)
    skill = ch.skill(Skill.DODGE)
    if not skill:
        return 0
    dodge = _player_roll(ch, skill)
    survival = ch.skill_base(Skill.SURVIVAL)
    dodge += next((b for least, b in ((100, 3), (75, 2), (50, 1)) if survival >= least), 0)
    if ch.skill_base(Skill.ROLL) >= 100:
        dodge += 5
    else:  # quirk: below that it goes by survival, not by rolling
        dodge += next((b for least, b in ((80, 4), (60, 3), (40, 2), (20, 1)) if survival >= least), 0)
    if leader_sensei(ch) is Sensei.TAPION:
        dodge = int(dodge + dodge * 0.05)
    return dodge


def evasion(vict: Character) -> int:
    """What vict's defenses, all told, take off an attack's chance to come near."""
    total = parry_roll(vict) + dodge_roll(vict) + block_roll(vict)
    if has_flag(vict, AffFlag.KNOCKED):
        return 0
    return total // 3 if total > 0 else total


def defences(vict: Character) -> Defences:
    parry = parry_roll(vict)
    block = block_roll(vict)
    dodge = dodge_roll(vict)
    if vict.is_npc():
        return Defences(parry, block, dodge)
    if vict.has_bonus(BonusTrait.WALL):
        block = int(block + vict.skill(Skill.BLOCK) * 0.20)
    if vict.has_bonus(BonusTrait.PUSHOVER):
        block = int(block - vict.skill(Skill.BLOCK) * 0.20)
    if vict.equipment[WearSlot.WIELD] is None and vict.equipment[WearSlot.OFFHAND] is None:
        block += 4
    if vict.has_bonus(BonusTrait.EVASIVE):
        dodge = int(dodge + vict.skill(Skill.DODGE) * 0.15)
    if vict.has_bonus(BonusTrait.PUNCHING_BAG):
        dodge = int(dodge - vict.skill(Skill.DODGE) * 0.15)
    parry, block, dodge = min(parry, 110), min(block, 110), min(dodge, 110)
    if has_flag(vict, PlayerFlag.GOOP) and rand_number(vict.world, 1, 100) >= 15:
        return Defences(parry + 100, block + 100, dodge + 100)
    return Defences(parry, block, dodge)


_INTERCEPTS: Final = act_msgs(
    "@YYou move to and manage to intercept the attack aimed at @y$N@Y!@n",
    "@y$n@Y moves to and manages to intercept the attack aimed at YOU!@n",
    "@y$n@Y moves to and manages to intercept the attack aimed at @y$N@Y!@n",
    True,
)
_TOO_SLOW: Final = act_msgs(
    "@YYou move to intercept the attack aimed at @y$N@Y, but just not fast enough!@n",
    "@y$n@Y moves to intercept the attack aimed at YOU, but $e wasn't fast enough!@n",
    "@y$n@Y moves to intercept the attack aimed at @y$N@Y, but $e wasn't fast enough!@n",
    True,
)


def defender_intercepts(vict: Character, ch: Character) -> bool:
    """Whether vict's defender steps in to take the attack ch aimed at them."""
    g = ch.world
    defender = vict.defender
    if defender is None:
        return False
    luck = int((defender.speed() * 0.01) * rand_number(g, -10, 10))
    ch_luck = int((ch.speed() * 0.01) * rand_number(g, -5, 10))
    if defender.in_room != vict.in_room or not defender.position > Position.SITTING:
        return False
    intercepts = defender.speed() + luck > ch.speed() + ch_luck
    act_triple(g, _INTERCEPTS if intercepts else _TOO_SLOW, defender, None, vict)
    return intercepts

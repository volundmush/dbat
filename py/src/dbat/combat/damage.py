"""How hard an attack hits: attack_damage(), and what it owes to its maker's race, training and state.

A player's damage is first rolled (hand to hand) or taken from their ki, then goes through its kind's boosts (_BOOSTS)
in order; a mob's goes by its power level alone."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Final

from dbat.combat.arith import add_percent, add_share
from dbat.combat.kinds import AttackKind
from dbat.consts import AffFlag, BonusTrait, FightPreference, PlayerFlag
from dbat.entities import Character
from dbat.entities.flags import has_flag, set_flag
from dbat.net.messages import To, act
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.skills import Skill
from dbat.util.rng import large_rand, rand_number
lazy from dbat.combat.groups import leader_sensei

__all__ = ["attack_damage"]

type Boost = Callable[[Effort], None]


@dataclass(slots=True, eq=False)
class Effort:
    """An attack being put together by a player."""

    ch: Character
    kind: AttackKind
    skill: int
    share: float  # of their ki, for an attack of ki
    damage: int = 0

    def add(self, share: float) -> None:
        """That share more damage, or less."""
        self.damage = add_share(self.damage, share)


def attack_damage(ch: Character, kind: AttackKind, skill: int, share: float = 0) -> int:
    if kind is AttackKind.COUNTER and ch.is_npc():  # a mob's counterblow is a punch
        kind = AttackKind.PUNCH
    damage = _mob_damage(ch, kind) if ch.is_npc() else _player_damage(Effort(ch, kind, skill, share))
    if kind is AttackKind.COUNTER:  # (a player's, once its damage is worked out)
        kind = AttackKind.PUNCH
    if ch.kaioken > 0:
        damage += damage // 200 * ch.kaioken
    if has_flag(ch, PlayerFlag.FURY):
        damage = _enraged(ch, kind, damage)
    if not kind.blow:
        damage = int(damage + (damage * 0.005) * ch.aff_abils.intel)
        if ch.preference == FightPreference.WEAPON:
            damage = add_share(damage, -0.25)
        elif ch.preference == FightPreference.THROWING:
            damage = add_share(damage, -0.15)
    elif not ch.is_npc():
        damage = add_share(damage, -0.08)
        if damage > ch.effective_maximum_power_level() * 0.1:
            damage = int(damage * 0.6)
    return damage


def _enraged(ch: Character, kind: AttackKind, damage: int) -> int:
    """A halfbreed's fury: half more from a strike, and perhaps kept; double from anything else, and spent."""
    damage = int(damage * 1.5) if kind.raged else damage * 2
    act("Your rage magnifies your attack power!", ch, to=To.ACTOR)
    act("Swirling energy flows around $n as $e releases $s rage in the attack!", ch)
    if kind.raged:
        if rand_number(ch.world, 1, 10) < 7:
            return damage
        ch.send("You feel less angry.\r\n")
    set_flag(ch, PlayerFlag.FURY, False)
    return damage


# ---- mobs ----

# What is left of the damage of a mob of this level, and of one with this percentage of its power level
_LEVEL_LEFT: Final = ((120, 0.25), (110, 0.45), (100, 0.75))
_HEALTH_LEFT: Final = ((98, None), (90, 0.95), (80, 0.90), (70, 0.85), (50, 0.80), (30, 0.70))


def _mob_damage(ch: Character, kind: AttackKind) -> int:
    damage = int((ch.current_power_level() * 0.05) + (ch.effective_maximum_power_level() * 0.025))
    damage = int(damage + (damage * 0.005) * ch.aff_abils.str)
    left = next((left for least, left in _LEVEL_LEFT if ch.total_level() >= least), None)
    if left is not None:
        damage = int(damage * left)
    stat = ch.aff_abils.str if kind.physical else ch.aff_abils.intel
    damage = int(damage + stat * (damage * 0.005))
    percent = ch.current_power_level() * 100 // ch.effective_maximum_power_level()
    left = next((left for least, left in _HEALTH_LEFT if percent >= least), 0.60)
    if left is not None:
        damage = int(damage * left)
    if ch.sensei != Sensei.COMMONER:
        damage = add_share(damage, 0.3)
    return damage


# ---- players ----


def _player_damage(e: Effort) -> int:
    ch = e.ch
    if e.kind is AttackKind.COUNTER:
        e.kind = AttackKind.PUNCH
    else:
        ch.note_attack(e.kind)
    if e.kind.range is not None:
        base, low, high = e.kind.range
        e.damage = large_rand(
            ch.world,
            base + e.skill // 4 * (ch.current_power_level() // low + ch.aff_abils.str),
            base + e.skill // 4 * (ch.current_power_level() // high + ch.aff_abils.str),
        )
        if not e.kind.blow:
            e.damage += ch.total_level() * 100
        e.damage = int(e.damage + ch.aff_abils.str * (e.damage * 0.005))
    else:
        e.damage = int(ch.maximum_ki() * e.share)
        e.damage += ch.total_level() * e.kind.per_level
        e.damage = int(e.damage * 1.25)
    for boost in _BOOSTS.get(e.kind, ()):
        boost(e)
    return e.damage


def _arts(ch: Character) -> int:
    return ch.skill_base(Skill.FIGHTING_ARTS)


def _arlian(e: Effort) -> None:
    if e.ch.race is Race.ARLIAN:
        e.add(0.2)


def _iron_hand(e: Effort) -> None:
    if e.ch.sensei is Sensei.ANDSIX and _arts(e.ch) >= 75:
        e.add(0.1)


def _brawler(e: Effort) -> None:
    if e.ch.has_bonus(BonusTrait.BRAWLER):
        e.add(0.2)


def _infused(e: Effort) -> None:
    ch = e.ch
    if not has_flag(ch, AffFlag.INFUSE):
        return
    half = ch.skill(Skill.INFUSE) // 2
    e.damage += e.damage // 100 * half
    if ch.sensei is Sensei.JINTO:
        for least, share in ((100, 0.5), (60, 0.25), (40, 0.05)):
            if _arts(ch) >= least:
                e.damage = int(e.damage + ((e.damage * 0.01) * half) * share)
                break


def _hasshuken(e: Effort) -> None:
    """The eight arms, for what hands do; infused ki, if those aren't up."""
    ch = e.ch
    if not has_flag(ch, AffFlag.HASS):
        _infused(e)
        return
    e.damage *= 2
    if ch.sensei is Sensei.KRANE:
        for least, share in ((100, 0.3), (60, 0.2), (40, 0.1)):
            if ch.skill(Skill.HASSHUKEN) >= least:
                e.add(share)
                break


def _taught_by(sensei: Sensei) -> Boost:
    def boost(e: Effort) -> None:
        if e.ch.sensei is sensei and _arts(e.ch) >= 75:
            e.add(0.2)

    return boost


def _unarmed_preference(e: Effort) -> None:
    if e.ch.preference == FightPreference.THROWING:
        e.add(-0.15)
    elif e.ch.preference == FightPreference.HAND_TO_HAND:
        e.add(0.20)


def _weapon_arts(e: Effort) -> None:
    if not has_flag(e.ch, PlayerFlag.THANDW):
        _hasshuken(e)


def _weapon_preference(e: Effort) -> None:
    ch = e.ch
    if ch.preference == FightPreference.KI:
        e.add(-0.20)
    elif ch.preference == FightPreference.WEAPON:
        if ch.charge >= ch.maximum_ki() * 0.05:
            e.damage = int(e.damage + ch.maximum_ki() * 0.05)
            ch.charge = int(ch.charge - ch.maximum_ki() * 0.05)
        elif ch.charge > 0:
            e.damage += ch.charge
            ch.charge = 0


def _leader(e: Effort) -> None:
    if leader_sensei(e.ch) is Sensei.TAPION:
        e.add(0.02)


def _focus(divisor: int) -> Boost:
    def boost(e: Effort) -> None:
        focus = e.ch.skill(Skill.FOCUS)
        if focus > 0:
            e.damage += focus * (e.damage // divisor)

    return boost


def _focus_kamehameha(e: Effort) -> None:
    focus = e.ch.skill(Skill.FOCUS)
    if focus > 0:
        e.damage = int(e.damage + (e.damage * 0.005) * focus)


def _race(race: Race, percent: int, *, genome: bool = False) -> Boost:
    """What the race has a gift for (or those with its genome, too)."""

    def boost(e: Effort) -> None:
        if e.ch.race is race or (genome and e.ch.has_genome(race)):
            e.damage += e.damage // 100 * percent

    return boost


_GRANDMASTER: Final = {101: 1.1, 102: 1.2, 103: 1.3}


def _grandmaster(e: Effort) -> None:
    """A human can know an attack past all limits."""
    if e.ch.race is Race.HUMAN and e.skill in _GRANDMASTER:
        e.damage = int(e.damage * _GRANDMASTER[e.skill])


def _strength(e: Effort) -> None:
    e.damage += e.damage // 100 * e.ch.aff_abils.str


def _intelligence(e: Effort) -> None:
    e.damage += e.damage // 100 * e.ch.aff_abils.intel


def _tribeam_cost(e: Effort) -> None:
    """More than 15% of the charge is paid for in blood."""
    if e.share > 0.15:
        e.ch.lose_health(int(e.ch.effective_maximum_power_level() * ((e.share - 0.15) * 5)), 1)


# The hell spiral's bonus, percent, by the highest form the attacker is in (under the sixth, which doubles it)
_HELL_SPIRAL: Final = (
    (PlayerFlag.TRANS5, 75), (PlayerFlag.TRANS4, 50), (PlayerFlag.TRANS3, 25), (PlayerFlag.TRANS2, 15),
    (PlayerFlag.TRANS1, 5),
)  # fmt: skip


def _form(e: Effort) -> None:
    if has_flag(e.ch, PlayerFlag.TRANS6):
        e.damage *= 2
        return
    percent = next((percent for form, percent in _HELL_SPIRAL if has_flag(e.ch, form)), None)
    if percent is not None:
        e.damage = add_percent(e.damage, percent)


_UNARMED: Final = (_arlian, _iron_hand, _brawler)
_WITH_FEET: Final = (*_UNARMED, _infused, _unarmed_preference)
_WITH_HANDS: Final = (*_UNARMED, _hasshuken, _unarmed_preference)

_FOCUS: Final = _focus(200)
_FOCUSED: Final = (_FOCUS,)
_STUDIED: Final = (_FOCUS, _grandmaster)
_BLAST: Final = (_FOCUS, _race(Race.HUMAN, 25))
_HUMAN: Final = (_FOCUS, _race(Race.HUMAN, 15), _grandmaster)
_SAIYAN: Final = (_FOCUS, _race(Race.SAIYAN, 20), _grandmaster)
_ICER: Final = (_FOCUS, _race(Race.ICER, 20, genome=True), _grandmaster)
_KAI: Final = (_FOCUS, _race(Race.KAI, 20), _grandmaster)

_BOOSTS: Final[dict[AttackKind, tuple[Boost, ...]]] = {
    AttackKind.WEAPON: (_weapon_arts, _brawler, _weapon_preference, _leader),
    AttackKind.PUNCH: (*_UNARMED, _hasshuken, _taught_by(Sensei.ROSHI), _unarmed_preference),
    AttackKind.KICK: (*_UNARMED, _infused, _taught_by(Sensei.KRANE), _unarmed_preference),
    AttackKind.ELBOW: _WITH_HANDS,
    AttackKind.KNEE: _WITH_FEET,
    AttackKind.ROUNDHOUSE: _WITH_FEET,
    AttackKind.UPPERCUT: _WITH_HANDS,
    AttackKind.SLAM: _WITH_FEET,
    AttackKind.HEELDROP: _WITH_FEET,
    AttackKind.BASH: _WITH_FEET,
    AttackKind.HEADBUTT: _WITH_FEET,
    AttackKind.TAILWHIP: (_infused, _unarmed_preference),
    AttackKind.KIBALL: (_focus(1000), _race(Race.HUMAN, 25)),
    AttackKind.KIBLAST: (_focus(500), _race(Race.HUMAN, 25)),
    AttackKind.BEAM: _BLAST,
    AttackKind.TSUIHIDAN: _BLAST,
    AttackKind.RENZOKOU: _BLAST,
    AttackKind.KAMEHAMEHA: (_focus_kamehameha, _grandmaster, _race(Race.HUMAN, 15)),
    AttackKind.MASENKO: _HUMAN,
    AttackKind.DODONPA: _HUMAN,
    AttackKind.GALIK_GUN: _HUMAN,
    AttackKind.DEATHBEAM: _HUMAN,
    AttackKind.ERASER_CANNON: _HUMAN,
    AttackKind.TWIN_SLASH: _HUMAN,
    AttackKind.PSYCHIC_BLAST: _HUMAN,
    AttackKind.HONOO: _HUMAN,
    AttackKind.DUAL_BEAM: _FOCUSED,
    AttackKind.ROGAFUFUKEN: (_strength, _FOCUS, _brawler, _grandmaster),
    AttackKind.BAKUHATSUHA: _HUMAN,
    AttackKind.KIENZAN: _SAIYAN,
    AttackKind.TRIBEAM: (_tribeam_cost, *_SAIYAN),
    AttackKind.SPECIAL_BEAM_CANNON: (_intelligence, *_SAIYAN),
    AttackKind.FINAL_FLASH: _SAIYAN,
    AttackKind.CRUSHER_BALL: _STUDIED,
    AttackKind.DARKNESS_DRAGON_SLASH: _SAIYAN,
    AttackKind.PSYCHIC_BARRAGE: _SAIYAN,
    AttackKind.HELL_FLASH: _STUDIED,
    AttackKind.HELL_SPEAR_BLAST: (_FOCUS, _race(Race.SAIYAN, 20)),
    AttackKind.KAKUSANHA: _ICER,
    AttackKind.BALEFIRE: _ICER,
    AttackKind.BIG_BANG: _ICER,
    AttackKind.PHOENIX_SLASH: _ICER,
    AttackKind.DEATHBALL: _ICER,
    AttackKind.SPIRIT_BALL: _ICER,
    AttackKind.GENKI_DAMA: _KAI,
    AttackKind.GENOCIDE: _KAI,
    AttackKind.KOUSENGAN: _STUDIED,
    AttackKind.WATER_SPIKES: _STUDIED,
    AttackKind.SPIRAL_COMET: _STUDIED,
    AttackKind.SPIRAL_BLAST: _STUDIED,
    AttackKind.STAR_BREAKER: _FOCUSED,
    AttackKind.WATER_RAZOR: _FOCUSED,
    AttackKind.KOTEIRU_BAKUHA: _FOCUSED,
    AttackKind.HELL_SPIRAL: (_FOCUS, _form),
    AttackKind.SEISHOU_ENKO: _FOCUSED,
    AttackKind.STAR_NOVA: (_FOCUS, _race(Race.HUMAN, 15)),
    AttackKind.ZEN_BLADE_STRIKE: _SAIYAN,
    AttackKind.SUNDERING_FORCE: _STUDIED,
    AttackKind.LIGHT_GRENADE: _FOCUSED,
}

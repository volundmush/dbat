"""Races, as libs/dbat/src/systems/races.cpp: so far what loading mobs and saving them use."""

from __future__ import annotations

import dataclasses

from dbat.consts import (
    ADMLVL_IMMORT,
    NUM_RACES,
    NUM_SEX,
    NUM_WEARS,
    RACE_ANDROID,
    RACE_ANIMAL,
    RACE_ARLIAN,
    RACE_BIO,
    RACE_DEMON,
    RACE_DRAGON,
    RACE_HALFBREED,
    RACE_HOSHIJIN,
    RACE_HUMAN,
    RACE_ICER,
    RACE_KAI,
    RACE_KONATSU,
    RACE_MAJIN,
    RACE_MECHANICAL,
    RACE_MUTANT,
    RACE_NAMEK,
    RACE_OGRE,
    RACE_SAIBA,
    RACE_SAIYAN,
    RACE_SERPENT,
    RACE_SPIRIT,
    RACE_TRUFFLE,
    RACE_UNDEFINED,
    RACE_YARDRATIAN,
    SEX_NEUTRAL,
    SIZE_UNDEFINED,
    extra_flag,
    player_flag,
)
from dbat.entities.accessors import getBasePL
from dbat.entities.character_utils import (
    char_body_flagged,
    char_body_set,
    char_ether_stream,
    char_is_hoshijin,
    char_is_human,
    char_is_icer,
    char_is_konatsu,
    char_is_npc,
    char_is_saiyan,
    race_get_size,
)
from dbat.structs import GameWorld, char_data, obj_data, transform_bonus
from dbat.systems.transformations import base_form, oozaru_form
from dbat.util.cint import cdiv, int64
from dbat.util.log import mud_log
from dbat.util.rng import dice

__all__ = [
    "bring_to_cap",
    "calc_soft_cap",
    "get_size",
    "invalid_race",
    "race_can_be_mimiced",
    "race_can_revert",
    "race_can_transform",
    "race_current_form",
    "race_current_trans_tier",
    "race_exists",
    "race_is_playable",
    "race_name",
    "race_rpp_cost",
    "race_soft_cap_table",
    "race_soft_cap_type",
    "race_valid_sex",
    "racial_body_parts",
    "set_height_and_weight_by_race",
    "wield_type",
]

# Taken from the SRD under OGL, converted into metric units: (heights (cm) by sex, heightdie: 2d(heightdie) added to
# height, weights (kg) by sex, weightfac: the added height * weightfac/100 added to weight)
_HW_INFO: tuple[tuple[tuple[int, int, int], int, tuple[int, int, int], int], ...] = (
    ((141, 147, 135), 26, (46, 54, 39), 89),  # RACE_HUMAN
    ((140, 147, 135), 26, (46, 54, 39), 89),  # RACE_SAIYAN
    ((100, 111, 95), 10, (17, 18, 16), 18),  # RACE_ICER
    ((121, 124, 109), 20, (52, 59, 45), 125),  # RACE_KONATSU
    ((137, 140, 135), 20, (40, 45, 36), 89),  # RACE_NAMEK
    ((141, 150, 140), 10, (46, 54, 39), 89),  # RACE_MUTANT
    ((135, 135, 135), 15, (37, 39, 36), 63),  # RACE_KANASSAN
    ((141, 147, 135), 30, (59, 68, 50), 125),  # RACE_HALFBREED
    ((141, 147, 135), 26, (46, 54, 39), 89),  # RACE_BIO
    ((141, 147, 135), 26, (46, 54, 39), 89),  # RACE_ANDROID
    ((141, 147, 135), 26, (46, 54, 39), 89),  # RACE_DEMON
    ((141, 147, 135), 26, (46, 54, 39), 89),  # RACE_MAJIN
    ((141, 147, 135), 26, (46, 54, 39), 89),  # RACE_KAI
    ((40, 50, 45), 16, (16, 24, 9), 8),  # RACE_TRUFFLE
    ((141, 147, 135), 26, (46, 54, 39), 89),  # RACE_GOBLIN
    ((141, 147, 135), 26, (46, 54, 39), 89),  # RACE_ANIMAL
    ((141, 147, 135), 26, (46, 54, 39), 89),  # RACE_ORC
    ((141, 147, 135), 26, (46, 54, 39), 89),  # RACE_SNAKE
    ((141, 147, 135), 26, (46, 54, 39), 89),  # RACE_TROLL
    ((141, 147, 135), 26, (46, 54, 39), 89),  # RACE_MINOTAUR
    ((141, 147, 135), 26, (46, 54, 39), 89),  # RACE_KOBOLD
    ((141, 147, 135), 26, (46, 54, 39), 89),  # RACE_LIZARDFOLK
    ((141, 147, 135), 26, (46, 54, 39), 89),  # RACE_WARHOST
    ((141, 147, 135), 26, (46, 54, 39), 89),  # RACE_FAERIE
)
assert len(_HW_INFO) == NUM_RACES and NUM_SEX == 3


def set_height_and_weight_by_race(g: GameWorld, ch: char_data) -> None:
    """An NPC's height and weight, rolled for its race and sex."""
    if not char_is_npc(ch):
        return
    race = ch.race
    sex = ch.sex
    if sex < SEX_NEUTRAL or sex >= NUM_SEX:
        mud_log("Invalid gender in set_height_and_weight_by_race: {:d}", sex)
        sex = SEX_NEUTRAL
    if race <= RACE_UNDEFINED or race >= NUM_RACES:
        mud_log("Invalid gender in set_height_and_weight_by_race: {:d}", ch.sex)
        race = RACE_UNDEFINED + 1  # the first defined race
    height, heightdie, weight, weightfac = _HW_INFO[race]
    mod = dice(g, 2, heightdie)
    ch.height = height[sex] + mod
    mod *= weightfac
    mod = cdiv(mod, 100)
    ch.weight = weight[sex] + mod


def get_size(ch: char_data) -> int:
    """ch's size, its race's if it has none of its own (which is then its own)."""
    if ch.size == SIZE_UNDEFINED:
        ch.size = race_get_size(ch.race)
    return ch.size


_TRANS_FLAGS = (
    player_flag.trans1,
    player_flag.trans2,
    player_flag.trans3,
    player_flag.trans4,
    player_flag.trans5,
    player_flag.trans6,
)


def _plr_flagged(ch: char_data, flag: player_flag) -> bool:
    return not char_is_npc(ch) and ch.player_specials is not None and ch.player_specials.player_flags.test(flag)


def race_current_trans_tier(ch: char_data) -> int:
    for i, flag in enumerate(_TRANS_FLAGS):
        if _plr_flagged(ch, flag):
            return i + 1
    return 0


hoshi_birth = transform_bonus(bonus=0, mult=2, drain=0, flag=player_flag.trans1)
hoshi_life = transform_bonus(bonus=0, mult=3, drain=0, flag=player_flag.trans2)

# Transformation bonuses, indexed by tier (1-6); entry 0 is unused. Missing tiers are zeroed.
MAX_TRANS_TIER = 6


def _table(*rows: tuple[int, float, float, player_flag]) -> list[transform_bonus]:
    """A race's forms, by tier: entry 0 and those past the rows given are all zeroes."""
    out = [transform_bonus() for _ in range(MAX_TRANS_TIER + 1)]
    for tier, (bonus, mult, drain, flag) in enumerate(rows, 1):
        out[tier] = transform_bonus(bonus=bonus, mult=mult, drain=drain, flag=flag)
    return out


human_trans_bonus = _table(
    (1000000, 2.0, 0.1, player_flag.trans1),
    (12000000, 3.0, 0.2, player_flag.trans2),
    (50000000, 4.0, 0.2, player_flag.trans3),
    (270000000, 4.5, 0.2, player_flag.trans4),
)

saiyan_trans_bonus = _table(
    (800000, 2.0, 0.1, player_flag.trans1),
    (20000000, 3.0, 0.2, player_flag.trans2),
    (80000000, 4.0, 0.2, player_flag.trans3),
    (182000000, 5.5, 0.2, player_flag.trans4),
)

namekian_trans_bonus = _table(
    (200000, 2.0, 0.1, player_flag.trans1),
    (4000000, 3.0, 0.2, player_flag.trans2),
    (65000000, 4.0, 0.2, player_flag.trans3),
    (230000000, 4.5, 0.2, player_flag.trans4),
)

konatsu_trans_bonus = _table(
    (1000000, 2.0, 0.1, player_flag.trans1),
    (56000000, 4.0, 0.2, player_flag.trans2),
    (290000000, 5.0, 0.2, player_flag.trans3),
)

icer_trans_bonus = _table(
    (400000, 2.0, 0.1, player_flag.trans1),
    (7000000, 3.0, 0.2, player_flag.trans2),
    (45000000, 4.0, 0.2, player_flag.trans3),
    (200000000, 5.0, 0.2, player_flag.trans4),
)

saiyan_trans_bonus_legendary = _table(
    (800000, 2.0, 0.1, player_flag.trans1),
    (185000000, 5.5, 0.0, player_flag.trans2),
)

truffle_trans_bonus = _table(
    (1300000, 3.0, 0.1, player_flag.trans1),
    (80000000, 4.0, 0.2, player_flag.trans2),
    (300000000, 5.0, 0.2, player_flag.trans3),
)

kai_trans_bonus = _table(
    (1100000, 3.0, 0.1, player_flag.trans1),
    (115000000, 4.0, 0.2, player_flag.trans2),
    (270000000, 5.0, 0.2, player_flag.trans3),
)

halfbreed_trans_bonus = _table(
    (900000, 2.0, 0.1, player_flag.trans1),
    (16500000, 4.0, 0.2, player_flag.trans2),
    (240000000, 5.0, 0.2, player_flag.trans3),
)

mutant_trans_bonus = _table(
    (100000, 2.0, 0.1, player_flag.trans1),
    (8500000, 3.0, 0.2, player_flag.trans2),
    (80000000, 4.0, 0.2, player_flag.trans3),
)

majin_trans_bonus = _table(
    (1250000, 2.0, 0.0, player_flag.trans1),
    (15000000, 3.0, 0.0, player_flag.trans2),
    (340000000, 4.5, 0.0, player_flag.trans3),
)

bio_trans_bonus = _table(
    (1000000, 2.0, 0.0, player_flag.trans1),
    (8000000, 3.0, 0.0, player_flag.trans2),
    (70000000, 3.5, 0.0, player_flag.trans3),
    (400000000, 4.0, 0.0, player_flag.trans4),
)

android_trans_bonus_sense = _table(
    (12500000, 1.0, 0.0, player_flag.trans1),
    (50000000, 1.0, 0.0, player_flag.trans2),
    (312000000, 1.0, 0.0, player_flag.trans3),
    (2500000000, 1.0, 0.0, player_flag.trans4),
    (5000000000, 1.0, 0.0, player_flag.trans5),
    (10000000000, 1.0, 0.0, player_flag.trans6),
)

android_trans_bonus = _table(
    (5000000, 1.0, 0.0, player_flag.trans1),
    (20000000, 1.0, 0.0, player_flag.trans2),
    (125000000, 1.0, 0.0, player_flag.trans3),
    (1000000000, 1.0, 0.0, player_flag.trans4),
    (2500000000, 1.0, 0.0, player_flag.trans5),
    (5000000000, 1.0, 0.0, player_flag.trans6),
)


def race_trans_table(ch: char_data) -> list[transform_bonus]:
    """The race's forms by tier; none for a race without them."""
    race = ch.race
    if race == RACE_ANDROID:
        return android_trans_bonus_sense if _plr_flagged(ch, player_flag.sensem) else android_trans_bonus
    if race == RACE_SAIYAN:
        return saiyan_trans_bonus_legendary if _plr_flagged(ch, player_flag.lssj) else saiyan_trans_bonus
    return _TRANS_TABLES.get(race, [])


_TRANS_TABLES = {
    RACE_HUMAN: human_trans_bonus,
    RACE_NAMEK: namekian_trans_bonus,
    RACE_ICER: icer_trans_bonus,
    RACE_KONATSU: konatsu_trans_bonus,
    RACE_MUTANT: mutant_trans_bonus,
    RACE_HALFBREED: halfbreed_trans_bonus,
    RACE_BIO: bio_trans_bonus,
    RACE_MAJIN: majin_trans_bonus,
    RACE_KAI: kai_trans_bonus,
    RACE_TRUFFLE: truffle_trans_bonus,
}


def race_current_form(g: GameWorld, ch: char_data) -> transform_bonus:
    """The form ch is in: its bonus, multiplier and drain."""
    if _plr_flagged(ch, player_flag.oozaru):
        return oozaru_form
    if char_is_hoshijin(ch):
        if ch.starphase == 1:  # birth phase
            hoshi_form = dataclasses.replace(hoshi_birth)
            bon_mult = 4.0
        elif ch.starphase == 2:  # life phase
            hoshi_form = dataclasses.replace(hoshi_life)
            bon_mult = 8.0
        else:  # 0, the death phase, or any other
            return base_form
        if char_ether_stream(g, ch):
            bon_mult += 0.5
        hoshi_form.bonus = int64(int((getBasePL(ch) * 0.1) * bon_mult))
        return hoshi_form
    tier = race_current_trans_tier(ch)
    if not tier:
        return base_form
    table = race_trans_table(ch)
    if not table:
        return base_form
    return table[tier]


def invalid_race(ch: char_data, obj: obj_data) -> bool:
    """Whether obj is barred to ch's race, by its anti- and only- flags (never for an immortal)."""
    if ch.admlevel >= ADMLVL_IMMORT:
        return False
    if obj.extra_flags.test(extra_flag.anti_human) and char_is_human(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_saiyan) and char_is_saiyan(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_icer) and char_is_icer(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_konatsu) and char_is_konatsu(ch):
        return True
    if obj.extra_flags.test(extra_flag.only_human) and not char_is_human(ch):
        return True
    if obj.extra_flags.test(extra_flag.only_icer) and not char_is_icer(ch):
        return True
    if obj.extra_flags.test(extra_flag.only_saiyan) and not char_is_saiyan(ch):
        return True
    return obj.extra_flags.test(extra_flag.only_konatsu) and not char_is_konatsu(ch)


# Each race's body parts, by wear position: 0 for a part it hasn't got (races.cpp)
race_bodyparts: tuple[tuple[int, ...], ...] = (
    (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1),
    (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1),
    (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1),
    (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1),
    (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1),
    (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1),
    (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1),
    (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1),
    (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1),
    (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1),
    (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1),
    (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1),
    (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1),
    (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1),
    (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1),
    (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1),
    (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1),
    (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1),
    (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1),
    (0, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1),
    (0, 1, 1, 1, 1, 0, 1, 1, 0, 0, 1, 0, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1),
    (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1),
    (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1),
    (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1),
)


def racial_body_parts(ch: char_data) -> None:
    for i in range(1, NUM_WEARS):
        if race_bodyparts[ch.race][i]:
            char_body_set(ch, i, True)
        elif char_body_flagged(ch, i):
            char_body_set(ch, i, False)


SOFTCAP_FIXED = 0
SOFTCAP_VARIABLE = 1

_SOFT_CAP_VARIABLE = (1500, 4500, 15000, 45000, 60000, 240000, 600000, 750000, 2400000, 4500000)
_SOFT_CAP_FIXED = (500, 1500, 5000, 15000, 20000, 80000, 200000, 250000, 800000, 1500000)
_SOFT_CAP_DEMON = (500, 1500, 5000, 25000, 40000, 100000, 250000, 300000, 1000000, 2000000)


def race_can_transform(r: int) -> bool:
    from dbat import consts as c

    return r in (c.RACE_HUMAN, c.RACE_KAI, c.RACE_TRUFFLE, c.RACE_KONATSU, c.RACE_MUTANT, c.RACE_ICER,
                 c.RACE_HALFBREED, c.RACE_NAMEK, c.RACE_SAIYAN, c.RACE_BIO, c.RACE_MAJIN, c.RACE_ANDROID)  # fmt: skip


def race_can_revert(r: int) -> bool:
    from dbat import consts as c

    if not race_can_transform(r):
        return False
    return r not in (c.RACE_MAJIN, c.RACE_ANDROID, c.RACE_BIO, c.RACE_TRUFFLE)


def race_soft_cap_table(ch: char_data) -> tuple[int, ...]:
    from dbat import consts as c

    if ch.race in (c.RACE_DEMON, c.RACE_KANASSAN):
        return _SOFT_CAP_DEMON
    if ch.race == c.RACE_ANDROID:
        return _SOFT_CAP_FIXED if _plr_flagged(ch, player_flag.absorb) else _SOFT_CAP_VARIABLE
    if ch.race in (c.RACE_BIO, c.RACE_MAJIN):
        return _SOFT_CAP_VARIABLE
    return _SOFT_CAP_FIXED


def race_soft_cap_type(ch: char_data) -> int:
    from dbat import consts as c

    if ch.race in (c.RACE_BIO, c.RACE_MAJIN):
        return SOFTCAP_VARIABLE
    if ch.race == c.RACE_ANDROID:
        return SOFTCAP_FIXED if _plr_flagged(ch, player_flag.absorb) else SOFTCAP_VARIABLE
    return SOFTCAP_FIXED


def _calc_tier(ch: char_data) -> int:
    """(character_utils.cpp's calcTier())"""
    from dbat.util.cint import cdiv, cmod

    tier = cdiv(ch.level, 10)
    if cmod(ch.level, 10) == 0:
        tier -= 1
    return min(max(tier, 0), 9)


def calc_soft_cap(ch: char_data) -> int:
    """(character_utils.cpp)"""
    from dbat.util.cint import int64

    return int64(ch.level * race_soft_cap_table(ch)[_calc_tier(ch)])


def bring_to_cap(ch: char_data) -> None:
    """(commands/other/training.cpp)"""
    from dbat.entities.accessors import getBaseKI, getBasePL, getBaseST
    from dbat.entities.character_utils import gainBaseKI, gainBasePL, gainBaseST

    p_trans = race_can_transform(ch.race) and not race_can_revert(ch.race)
    cap = calc_soft_cap(ch)
    if race_soft_cap_type(ch) == SOFTCAP_FIXED:
        if getBasePL(ch) < cap:
            gainBasePL(ch, cap - getBasePL(ch) - 1, p_trans)
        if getBaseKI(ch) < cap:
            gainBaseKI(ch, cap - getBaseKI(ch) - 1, p_trans)
        if getBaseST(ch) < cap:
            gainBaseST(ch, cap - getBaseST(ch) - 1, p_trans)


def wield_type(chsize: int, weap: obj_data) -> int:
    """How one of chsize holds weap: light, one-handed or two-handed."""
    from dbat import consts as c
    from dbat.util.log import mud_log

    if weap.type_flag != c.ITEM_WEAPON:
        return c.WIELD_TWOHAND if weap.extra_flags.test(c.extra_flag.two_handed) else c.WIELD_ONEHAND
    if chsize > weap.size:
        return c.WIELD_LIGHT
    if chsize >= weap.size - 1:
        return c.WIELD_ONEHAND
    if chsize < weap.size - 1:
        return c.WIELD_TWOHAND
    mud_log("unknown size vector in wield_type: chsize={:d}, weapsize={:d}", chsize, weap.size)
    return c.WIELD_NONE


def race_rpp_cost(r: int) -> bool:
    """The RPP a race once cost: nothing now (the table is commented out in the C++, and it returns a bool)."""
    return False


# The races' names, as they are shown, by RACE_*
_RACE_DISPLAY_NAMES = (
    "Human", "Saiyan", "Icer", "Konatsu", "Namekian", "Mutant", "Kanassan", "Halfbreed",
    "BioAndroid", "Android", "Demon", "Majin", "Kai", "Truffle", "Hoshijin", "Animal",
    "Saiba", "Serpent", "Ogre", "Yardratian", "Arlian", "Dragon", "Mechanical", "Spirit",
)  # fmt: skip


def race_exists(r: int) -> bool:
    return 0 <= r < NUM_RACES


def race_name(r: int) -> str:
    if not race_exists(r):
        return "Unknown"
    return _RACE_DISPLAY_NAMES[r]


def race_is_playable(r_id: int) -> bool:
    """(character_utils.cpp) Whether a player may be of the race."""
    return r_id not in (
        RACE_ANIMAL,
        RACE_SAIBA,
        RACE_SERPENT,
        RACE_OGRE,
        RACE_YARDRATIAN,
        RACE_DRAGON,
        RACE_MECHANICAL,
        RACE_SPIRIT,
    )


def race_can_be_mimiced(r: int) -> bool:
    if r in (RACE_ICER, RACE_NAMEK, RACE_BIO, RACE_DEMON, RACE_MAJIN, RACE_HOSHIJIN, RACE_ARLIAN):
        return False
    return race_is_playable(r)


def race_valid_sex(r: int, sex: int) -> bool:
    return sex == SEX_NEUTRAL if r == RACE_NAMEK else True

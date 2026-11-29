"""Races, as libs/dbat/src/systems/races.cpp: what loading and saving mobs use, the soft caps, and the forms: their tables, names, costs and messages."""

# ruff: noqa: E501 - the forms' messages, made from the C++ one for one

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
    act_to,
    extra_flag,
    player_flag,
)
from dbat.entities.accessors import (
    char_get_absorbs,
    char_get_practice_points,
    char_get_race,
    char_get_rp,
    char_get_transclass,
    char_get_transcost,
    char_set_practice_points,
    char_set_rp,
    char_set_transcost,
    getBasePL,
)
from dbat.entities.character_utils import (
    char_body_flagged,
    char_body_set,
    char_ether_stream,
    char_get_level,
    char_is_hoshijin,
    char_is_human,
    char_is_icer,
    char_is_konatsu,
    char_is_npc,
    char_is_saiyan,
    char_plr_flagged,
    race_get_size,
    send_to_char,
    trans_req,
)
from dbat.net.messages import act, act_target
from dbat.structs import GameWorld, char_data, obj_data, transform_bonus
from dbat.systems.transformations import base_form, oozaru_form
from dbat.util.cint import cdiv, int64
from dbat.util.log import mud_log
from dbat.util.rng import dice
from dbat.util.stringutils import add_commas, str_eq_nocase

__all__ = [
    "bring_to_cap",
    "calc_soft_cap",
    "get_size",
    "invalid_race",
    "race_can_be_mimiced",
    "race_can_revert",
    "race_can_transform",
    "race_check_can_transform",
    "race_check_trans_unlock",
    "race_current_form",
    "race_current_trans_tier",
    "race_display_forms",
    "race_display_trans_req",
    "race_echo_revert",
    "race_echo_transform",
    "race_exists",
    "race_find",
    "race_find_form",
    "race_flag_to_tier",
    "race_has_noisy_transformations",
    "race_is_playable",
    "race_name",
    "race_rpp_cost",
    "race_rpp_refund",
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


def race_has_noisy_transformations(r: int) -> bool:
    return r != RACE_ANDROID


def race_check_can_transform(g: GameWorld, ch: char_data) -> bool:
    """Whether ch can transform just now (not as an oozaru, nor in kaioken), telling them why not."""
    # No point checking for Saiyan/Halfbreed because it's just as expensive to check for the Oozaru flag.
    if _plr_flagged(ch, player_flag.oozaru):
        send_to_char(g, ch, "You are the great Oozaru right now and can't transform!\r\n")
        return False
    if ch.kaioken > 0:
        send_to_char(g, ch, "You are in kaioken right now and can't transform!\r\n")
        return False
    return True


def race_flag_to_tier(flag: player_flag | None) -> int:
    """The tier a form's flag stands for; 0 for none."""
    if flag is None or flag not in _TRANS_FLAGS:
        return 0
    return _TRANS_FLAGS.index(flag) + 1


def _race_max_transform_tier(ch: char_data) -> int:
    race = ch.race
    if race == RACE_SAIYAN:
        return 2 if _plr_flagged(ch, player_flag.lssj) else 4
    if race in (RACE_HUMAN, RACE_ICER, RACE_NAMEK, RACE_BIO):
        return 4
    if race in (RACE_TRUFFLE, RACE_MUTANT, RACE_HALFBREED, RACE_MAJIN, RACE_KAI, RACE_KONATSU):
        return 3
    if race == RACE_ANDROID:
        return 6
    return 0


# Form names accepted by 'transform <form>', mapped to tiers.
_TWO_FORM_NAMES = (("first", 1), ("second", 2))
_THREE_FORM_NAMES = (("first", 1), ("second", 2), ("third", 3))
_FOUR_FORM_NAMES = (("first", 1), ("second", 2), ("third", 3), ("fourth", 4))
_BIO_FORM_NAMES = (("mature", 1), ("semi-perfect", 2), ("perfect", 3), ("super-perfect", 4))
_ANDROID_FORM_NAMES = (("1.0", 1), ("2.0", 2), ("3.0", 3), ("4.0", 4), ("5.0", 5), ("6.0", 6))
_MAJIN_FORM_NAMES = (("affinity", 1), ("super", 2), ("true", 3))


def _race_form_names(ch: char_data) -> tuple[tuple[str, int], ...]:
    """the race's form names; none for a race without forms"""
    race = ch.race
    if race == RACE_ANDROID:
        return _ANDROID_FORM_NAMES
    if race == RACE_BIO:
        return _BIO_FORM_NAMES
    if race == RACE_MAJIN:
        return _MAJIN_FORM_NAMES
    return {2: _TWO_FORM_NAMES, 3: _THREE_FORM_NAMES, 4: _FOUR_FORM_NAMES}.get(_race_max_transform_tier(ch), ())


def race_find_form(ch: char_data, arg: str) -> transform_bonus | None:
    """The form of ch's race named arg (all zeroes for a race with names but no table), or None."""
    table = race_trans_table(ch)
    for name, tier in _race_form_names(ch):
        if str_eq_nocase(name, arg):
            return table[tier] if table else transform_bonus()
    return None


def race_check_trans_unlock(g: GameWorld, ch: char_data, tier: int) -> bool:
    """Whether ch has (or now pays for) the form of tier, telling them what it costs or lacks."""
    # First, check for special requirements which are not 'paid'.
    race = ch.race
    if race == RACE_BIO:
        if tier > 3 - char_get_absorbs(ch):
            send_to_char(g, ch, "You need to absorb something to transform!\r\n")
            return False
    elif race == RACE_MAJIN and tier == 2:
        if char_get_absorbs(ch) > 0:
            send_to_char(g, ch, "You need to ingest someone before you can use that form.\r\n")
            return False
        if char_get_level(ch) < 50:
            send_to_char(g, ch, "You must be at least level 50 to reach that form.\r\n")
            return False

    # Second, check for RPP requirements.
    if race == RACE_ANDROID:
        rpp_cost = 0 if tier == 1 else 5 if tier == 6 else 1  # free for androids at first: they pay PS instead
    elif race == RACE_MAJIN:
        rpp_cost = 1 if tier == 1 else 2 if tier in (2, 3) else 0
    else:
        rpp_cost = 2 if _race_max_transform_tier(ch) == tier else 1

    if rpp_cost and not char_get_transcost(ch, tier - 1):
        if char_get_rp(ch) < rpp_cost:
            send_to_char(g, ch, "You need {:d} RPP in order to unlock this transformation.\r\n", rpp_cost)
            return False
        char_set_rp(ch, char_get_rp(ch) - rpp_cost)
        char_set_transcost(ch, tier - 1, 1)
        send_to_char(g, ch, "You pay {:d} RPP to permanently unlock this transformation!\r\n", rpp_cost)

    # Android upgrades cost PS instead of RPP. But this system has now been standardized so anything can.
    ps_cost = 50 if race == RACE_ANDROID and tier == 1 else 0
    if ps_cost and not char_get_transcost(ch, tier - 1):
        if char_get_practice_points(g, ch) < 50:
            send_to_char(
                g,
                ch,
                "You need {:d} practice points in order to obtain a transformation for the first time.\r\n",
                ps_cost,
            )
            return False
        char_set_practice_points(g, ch, char_get_practice_points(g, ch) - 50)
        char_set_transcost(ch, tier - 1, 1)
        send_to_char(g, ch, "You pay {:d} PS to permanently unlock this transformation!\r\n", ps_cost)

    # if we got down this far, we have unlocked the transformation!
    return True


def _bpl_req(ch: char_data, tier: int) -> str:
    """A form's base PL requirement as race_display_forms() shows it: hidden until ch is within three quarters."""
    return add_commas(trans_req(ch, tier)) if getBasePL(ch) >= trans_req(ch, tier) * 0.75 else "??????????"


def race_display_forms(g: GameWorld, ch: char_data) -> None:
    _sw1 = char_get_race(ch)
    if _sw1 == RACE_HUMAN:
        send_to_char(g, ch, "              @YSuper @CHuman@n\r\n")
        send_to_char(g, ch, "@b------------------------------------------------@n\r\n")
        send_to_char(
            g,
            ch,
            "@YSuper @CHuman @WFirst  @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 1),
        )
        send_to_char(
            g,
            ch,
            "@YSuper @CHuman @WSecond @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 2),
        )
        send_to_char(
            g,
            ch,
            "@YSuper @CHuman @WThird  @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 3),
        )
        send_to_char(
            g,
            ch,
            "@YSuper @CHuman @WFourth @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 4),
        )
        send_to_char(g, ch, "@b------------------------------------------------@n\r\n")
    elif _sw1 == RACE_SAIYAN:
        if char_plr_flagged(ch, player_flag.lssj):
            send_to_char(g, ch, "                @YSuper @CSaiyan@n\r\n")
            send_to_char(g, ch, "@b-------------------------------------------------@n\r\n")
            send_to_char(
                g,
                ch,
                "@YSuper @CSaiyan @WFirst   @R-@G {} BPL Req\r\n",
                _bpl_req(ch, 1),
            )
            send_to_char(
                g,
                ch,
                "@YLegendary @CSuper Saiyan @R-@G {} BPL Req\r\n",
                _bpl_req(ch, 2),
            )
            send_to_char(g, ch, "@b-------------------------------------------------@n\r\n")
        else:
            send_to_char(g, ch, "              @YSuper @CSaiyan@n\r\n")
            send_to_char(g, ch, "@b------------------------------------------------@n\r\n")
            send_to_char(
                g,
                ch,
                "@YSuper @CSaiyan @WFirst  @R-@G {} BPL Req\r\n",
                _bpl_req(ch, 1),
            )
            send_to_char(
                g,
                ch,
                "@YSuper @CSaiyan @WSecond @R-@G {} BPL Req\r\n",
                _bpl_req(ch, 2),
            )
            send_to_char(
                g,
                ch,
                "@YSuper @CSaiyan @WThird  @R-@G {} BPL Req\r\n",
                _bpl_req(ch, 3),
            )
            send_to_char(
                g,
                ch,
                "@YSuper @CSaiyan @WFourth @R-@G {} BPL Req\r\n",
                _bpl_req(ch, 4),
            )
            send_to_char(g, ch, "@b------------------------------------------------@n\r\n")
    elif _sw1 == RACE_ICER:
        send_to_char(g, ch, "              @YTransform@n\r\n")
        send_to_char(g, ch, "@b------------------------------------------------@n\r\n")
        send_to_char(
            g,
            ch,
            "@YTransform @WFirst  @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 1),
        )
        send_to_char(
            g,
            ch,
            "@YTransform @WSecond @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 2),
        )
        send_to_char(
            g,
            ch,
            "@YTransform @WThird  @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 3),
        )
        send_to_char(
            g,
            ch,
            "@YTransform @WFourth @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 4),
        )
        send_to_char(g, ch, "@b------------------------------------------------@n\r\n")
    elif _sw1 == RACE_KONATSU:
        send_to_char(g, ch, "              @YShadow@n\r\n")
        send_to_char(g, ch, "@b------------------------------------------------@n\r\n")
        send_to_char(
            g,
            ch,
            "@YShadow @WFirst  @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 1),
        )
        send_to_char(
            g,
            ch,
            "@YShadow @WSecond @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 2),
        )
        send_to_char(
            g,
            ch,
            "@YShadow @WThird  @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 3),
        )
        send_to_char(g, ch, "@b------------------------------------------------@n\r\n")
    elif _sw1 == RACE_NAMEK:
        send_to_char(g, ch, "              @YSuper @CNamek@n\r\n")
        send_to_char(g, ch, "@b------------------------------------------------@n\r\n")
        send_to_char(
            g,
            ch,
            "@YSuper @CNamek @WFirst  @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 1),
        )
        send_to_char(
            g,
            ch,
            "@YSuper @CNamek @WSecond @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 2),
        )
        send_to_char(
            g,
            ch,
            "@YSuper @CNamek @WThird  @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 3),
        )
        send_to_char(
            g,
            ch,
            "@YSuper @CNamek @WFourth @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 4),
        )
        send_to_char(g, ch, "@b------------------------------------------------@n\r\n")
    elif _sw1 == RACE_MUTANT:
        send_to_char(g, ch, "              @YMutate@n\r\n")
        send_to_char(g, ch, "@b------------------------------------------------@n\r\n")
        send_to_char(
            g,
            ch,
            "@YMutate @WFirst  @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 1),
        )
        send_to_char(
            g,
            ch,
            "@YMutate @WSecond @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 2),
        )
        send_to_char(
            g,
            ch,
            "@YMutate @WThird  @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 3),
        )
        send_to_char(g, ch, "@b------------------------------------------------@n\r\n")
    elif _sw1 == RACE_HALFBREED:
        send_to_char(g, ch, "              @YSuper @CSaiyan@n\r\n")
        send_to_char(g, ch, "@b------------------------------------------------@n\r\n")
        send_to_char(
            g,
            ch,
            "@YSuper @CSaiyan @WFirst  @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 1),
        )
        send_to_char(
            g,
            ch,
            "@YSuper @CSaiyan @WSecond @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 2),
        )
        send_to_char(
            g,
            ch,
            "@YSuper @CSaiyan @WThird  @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 3),
        )
        send_to_char(g, ch, "@b------------------------------------------------@n\r\n")
    elif _sw1 == RACE_BIO:
        send_to_char(g, ch, "              @YPerfection@n\r\n")
        send_to_char(g, ch, "@b------------------------------------------------@n\r\n")
        send_to_char(
            g,
            ch,
            "@YMature        @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 1),
        )
        send_to_char(
            g,
            ch,
            "@YSemi-Perfect  @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 2),
        )
        send_to_char(
            g,
            ch,
            "@YPerfect       @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 3),
        )
        send_to_char(
            g,
            ch,
            "@YSuper Perfect @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 4),
        )
        send_to_char(g, ch, "@b------------------------------------------------@n\r\n")
    elif _sw1 == RACE_ANDROID:
        send_to_char(g, ch, "              @YUpgrade@n\r\n")
        send_to_char(g, ch, "@b------------------------------------------------@n\r\n")
        send_to_char(
            g,
            ch,
            "@Y1.0 @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 1),
        )
        send_to_char(
            g,
            ch,
            "@Y2.0 @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 2),
        )
        send_to_char(
            g,
            ch,
            "@Y3.0 @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 3),
        )
        send_to_char(
            g,
            ch,
            "@Y4.0 @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 4),
        )
        send_to_char(
            g,
            ch,
            "@Y5.0 @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 5),
        )
        send_to_char(
            g,
            ch,
            "@Y6.0 @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 6),
        )
        send_to_char(g, ch, "@b------------------------------------------------@n\r\n")
    elif _sw1 == RACE_MAJIN:
        send_to_char(g, ch, "              @YMorph@n\r\n")
        send_to_char(g, ch, "@b------------------------------------------------@n\r\n")
        send_to_char(
            g,
            ch,
            "@YMorph @WAffinity @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 1),
        )
        send_to_char(
            g,
            ch,
            "@YMorph @WSuper    @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 2),
        )
        send_to_char(
            g,
            ch,
            "@YMorph @WTrue     @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 3),
        )
        send_to_char(g, ch, "@b------------------------------------------------@n\r\n")
    elif _sw1 == RACE_KAI:
        send_to_char(g, ch, "              @YMystic@n\r\n")
        send_to_char(g, ch, "@b------------------------------------------------@n\r\n")
        send_to_char(
            g,
            ch,
            "@YMystic @WFirst     @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 1),
        )
        send_to_char(
            g,
            ch,
            "@YMystic @WSecond    @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 2),
        )
        send_to_char(
            g,
            ch,
            "@YMystic @WThird     @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 3),
        )
        send_to_char(g, ch, "@b------------------------------------------------@n\r\n")
    elif _sw1 == RACE_TRUFFLE:
        send_to_char(g, ch, "              @YAscend@n\r\n")
        send_to_char(g, ch, "@b------------------------------------------------@n\r\n")
        send_to_char(
            g,
            ch,
            "@YAscend @WFirst  @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 1),
        )
        send_to_char(
            g,
            ch,
            "@YAscend @WSecond @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 2),
        )
        send_to_char(
            g,
            ch,
            "@YAscend @WThird @R-@G {} BPL Req\r\n",
            _bpl_req(ch, 3),
        )
        send_to_char(g, ch, "@b------------------------------------------------@n\r\n")
    else:
        send_to_char(g, ch, "You do not have a transformation.\r\n")


def race_display_trans_req(g: GameWorld, ch: char_data) -> None:
    _sw1 = char_get_transclass(ch)
    if _sw1 == 1:
        send_to_char(g, ch, "\r\n@RYou have @rterrible@R transformation BPL Requirements.@n\r\n")
    elif _sw1 == 2:
        send_to_char(g, ch, "\r\n@CYou have @caverage@C transformation BPL Requirements.@n\r\n")
    elif _sw1 == 3:
        send_to_char(g, ch, "\r\n@GYou have @gGREAT@G transformation BPL Requirements.@n\r\n")


def race_echo_transform(g: GameWorld, ch: char_data, tier: int) -> None:
    _sw1 = char_get_race(ch)
    if _sw1 == RACE_HUMAN:
        _sw2 = tier
        if _sw2 == 1:
            act(
                g,
                "@WYou spread your feet out and crouch slightly as a bright white aura bursts around your body. Torrents of white and blue energy burn upwards around your body while your muscles grow and become more defined at the same time. In a sudden rush of power you achieve @CSuper @cHuman @GFirst@W sending surrounding debris high into the sky!",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n@W crouches slightly while spreading $s feet as a bright white aura bursts up around $s body. Torrents of white and blue energy burn upwards around $s body while $s muscles grow and become more defined at the same time. In a sudden rush of power debris is sent flying high into the air with $m achieving @CSuper @cHuman @GFirst@W!",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
        elif _sw2 == 2:
            act(
                g,
                "@WSuddenly a bright white aura bursts into existance around your body, you feel the intensity of your hidden potential boil until it can't be contained any longer! Waves of ki shoot out from your aura streaking outwards in many directions. A roar that shakes everything in the surrounding area sounds right as your energy reaches its potential and you achieve @CSuper @cHuman @GSecond@W!",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n@W is suddenly covered with a bright white aura as $e grits $s teeth, apparently struggling with the power boiling to the surface! Waves of ki shoot out from $s aura, streaking in several directions as a mighty roar shakes everything in the surrounding area. As $s aura calms $e smiles, having achieved @CSuper @cHuman @GSecond@W!",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
        elif _sw2 == 3:
            act(
                g,
                "@WYou clench both of your fists as the bright white aura around your body is absorbed back into your flesh. As it is absorbed, your muscles triple in size and electricity crackles across your flesh. You grin as you feel the power of @CSuper @cHuman @GThird@W!",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n@W clenches both of $s fists as the bright white aura around $s body is absorbed back into $s flesh. As it is absorbed, $s muscles triple in size and bright electricity crackles across $s flesh. $e smiles as $e achieves the power of @CSuper @cHuman @GThird@W!",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
        elif _sw2 == 4:
            act(
                g,
                "@WYou grit your teeth and clench your fists as a sudden surge of power begins to tear through your body! Your muscles lose volume and gain mass, condensing into sleek hyper efficiency as a spectacular shimmering white aura flows over you, flashes of multicolored light flaring up in rising stars around your new form, a corona of glory! You feel your ultimate potential realized as you ascend to @CSuper @cHuman @GFourth@W!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n@W grits $s teeth and clenches $s fists as a sudden surge of power begins to tear through $s body! $n@W's muscles lose volume and gain mass, condensing into sleek hyper efficiency as a spectacular shimmering white aura flows over $m, flashes of multicolored light flare up in rising stars around $s new form, a corona of glory! $n@W smiles as his ultimate potential is realized as $e ascends to @CSuper @cHuman @GFourth@W!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
        else:
            return
    elif _sw1 == RACE_ICER:
        _sw3 = tier
        if _sw3 == 1:
            act(
                g,
                "@WYou yell with pain as your body begins to grow and power surges within! Your legs expand outward to triple their previous length. Soon after your arms, chest, and head follow. Your horns grow longer and curve upwards while lastly your tail expands. You are left confidently standing, having completed your @GFirst @cTransformation@W.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n@W yells with pain as $s body begins to grow and power surges outward! $s legs expand outward to triple their previous length. Soon after $s arms, chest, and head follow. $s horns grow longer and curve upwards while lastly $s tail expands. $e is left confidently standing, having completed $s @GFirst @cTransformation@W.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
        elif _sw3 == 2:
            act(
                g,
                "@WYou yell as pain envelopes your body and a dark aura bursts up! The back of your head stretches out growing multiple spikes along its edges as it grows. In addition to this your shoulders stretch out forming pointed ridges. You cackle as lastly your nose disappears and your face becomes more lizard like. Energy swirls around your body as you realize your @GSecond @cTransformation@W.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n@W yells as pain envelopes $s body and a dark aura bursts up around $m! The back of $s head stretches out growing multiple spikes along its edges as it grows. In addition to this $s shoulders stretch out forming pointed ridges. $e cackles as lastly $s nose disappears and $s face becomes more lizard like. Energy swirls around $s body as $e realizes $s @GSecond @cTransformation@W.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
        elif _sw3 == 3:
            act(
                g,
                "@WA blinding light surrounds your body while your rising power begins to rip up the ground beneath you! Your skin and torso shell begin to crack as your new body struggles to free its self. Huge chunks of debris lift free of the ground as your power begins to rise to unbelievable heights. Suddenly your old skin and torso shell burst off from your body, leaving a sleek form glowing where they had been. Everything comes crashing down as your power evens out, leaving you with your @GThird @cTransformation @Wcompleted!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@WA blinding light surrounds @C$n@W's body while $s rising power begins to rip up the ground beneath $m! $s skin and torso shell begin to crack as $s new body struggles to free its self. Huge chunks of debris lift free of the ground as $s power begins to rise to unbelievable heights. Suddenly $s old skin and torso shell burst off from $s body, leaving a sleek form glowing where they had been. Everything comes crashing down as @C$n@W's power evens out, leaving $m with $s @GThird @cTransformation @Wcompleted!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
        elif _sw3 == 4:
            act(
                g,
                "@WA feeling of complete power courses through your viens as your body begins to change radically! You triple in height while a hard shell forms over your entire torso. Hard bones grow out from your head forming four ridges that jut outward. A hard covering grows up over your mouth and nose completing the transformation! A dark crimson aura flames around your body as you realize your @GFourth @cTransformation@W!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n@W's body begins to change radically! $e triples in height while a hard shell forms over $s entire torso. Hard bones grow out from $s head forming four ridges that jut outward. A hard covering grows up over $s mouth and nose completing the transformation! A dark crimson aura flames around @C$n@W's body as $e realizes $s @GFourth @cTransformation@W!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
    elif _sw1 == RACE_KONATSU:
        _sw4 = tier
        if _sw4 == 1:
            act(
                g,
                "@WA dark shadowy aura with flecks of white energy begins to burn around your body! Strength and agility can be felt rising up within as your form becomes blurred and ethereal looking. You smile as you realize your @GFirst @DShadow @BForm@W!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@WA dark shadowy aura with flecks of white energy begins to burn around @C$n@W's body! $s form becomes blurred and ethereal-looking as $s muscles become strong and lithe. $e smiles as $e achieves $s @GFirst @DShadow @BForm@W!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
        elif _sw4 == 2:
            act(
                g,
                "@WThe shadowy aura surrounding your body burns larger than ever as dark bolts of purple electricity crackles across your skin. Your eyes begin to glow white as shockwaves of power explode outward! All the shadows in the immediate area are absorbed into your aura in an instant as you achieve your @GSecond @DShadow @BForm@W!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@WThe shadowy aura surrounding @C$n@W's body burns larger than ever as dark bolts of purple electricity crackles across $s skin. $s eyes begin to glow white as shockwaves of power explode outward! All the shadows in the immediate area are absorbed into $s aura in an instant as $e achieves $s @GSecond @DShadow @BForm@W!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
        elif _sw4 == 3:
            act(
                g,
                "@WThe shadowy aura around you explodes outward as your power begins to rise!  You're overcome with a sudden realization, that the shadows are an extension of yourself, that light isn't needed for your shadows to bloom.  With this newfound wisdom comes ability and power!  The color in your aura drains as the shadows slide inward and cling to your body like a second, solid black skin!  Shockwaves roll off of you in quick succession, pelting the surrounding area harshly!  Accompanying the waves, a pool of darkness blossoms underneath you, slowly spreading the shadows to the whole area, projecting onto any surface nearby!  Purple and black electricity crackle in your solid white aura, and you grin as you realize your @GThird @DShadow @BForm@W!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@WThe shadowy aura around $n explodes outward as $s power begins to rise!  Realization dawns on $s face, followed shortly by confidence! The color in $s aura drains as the shadows slide inward to cling to $s body like a second, solid black skin! Shockwaves roll off of $n in quick succession, pelting the surrounding area harshly!  Accompanying the waves, a pool of darkness blossoms underneath them, slowly spreading the shadows to the whole area, projecting onto any surface nearby! Purple and black electricity crackle in $s solid white aura, and he grins as $e realizes $s @GThird @DShadow @BForm@W!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
    elif _sw1 == RACE_NAMEK:
        _sw5 = tier
        if _sw5 == 1:
            act(
                g,
                "@WYou crouch down and clench your fists as your muscles begin to bulge! Sweat pours down your body as the ground beneath your feet cracks and warps under the pressure of your rising ki! With a sudden burst that sends debris flying you realize a new plateau in your power, having achieved @CSuper @gNamek @GFirst@W!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n @Wcrouches down and clenches $s fists as $s muscles begin to bulge! Sweat pours down $s body as the ground beneath $s feet cracks and warps under the pressure of  $s rising ki! With a sudden burst that sends debris flying $e seems to realize a new plateau in $s power, having achieved @CSuper @gNamek @GFirst@W!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
        elif _sw5 == 2:
            act(
                g,
                "@WYou gasp in shock as a power within your body that you had not been aware of begins to surge to the surface! Your muscles grow larger as energy crackles between your antennae intensely! A shockwave of energy explodes outward as you achieve a new plateau in power, @CSuper @gNamek @GSecond@W!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n @Wgasps in shock as a power within $s body begins to surge out! $s muscles grow larger as energy crackles between $s antennae intensely! A shockwave of energy explodes outward as $e achieves a new plateau in power, @CSuper @gNamek @GSecond@W!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
        elif _sw5 == 3:
            act(
                g,
                "@WA fierce clear aura bursts up around your body as you struggle to control a growing power within! Energy leaks off of your aura at an astounding rate filling the air around you with small orbs of ki. As your power begins to level off the ambient ki hovering around you is absorbed inward in a sudden shock that leaves your skin glowing! You have achieved a rare power, @CSuper @gNamek @GThird@W!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@WA fierce clear aura bursts up around @C$n@W's body as $e struggles to control $s own power! Energy leaks off of $s aura at an astounding rate filling the air around $m with small orbs of ki. As $s power begins to level off the ambient ki hovering around $m is absorbed inward in a sudden shock that leaves $s skin glowing! $e has achieved a rare power, @CSuper @gNamek @GThird@W!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
        elif _sw5 == 4:
            act(
                g,
                "@WAn inner calm fills your mind as your power surges higher than ever before. Complete clarity puts everything once questioned into perspective. While this inner calm is filling your mind, an outer storm of energy erupts around your body! The storm of energy boils and crackles while growing larger. You have achieved @CSuper @gNamek @GFourth@W, a mystery of the ages.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n@W smiles calmly as a look of complete understand fills $s eyes. While $e remains perfectly calm and detached a massivly powerful storm of energy erupts from his body. This storm of energy shimmers with the colors of the rainbow and boils and crackles with awesome power! $s smile disappears as he realizes a mysterious power of the ages, @CSuper @gNamek @GFourth@W!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
    elif _sw1 == RACE_MUTANT:
        _sw6 = tier
        if _sw6 == 1:
            act(
                g,
                "@WYour flesh grows tougher as power surges up from within. Your fingernails grow longer, sharper, and more claw-like. Lastly your muscles double in size as you achieve your @GFirst @mMutation@W!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n@W flesh grows tougher as power surges up around $m. $s fingernails grow longer, sharper, and more claw-like. Lastly $s muscles double in size as $e achieves $s @GFirst @mMutation@W!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
        elif _sw6 == 2:
            act(
                g,
                "@WSpikes grow out from your elbows as your power begins to climb to new heights. The muscles along your forearms grow to double their former size as the spikes growing from your elbows flatten and sharpen into blades. You have achieved your @GSecond @mMutation@W!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@WSpikes grow out from @C$n@W's elbows as $s power begins to climb to new heights. The muscles along $s forearms grow to double their former size as the spikes growing from $s elbows flatten and sharpen into blades. $e has achieved your @GSecond @mMutation@W!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
        elif _sw6 == 3:
            act(
                g,
                "@WA dark cyan aura bursts up around your body as the ground begins to crack beneath you! You scream out in pain as your power begins to explode! Two large spikes grow out from your shoulder blades as you reach your @GThird @mMutation!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@WA dark cyan aura bursts up around @C$n@W's body as the ground begins to crack beneath $m and $e screams out in pain as $s power begins to explode! Two large spikes grow out from $s shoulder blades as $e reaches $s @GThird @mMutation!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
    elif _sw1 in (RACE_HALFBREED, RACE_SAIYAN):
        _sw7 = tier
        if _sw7 == 1:
            act(
                g,
                "@WSomething inside your mind snaps as your rage spills over! Lightning begins to strike the ground all around you as you feel torrents of power rushing through every fiber of your being. Your hair suddenly turns golden as your eyes change to the color of emeralds. In a final rush of power a golden aura rushes up around your body! You have become a @CSuper @YSaiyan@W!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n@W screams in rage as lightning begins to crash all around! $s hair turns golden and $s eyes change to an emerald color as a bright golden aura bursts up around $s body! As $s energy stabilizes $e wears a fierce look upon $s face, having transformed into a @CSuper @YSaiyan@W!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
        elif _sw7 == 2:
            if char_plr_flagged(ch, player_flag.lssj):
                act(
                    g,
                    "@WYou roar and then stand at your full height. You flex every muscle in your body as you feel your strength grow! Your eyes begin to glow @wwhite@W with energy, your hair turns @Ygold@W, and at the same time a @wbright @Yg@yo@Yl@yd@Ye@yn@W aura flashes up around your body! You release your @YL@ye@Dg@We@wn@Yd@ya@Dr@Yy@W power upon the universe!@n",
                    True,
                    ch,
                    None,
                    None,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@C$n @Wroars and then stands at $s full height. Then $s muscles start to buldge and grow as $e flexes them! Suddenly $s eyes begin to glow @wwhite@W with energy, $s hair turns @Ygold@W, and at the same time a @wbright @Yg@yo@Yl@yd@Ye@yn@W aura flashes up around $s body! @C$n@W releases $s @YL@ye@Dg@We@wn@Yd@ya@Dr@Yy@W power upon the universe!@n",
                    True,
                    ch,
                    None,
                    None,
                    act_target(act_to.room),
                )
                return
            act(
                g,
                "@WBlinding rage burns through your mind as a sudden eruption of energy surges forth! A golden aura bursts up around your body, glowing as bright as the sun. Rushing winds rocket out from your body in every direction as bolts of electricity begin to crackle in your aura. As your aura dims you are left standing confidently, having achieved @CSuper @YSaiyan @GSecond@W!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n@W stands up straight with $s head back as $e releases an ear piercing scream! A blindingly bright golden aura bursts up around $s body, glowing as bright as the sun. As rushing winds begin to rocket out from $m in every direction, bolts of electricity flash and crackle in $s aura. As $s aura begins to dim $e is left standing confidently, having achieved @CSuper @YSaiyan @GSecond@W!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
        elif _sw7 == 3:
            act(
                g,
                "@WElectricity begins to crackle around your body as your aura grows explosively! You yell as your powerlevel begins to skyrocket while your hair grows to multiple times the length it was previously. Your muscles become incredibly dense instead of growing in size, preserving your speed. Finally your irises appear just as your transformation becomes complete, having achieved @CSuper @YSaiyan @GThird@W!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@WElectricity begins to crackle around @C$n@W, as $s aura grows explosively! $e yells as the energy around $m skyrockets and $s hair grows to multiple times its previous length. $e smiles as $s irises appear and $s muscles tighten up. $s transformation complete, $e now stands confidently, having achieved @CSuper @YSaiyan @GThird@W!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
        elif _sw7 == 4:
            act(
                g,
                "@WHaving absorbed enough blutz waves, your body begins to transform! Red fur grows over certain parts of your skin as your hair grows longer and unkempt. A red outline forms around your eyes while the irises of those very same eyes change to an amber color. Energy crackles about your body violently as you achieve the peak of saiyan perfection, @CSuper @YSaiyan @GFourth@W!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@WHaving absorbed enough blutz waves, @C$n@W's body begins to transform! Red fur grows over certain parts of $s skin as $s hair grows longer and unkempt. A red outline forms around $s eyes while the irises of those very same eyes change to an amber color. Energy crackles about $s body violently as $e achieves the peak of saiyan perfection, @CSuper @YSaiyan @GFourth@W!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
    elif _sw1 == RACE_BIO:
        _sw8 = tier
        if _sw8 == 1:
            act(
                g,
                "@gYou bend over as @rpain@g wracks your body! Your limbs begin to grow out, becoming more defined and muscular. As your limbs finish growing outward you feel a painful sensation coming from your back as a long tail with a spike grows out of your back! As the pain subsides you stand up straight and a current of power shatters part of the ground beneath you. You have @rmatured@g beyond your @Gl@ga@Dr@gv@Ga@ge stage!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@W$n @gbends over as a @rpainful@g look covers $s face! $s limbs begin to grow out, becoming more defined and muscular. As $s limbs finish growing outward $e screams as a long tail with a spike grows rips out of $s back! As $e calms $e stands up straight and a current of power shatters part of the ground beneath $m. $e has @rmatured@g beyond $s @Gl@ga@Dr@gv@Ga@ge stage!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
        elif _sw8 == 2:
            act(
                g,
                "@WYour exoskeleton begins to glow spectacularly while the shape of your body begins to change. Your tail shrinks slightly. Your hands, feet, and facial features become more refined. While your body colors change slightly. The crests on your head change, standing up straighter on either side of your head as well. As you finish transforming a wave of power floods your being. You have achieved your @gSemi@D-@GPerfect @BForm@W!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n@W's exoskeleton begins to glow spectacularly while the shape of $s body begins to change. $s tail shrinks slightly. $s hands, feet, and facial features become more refined. While $s body colors change slightly. The crests on $s head change, standing up straighter on either side of $s head as well. As $e finishes transforming a wave of power rushes out from $m. $e has achieved $s @gSemi@D-@GPerfect @BForm@W!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
        elif _sw8 == 3:
            act(
                g,
                "@WYour whole body is engulfed in blinding light as your exoskeleton begins to change shape! Your hands, feet, and facial features become more refined and humanoid. While your colors change, becoming more subdued and neutral. A bright golden aura bursts up around your body as you achieve your @GPerfect @BForm@W!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n@W whole body is engulfed in blinding light as $s exoskeleton begins to change shape! $s hands, feet, and facial features become more refined and humanoid. While $s colors change, becoming more subdued and neutral. A bright golden aura bursts up around $s body as $e achieves $s @GPerfect @BForm@W!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
        elif _sw8 == 4:
            act(
                g,
                "@WA rush of power explodes from your perfect body, crushing nearby debris and sending dust billowing in all directions. Electricity crackles throughout your aura intensely while your muscles grow slightly larger but incredibly dense. You smile as you realize that you have taken your perfect form beyond imagination. You are now @CSuper @GPerfect@W!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@WA rush of power explodes from @C$n@W's perfect body, crushing nearby debris and sending dust billowing in all directions. Electricity crackles throughout $s aura intensely while $s muscles grow slightly larger but incredibly dense. $e smiles as $e has taken $s perfect form beyond imagination. $e is now @CSuper @GPerfect@W!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
    elif _sw1 == RACE_ANDROID:
        _sw9 = tier
        if _sw9 == 1 or _sw9 == 2 or _sw9 == 3 or _sw9 == 4 or _sw9 == 5 or _sw9 == 6:
            act(
                g,
                "@WYou stop for a moment as the nano-machines within your body reprogram and restructure you. You are now more powerful and efficient!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n @Wstops for a moment as the nano-machines within $s body reprogram and restructure $m. $e is now more powerful and efficient!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
    elif _sw1 == RACE_MAJIN:
        _sw10 = tier
        if _sw10 == 1:
            act(
                g,
                "@WA dark pink aura bursts up around your body as images of good and evil fill your mind! You feel the power within your body growing intensely, reflecting your personal alignment as your body changes!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@WA dark pink aura bursts up around @C$n@W's body as images of good and evil fill $s mind! $e feels the power within $s body growing intensely, reflecting $s personal alignment as $s body changes!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
        elif _sw10 == 2:
            act(
                g,
                "@WAn intense pink aura surrounds your body as it begins to change, taking on the characteristics of those you have ingested! Explosions of pink energy burst into existence all around you as your power soars to sights unseen!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@WAn intense pink aura surrounds @C$n@W's body as it begins to change, taking on the characteristics of those $e has ingested! Explosions of pink energy burst into existence all around $m as $s power soars to sights unseen!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
        elif _sw10 == 3:
            act(
                g,
                "@WRipples of intense pink energy rush upwards around your body as it begins to morph into its truest form! The ground beneath your feet forms into a crater from the very pressure of your rising ki! Earthquakes shudder throughout the area as your finish morphing!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@WRipples of intense pink energy rush upwards around @C$n@W's body as it begins to morph into its truest form! The ground beneath $s feet forms into a crater from the very pressure of $s rising ki! Earthquakes shudder throughout the area as $e finishes morphing!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
    elif _sw1 == RACE_KAI:
        _sw11 = tier
        if _sw11 == 1:
            act(
                g,
                "@WThoughts begin to flow through your mind of events throughout your life. The progression leads up to more recent events and finally to this very moment. All of it's significance overwhelms you momentarily and your motivation and drive increase. As your attention is drawn back to your surroundings, you feel as though your thinking, senses, and reflexes have sharpened dramatically.  At the core of your being, a greater depth of power can be felt.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@W$n@W's face tenses, it becoming clear momentarily that they are deep in thought. After a brief lapse in focus, their attention seems to return to their surroundings. Though it's not apparent why they were so distracted, something definitely seems different about $m.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
        elif _sw11 == 2:
            act(
                g,
                "@WYou feel a sudden rush of emotion, escalating almost to a loss of control as your thoughts race. Your heart begins to beat fast as memories mix with the raw emotion. A faint blue glow begins to surround you. As your emotions level off, you feel a deeper understanding of the universe as you know it. You visibly calm back down to an almost steely eyed resolve as you assess your surroundings. The blue aura wicks around you for a few moments and then dissipates. Thought it's full impact is not yet clear to you, you are left feeling as though both your power and inner strength have turned into nearly bottomless wells.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@W$n@W's appears to be hit by some sudden pangs of agony, their face contorted in pain.  After a moment a faint blue aura appears around them, glowing brighter as time passes. You can feel something in the pit of your stomach, letting you know that something very significant is changing around you. Before long $n@W's aura fades, leaving a very determined looking person in your presence.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
        elif _sw11 == 3:
            act(
                g,
                "@WYour minds' eye becomes overwhelmed by secrets unimaginable. The threads of the very universe become visible in your heightened state of awareness. Reaching out, a single thread vibrates, producing a @Rred @Wcolor -- yours. Your fingertips brush against it and your senses become clouded by a vast expanse of white color and noise. As your vision and hearing return, you understand the threads tying every living being together. Your awareness has expanded beyond comprehension!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n@W's eyes grow wide, mouth agape. $s body begins to shiver uncontrollably! $s arms reaches out cautiously before falling back down to $s side. $s face relaxes visibly, features returning to a normal state. $s irises remain larger than before, a slight smile softening $s gaze.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
    elif _sw1 == RACE_TRUFFLE:
        _sw12 = tier
        if _sw12 == 1:
            act(
                g,
                "@WYour mind accelerates working through the mysteries of the universe while at the same time your body begins to change! Innate nano-technology within your body begins to activate, forming flexible metal plating across parts of your skin!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n@W begins to write complicated calculations in the air as though $e were possessed while at the same time $s body begins to change! Innate nano-technology within $s body begins to activate, forming flexible metal plating across parts of $s skin!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
        elif _sw12 == 2:
            act(
                g,
                "@WComplete understanding of every physical thing floods your mind as the nano-technology within you continues to change your body! Your eyes change; becoming glassy, hard, and glowing. Your muscles merge with a nano-fiber strengthening them at the molecular level! Finally your very bones become plated in nano-metals that have yet to be invented naturally!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n@.s nano-technology continues to change $s body! $s eyes change; becoming glassy, hard, and glowing. $s muscles merge with a nano-fiber strengthening them at the molecular level! Finally $s very bones become plated in nano-metals that have yet to be invented naturally!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
        elif _sw12 == 3:
            act(
                g,
                "@WYou have reached the final stage of enlightenment and the nano-technology thriving inside you begin to initiate the changes! Your neural pathways become refined, your reflexes honed, your auditory and ocular senses sharpening far beyond normal levels! Your gravitational awareness improves, increasing sensitivity and accuracy in your equilibrum!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n begins to mumble quietly, slowly at first and gradually picking up speed. A glint is seen from $s eyes and $s arms reach outwards briefly as $e appears to catch his balance. $s arms drop back to $s sides as balance is regained, a vicious smile on $s face.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
    send_to_char(
        g,
        ch,
        "You strain and scream and... hold on, you don't have a transformation. How did this happen? Go tell an admin!\r\n",
    )
    return


def race_echo_revert(g: GameWorld, ch: char_data, tier: int) -> None:
    _sw1 = char_get_race(ch)
    if _sw1 == RACE_HUMAN:
        _sw2 = tier
        if _sw2 == 1:
            act(g, "@wYou revert from @CSuper @cHuman @GFirst@w.@n", True, ch, None, None, act_target(act_to.actor))
            act(g, "@w$n@w reverts from @CSuper @cHuman @GFirst.@n", True, ch, None, None, act_target(act_to.room))
            return
        elif _sw2 == 2:
            act(g, "@wYou revert from @CSuper @cHuman @GSecond@w.@n", True, ch, None, None, act_target(act_to.actor))
            act(g, "@w$n@w reverts from @CSuper @cHuman @GSecond@w.@n", True, ch, None, None, act_target(act_to.room))
            return
        elif _sw2 == 3:
            act(g, "@wYou revert from @CSuper @cHuman @GThird@w.@n", True, ch, None, None, act_target(act_to.actor))
            act(g, "@w$n@w reverts from @CSuper @cHuman @GThird@w.@n", True, ch, None, None, act_target(act_to.room))
            return
        elif _sw2 == 4:
            act(g, "@wYou revert from @CSuper @cHuman @GFourth@w.@n", True, ch, None, None, act_target(act_to.actor))
            act(g, "@w$n@w reverts from @CSuper @cHuman @GFourth@w.@n", True, ch, None, None, act_target(act_to.room))
            return
    elif _sw1 in (RACE_SAIYAN, RACE_HALFBREED):
        _sw3 = tier
        if _sw3 == 4:
            act(g, "@wYou revert from @CSuper @cSaiyan @GFourth@w.@n", True, ch, None, None, act_target(act_to.actor))
            act(g, "@w$n@w reverts from @CSuper @cSaiyan @GFourth@w.@n", True, ch, None, None, act_target(act_to.room))
            return
        elif _sw3 == 3:
            act(g, "@wYou revert from @CSuper @cSaiyan @GThird@w.@n", True, ch, None, None, act_target(act_to.actor))
            act(g, "@w$n@w reverts from @CSuper @cSaiyan @GThird@w.@n", True, ch, None, None, act_target(act_to.room))
            return
        elif _sw3 == 2:
            if char_plr_flagged(ch, player_flag.lssj):
                act(
                    g,
                    "@wYou revert from your @YLegendary @CSuper Saiyan@w form.@n",
                    True,
                    ch,
                    None,
                    None,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@w$n@w reverts from $s @YLegendary @CSuper Saiyan@w form@w.@n",
                    True,
                    ch,
                    None,
                    None,
                    act_target(act_to.room),
                )
            else:
                act(
                    g,
                    "@wYou revert from @CSuper @cSaiyan @GSecond@w.@n",
                    True,
                    ch,
                    None,
                    None,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@w$n@w reverts from @CSuper @cSaiyan @GSecond@w.@n",
                    True,
                    ch,
                    None,
                    None,
                    act_target(act_to.room),
                )
            return
        elif _sw3 == 1:
            act(g, "@wYou revert from @CSuper @cSaiyan @GFirst@w.@n", True, ch, None, None, act_target(act_to.actor))
            act(g, "@w$n@w reverts from @CSuper @cSaiyan @GFirst.@n", True, ch, None, None, act_target(act_to.room))
            return
    elif _sw1 == RACE_ICER:
        _sw4 = tier
        if _sw4 == 4:
            act(g, "@wYou revert from @CTransform @GFourth@w.@n", True, ch, None, None, act_target(act_to.actor))
            act(g, "@w$n@w reverts from @CTransform @GFourth@w.@n", True, ch, None, None, act_target(act_to.room))
            return
        elif _sw4 == 3:
            act(g, "@wYou revert from @CTransform @GThird@w.@n", True, ch, None, None, act_target(act_to.actor))
            act(g, "@w$n@w reverts from @CTransform @GThird@w.@n", True, ch, None, None, act_target(act_to.room))
            return
        elif _sw4 == 2:
            act(g, "@wYou revert from @CTransform @GSecond@w.@n", True, ch, None, None, act_target(act_to.actor))
            act(g, "@w$n@w reverts from @CTransform @GSecond@w.@n", True, ch, None, None, act_target(act_to.room))
            return
        elif _sw4 == 1:
            act(g, "@wYou revert from @CTransform @GFirst@w.@n", True, ch, None, None, act_target(act_to.actor))
            act(g, "@w$n@w reverts from @CTransform @GFirst.@n", True, ch, None, None, act_target(act_to.room))
            return
    elif _sw1 == RACE_KONATSU:
        _sw5 = tier
        if _sw5 == 3:
            act(g, "@wYou revert from @CShadow @GThird@w.@n", True, ch, None, None, act_target(act_to.actor))
            act(g, "@w$n@w reverts from @CShadow @GThird@w.@n", True, ch, None, None, act_target(act_to.room))
            return
        elif _sw5 == 2:
            act(g, "@wYou revert from @CShadow @GSecond@w.@n", True, ch, None, None, act_target(act_to.actor))
            act(g, "@w$n@w reverts from @CShadow @GSecond@w.@n", True, ch, None, None, act_target(act_to.room))
            return
        elif _sw5 == 1:
            act(g, "@wYou revert from @CShadow @GFirst@w.@n", True, ch, None, None, act_target(act_to.actor))
            act(g, "@w$n@w reverts from @CShadow @GFirst.@n", True, ch, None, None, act_target(act_to.room))
            return
    elif _sw1 == RACE_NAMEK:
        _sw6 = tier
        if _sw6 == 4:
            act(g, "@wYou revert from @CSuper @cNamek @GFourth@w.@n", True, ch, None, None, act_target(act_to.actor))
            act(g, "@w$n@w reverts from @CSuper @cNamek @GFourth@w.@n", True, ch, None, None, act_target(act_to.room))
            return
        elif _sw6 == 3:
            act(g, "@wYou revert from @CSuper @cNamek @GThird@w.@n", True, ch, None, None, act_target(act_to.actor))
            act(g, "@w$n@w reverts from @CSuper @cNamek @GThird@w.@n", True, ch, None, None, act_target(act_to.room))
            return
        elif _sw6 == 2:
            act(g, "@wYou revert from @CSuper @cNamek @GSecond@w.@n", True, ch, None, None, act_target(act_to.actor))
            act(g, "@w$n@w reverts from @CSuper @cNamek @GSecond@w.@n", True, ch, None, None, act_target(act_to.room))
            return
        elif _sw6 == 1:
            act(g, "@wYou revert from @CSuper @cNamek @GFirst@w.@n", True, ch, None, None, act_target(act_to.actor))
            act(g, "@w$n@w reverts from @CSuper @cNamek @GFirst.@n", True, ch, None, None, act_target(act_to.room))
            return
    elif _sw1 == RACE_MUTANT:
        _sw7 = tier
        if _sw7 == 3:
            act(g, "@wYou revert from @CMutate @GThird@w.@n", True, ch, None, None, act_target(act_to.actor))
            act(g, "@w$n@w reverts from @CMutate @GThird@w.@n", True, ch, None, None, act_target(act_to.room))
            return
        elif _sw7 == 2:
            act(g, "@wYou revert from @CMutate @GSecond@w.@n", True, ch, None, None, act_target(act_to.actor))
            act(g, "@w$n@w reverts from @CMutate @GSecond@w.@n", True, ch, None, None, act_target(act_to.room))
            return
        elif _sw7 == 1:
            act(g, "@wYou revert from @CMutate @GFirst@w.@n", True, ch, None, None, act_target(act_to.actor))
            act(g, "@w$n@w reverts from @CMutate @GFirst.@n", True, ch, None, None, act_target(act_to.room))
            return
    elif _sw1 == RACE_KAI:
        _sw8 = tier
        if _sw8 == 3:
            act(g, "@wYou revert from @CMystic @GThird@w.@n", True, ch, None, None, act_target(act_to.actor))
            act(g, "@w$n@w reverts from @CMystic @GThird@w.@n", True, ch, None, None, act_target(act_to.room))
            return
        elif _sw8 == 2:
            act(g, "@wYou revert from @CMystic @GSecond@w.@n", True, ch, None, None, act_target(act_to.actor))
            act(g, "@w$n@w reverts from @CMystic @GSecond@w.@n", True, ch, None, None, act_target(act_to.room))
            return
        elif _sw8 == 1:
            act(g, "@wYou revert from @CMystic @GFirst@w.@n", True, ch, None, None, act_target(act_to.actor))
            act(g, "@w$n@w reverts from @CMystic @GFirst.@n", True, ch, None, None, act_target(act_to.room))
            return


def race_find(arg: str, sex: int, pc_only: bool) -> int:
    """The race named arg that may have sex (and be played, if pc_only), or RACE_UNDEFINED."""
    for r in range(NUM_RACES):
        if pc_only and not race_is_playable(r):
            continue
        if not race_valid_sex(r, sex):
            continue
        if str_eq_nocase(arg, _RACE_DISPLAY_NAMES[r]):
            return r
    return RACE_UNDEFINED


def race_rpp_refund(r: int) -> int:
    """RPP refunded for deleting a character of race r: none (quirk: the C++'s table is commented out)."""
    return 0

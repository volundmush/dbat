"""Races, as libs/dbat/src/systems/races.cpp: so far what loading mobs and saving them use."""

from __future__ import annotations

from dbat.consts import NUM_RACES, NUM_SEX, RACE_UNDEFINED, SEX_NEUTRAL, SIZE_UNDEFINED, player_flag
from dbat.entities.character_utils import char_is_hoshijin, char_is_npc, race_get_size
from dbat.structs import GameWorld, char_data, transform_bonus
from dbat.systems.transformations import base_form
from dbat.util.cint import cdiv
from dbat.util.log import mud_log
from dbat.util.rng import dice

__all__ = ["get_size", "race_current_form", "race_current_trans_tier", "set_height_and_weight_by_race"]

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


def race_current_form(g: GameWorld, ch: char_data) -> transform_bonus:
    """The form ch is in: its bonus, multiplier and drain. Only the base form so far: the others' tables come with
    players (P2h), and asking for one before then is an error, not a wrong answer."""
    if _plr_flagged(ch, player_flag.oozaru):
        raise NotImplementedError("oozaru_form: P2h")
    if char_is_hoshijin(ch):
        if ch.starphase in (1, 2):
            raise NotImplementedError("the Hoshijin's birth and life phases: P2h")
        return base_form
    if not race_current_trans_tier(ch):
        return base_form
    raise NotImplementedError("the races' transformation tables: P2h")

"""Generated from dbat/consts/applies.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.name_table import name_table

__all__ = [
    "APPLY_AC",
    "APPLY_ACCURACY",
    "APPLY_AGE",
    "APPLY_ALLSAVES",
    "APPLY_ALL_STATS",
    "APPLY_CHA",
    "APPLY_CHAR_HEIGHT",
    "APPLY_CHAR_WEIGHT",
    "APPLY_CLASS",
    "APPLY_CON",
    "APPLY_DAMAGE",
    "APPLY_DEX",
    "APPLY_EXP",
    "APPLY_FEAT",
    "APPLY_FORTITUDE",
    "APPLY_GOLD",
    "APPLY_HIT",
    "APPLY_INT",
    "APPLY_KI",
    "APPLY_LEVEL",
    "APPLY_LIFEMAX",
    "APPLY_MANA",
    "APPLY_MOVE",
    "APPLY_NONE",
    "APPLY_RACE",
    "APPLY_REFLEX",
    "APPLY_REGEN",
    "APPLY_RESISTANCE",
    "APPLY_SKILL",
    "APPLY_SPELL_LVL_0",
    "APPLY_SPELL_LVL_1",
    "APPLY_SPELL_LVL_2",
    "APPLY_SPELL_LVL_3",
    "APPLY_SPELL_LVL_4",
    "APPLY_SPELL_LVL_5",
    "APPLY_SPELL_LVL_6",
    "APPLY_SPELL_LVL_7",
    "APPLY_SPELL_LVL_8",
    "APPLY_SPELL_LVL_9",
    "APPLY_STR",
    "APPLY_TRAIN",
    "APPLY_TURN_LEVEL",
    "APPLY_UNUSED3",
    "APPLY_UNUSED4",
    "APPLY_WILL",
    "APPLY_WIS",
    "NUM_APPLIES",
    "apply_types",
]

APPLY_NONE: Final = 0
APPLY_STR: Final = 1
APPLY_DEX: Final = 2
APPLY_INT: Final = 3
APPLY_WIS: Final = 4
APPLY_CON: Final = 5
APPLY_CHA: Final = 6
APPLY_CLASS: Final = 7
APPLY_LEVEL: Final = 8
APPLY_AGE: Final = 9
APPLY_CHAR_WEIGHT: Final = 10
APPLY_CHAR_HEIGHT: Final = 11
APPLY_MANA: Final = 12
APPLY_HIT: Final = 13
APPLY_MOVE: Final = 14
APPLY_GOLD: Final = 15
APPLY_EXP: Final = 16
APPLY_AC: Final = 17
APPLY_ACCURACY: Final = 18
APPLY_DAMAGE: Final = 19
APPLY_REGEN: Final = 20
APPLY_TRAIN: Final = 21
APPLY_LIFEMAX: Final = 22
APPLY_UNUSED3: Final = 23
APPLY_UNUSED4: Final = 24
APPLY_RACE: Final = 25
APPLY_TURN_LEVEL: Final = 26
APPLY_SPELL_LVL_0: Final = 27
APPLY_SPELL_LVL_1: Final = 28
APPLY_SPELL_LVL_2: Final = 29
APPLY_SPELL_LVL_3: Final = 30
APPLY_SPELL_LVL_4: Final = 31
APPLY_SPELL_LVL_5: Final = 32
APPLY_SPELL_LVL_6: Final = 33
APPLY_SPELL_LVL_7: Final = 34
APPLY_SPELL_LVL_8: Final = 35
APPLY_SPELL_LVL_9: Final = 36
APPLY_KI: Final = 37
APPLY_FORTITUDE: Final = 38
APPLY_REFLEX: Final = 39
APPLY_WILL: Final = 40
APPLY_SKILL: Final = 41
APPLY_FEAT: Final = 42
APPLY_ALLSAVES: Final = 43
APPLY_RESISTANCE: Final = 44
APPLY_ALL_STATS: Final = 45
NUM_APPLIES: Final = 46
apply_types: Final = name_table(
    (
        "NONE",
        "STR",
        "AGL",
        "INT",
        "WIS",
        "CON",
        "SPD",
        "CLASS",
        "LEVEL",
        "AGE",
        "CHAR_WEIGHT",
        "CHAR_HEIGHT",
        "MAXKI",
        "MAXPL",
        "MAXST",
        "GOLD",
        "EXP",
        "ARMOR",
        "FISHBONUS",
        "DAMAGE",
        "REGEN RATE",
        "AUTO-TRAIN SKILL",
        "LIFEFORCE MAX",
        "UNUSED3",
        "UNUSED4",
        "RACE",
        "TURN_LEVEL",
        "SPELL_LEVEL_0",
        "SPELL_LEVEL_1",
        "SPELL_LEVEL_2",
        "SPELL_LEVEL_3",
        "SPELL_LEVEL_4",
        "SPELL_LEVEL_5",
        "SPELL_LEVEL_6",
        "SPELL_LEVEL_7",
        "SPELL_LEVEL_8",
        "SPELL_LEVEL_9",
        "MAX_KI",
        "FORTITUDE",
        "REFLEX",
        "WILL",
        "SKILL",
        "FEAT",
        "ALL_SAVES",
        "RESISTANCE",
        "ALL_STATS",
    )
)

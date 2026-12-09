"""Constants of the players: accounts, tells and new characters' defaults: the C++'s dbat/account.hpp,
dbat/character_utils.hpp, dbat/pfdefaults.hpp."""

from __future__ import annotations

from typing import Final

from dbat.vnum import room_vnum

__all__ = [
    "MAX_ACCOUNT_SLOTS",
    "NO_LAST_TELL",
    "PFDEF_AC",
    "PFDEF_ACCURACY",
    "PFDEF_ALIGNMENT",
    "PFDEF_BADPWS",
    "PFDEF_BANK",
    "PFDEF_BASEKI",
    "PFDEF_BASEPL",
    "PFDEF_BASEST",
    "PFDEF_BOARD",
    "PFDEF_CHA",
    "PFDEF_CLASS",
    "PFDEF_CON",
    "PFDEF_DEX",
    "PFDEF_DISTFEA",
    "PFDEF_DROOM",
    "PFDEF_DRUNK",
    "PFDEF_EXP",
    "PFDEF_EYE",
    "PFDEF_FREEZELEV",
    "PFDEF_GAUNTLET",
    "PFDEF_GOLD",
    "PFDEF_HAIRL",
    "PFDEF_HEIGHT",
    "PFDEF_HOMETOWN",
    "PFDEF_HUNGER",
    "PFDEF_INT",
    "PFDEF_INVISLEV",
    "PFDEF_KI",
    "PFDEF_LEVEL",
    "PFDEF_LOADROOM",
    "PFDEF_LPLAY",
    "PFDEF_MAXKI",
    "PFDEF_OLC",
    "PFDEF_PRACTICES",
    "PFDEF_RACE",
    "PFDEF_RADAR1",
    "PFDEF_RADAR2",
    "PFDEF_RADAR3",
    "PFDEF_SKIN",
    "PFDEF_SPEAKING",
    "PFDEF_STR",
    "PFDEF_THIRST",
    "PFDEF_WEIGHT",
    "PFDEF_WIMPLEV",
    "PFDEF_WIS",
]


MAX_ACCOUNT_SLOTS: Final = 5


NO_LAST_TELL: Final = -1


PFDEF_CLASS: Final = 0
PFDEF_LEVEL: Final = 0
PFDEF_HOMETOWN: Final = room_vnum(0)
PFDEF_HEIGHT: Final = 0
PFDEF_WEIGHT: Final = 0
PFDEF_ALIGNMENT: Final = 0
PFDEF_LOADROOM: Final = room_vnum(300)
PFDEF_INVISLEV: Final = 0
PFDEF_FREEZELEV: Final = 0
PFDEF_WIMPLEV: Final = 0
PFDEF_BADPWS: Final = 0
PFDEF_PRACTICES: Final = 0
PFDEF_GOLD: Final = 0
PFDEF_BANK: Final = 0
PFDEF_EXP: Final = 0
PFDEF_ACCURACY: Final = 0
PFDEF_AC: Final = 0
PFDEF_STR: Final = 0
PFDEF_DEX: Final = 0
PFDEF_INT: Final = 0
PFDEF_WIS: Final = 0
PFDEF_CON: Final = 0
PFDEF_CHA: Final = 0
PFDEF_KI: Final = 0
PFDEF_MAXKI: Final = 0
PFDEF_BASEPL: Final = 0
PFDEF_BASEKI: Final = 0
PFDEF_BASEST: Final = 0
PFDEF_DROOM: Final = room_vnum(0)
PFDEF_HUNGER: Final = 0
PFDEF_THIRST: Final = 0
PFDEF_DRUNK: Final = 0
PFDEF_RACE: Final = 0
PFDEF_HAIRL: Final = 0
PFDEF_SKIN: Final = 0
PFDEF_EYE: Final = 0
PFDEF_DISTFEA: Final = 0
PFDEF_RADAR1: Final = room_vnum(0)
PFDEF_RADAR2: Final = room_vnum(0)
PFDEF_RADAR3: Final = room_vnum(0)
PFDEF_LPLAY: Final = 0
PFDEF_BOARD: Final = 0
PFDEF_SPEAKING: Final = 0
PFDEF_OLC: Final = None
PFDEF_GAUNTLET: Final = 0

"""The C++'s dbat/spells.hpp: the flag families are dbat.flags.GameFlag classes (PORT_HISTORY.md §8.5), and the
spells dbat.skills' Spell members (§8.7)."""

from __future__ import annotations

from typing import Final

from dbat.flags import GameFlag
from dbat.game_enum import GameEnum

__all__ = [
    "DEFAULT_STAFF_LVL",
    "DEFAULT_WAND_LVL",
    "MAX_LANGUAGES",
    "MAX_SPELLS",
    "MIN_LANGUAGES",
    "SAVING_FORTITUDE",
    "SAVING_WILL",
    "SKILL_LANG_COMMON",
    "SKILL_LANG_DRACONIC",
    "SKILL_LANG_DWARVEN",
    "SKILL_LANG_ELVEN",
    "SKLEARN_CROSSCLASS",
    "CastType",
    "MagComponent",
    "MagRoutine",
    "MagSave",
    "SkillFlag",
    "SkillKind",
    "SpellTarget",
]


DEFAULT_STAFF_LVL: Final = 12
DEFAULT_WAND_LVL: Final = 12


SKILL_LANG_COMMON: Final = 141
MIN_LANGUAGES: Final = 141
SKILL_LANG_ELVEN: Final = 142
SKILL_LANG_DWARVEN: Final = 144
SKILL_LANG_DRACONIC: Final = 148
MAX_LANGUAGES: Final = 148
MAX_SPELLS: Final = 90
SAVING_FORTITUDE: Final = 0
SAVING_WILL: Final = 2


SKLEARN_CROSSCLASS: Final = 1


class MagRoutine(GameFlag):
    """dbat/spells.hpp"""

    DAMAGE = 0, "DAMAGE", ""
    AFFECTS = 1, "AFFECTS", ""
    UNAFFECTS = 2, "UNAFFECTS", ""
    POINTS = 3, "POINTS", ""
    ALTER_OBJS = 4, "ALTER_OBJS", ""
    GROUPS = 5, "GROUPS", ""
    MASSES = 6, "MASSES", ""
    AREAS = 7, "AREAS", ""
    SUMMONS = 8, "SUMMONS", ""
    CREATIONS = 9, "CREATIONS", ""
    MANUAL = 10, "MANUAL", ""
    AFFECTSV = 11, "AFFECTSV", ""
    ACTION_FREE = 12, "ACTION_FREE", ""
    ACTION_PARTIAL = 13, "ACTION_PARTIAL", ""
    ACTION_FULL = 14, "ACTION_FULL", ""
    NEXTSTRIKE = 15, "NEXTSTRIKE", ""
    TOUCH_MELEE = 16, "TOUCH_MELEE", ""
    TOUCH_RANGED = 17, "TOUCH_RANGED", ""


class MagSave(GameFlag):
    """dbat/spells.hpp"""

    FORT = 0, "FORT", ""
    REFLEX = 1, "REFLEX", ""
    WILL = 2, "WILL", ""
    HALF = 3, "HALF", ""
    NONE = 4, "NONE", ""
    PARTIAL = 5, "PARTIAL", ""


class MagComponent(GameFlag):
    """dbat/spells.hpp"""

    DIVINE_FOCUS = 0, "DIVINE_FOCUS", ""
    EXP_COST = 1, "EXP_COST", ""
    FOCUS = 2, "FOCUS", ""
    MATERIAL = 3, "MATERIAL", ""
    SOMATIC = 4, "SOMATIC", ""
    VERBAL = 5, "VERBAL", ""


class SpellTarget(GameFlag):
    """dbat/spells.hpp"""

    IGNORE = 0, "IGNORE", ""
    CHAR_ROOM = 1, "CHAR_ROOM", ""
    CHAR_WORLD = 2, "CHAR_WORLD", ""
    FIGHT_SELF = 3, "FIGHT_SELF", ""
    FIGHT_VICT = 4, "FIGHT_VICT", ""
    SELF_ONLY = 5, "SELF_ONLY", "Only a check, use with i.e. spell_target::char_room"
    NOT_SELF = 6, "NOT_SELF", "Only a check, use with i.e. spell_target::char_room"
    OBJ_INV = 7, "OBJ_INV", ""
    OBJ_ROOM = 8, "OBJ_ROOM", ""
    OBJ_WORLD = 9, "OBJ_WORLD", ""
    OBJ_EQUIP = 10, "OBJ_EQUIP", ""


class SkillKind(GameFlag):
    """dbat/spells.hpp"""

    SPELL = 0, "SPELL", ""
    SKILL = 1, "SKILL", ""
    LANG = 2, "LANG", ""
    WEAPON = 3, "WEAPON", ""
    ART = 4, "ART", ""


class SkillFlag(GameFlag):
    """dbat/spells.hpp"""

    NEEDTRAIN = 0, "NEEDTRAIN", ""
    STRMOD = 1, "STRMOD", ""
    DEXMOD = 2, "DEXMOD", ""
    CONMOD = 3, "CONMOD", ""
    INTMOD = 4, "INTMOD", ""
    WISMOD = 5, "WISMOD", ""
    CHAMOD = 6, "CHAMOD", ""
    ARMORBAD = 7, "ARMORBAD", ""
    ARMORALL = 8, "ARMORALL", ""
    TIER1 = 9, "TIER1", ""
    TIER2 = 10, "TIER2", ""
    TIER3 = 11, "TIER3", ""
    TIER4 = 12, "TIER4", ""
    TIER5 = 13, "TIER5", ""


class CastType(GameEnum):
    """How a spell is cast."""

    UNDEFINED = -1, "undefined"
    SPELL = 0, "spell"
    POTION = 1, "potion"
    WAND = 2, "wand"
    STAFF = 3, "staff"
    SCROLL = 4, "scroll"
    STRIKE = 5, "strike"

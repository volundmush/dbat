"""Generated from dbat/spells.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.flag_set import flag_family, flag_traits
from dbat.name_table import name_table

__all__ = [
    "ABIL_LAY_HANDS",
    "ABIL_TURNING",
    "ART_ABUNDANT_STEP",
    "ART_EMPTY_BODY",
    "ART_QUIVERING_PALM",
    "ART_STUNNING_FIST",
    "ART_WHOLENESS_OF_BODY",
    "CAST_POTION",
    "CAST_SCROLL",
    "CAST_SPELL",
    "CAST_STAFF",
    "CAST_STRIKE",
    "CAST_UNDEFINED",
    "CAST_WAND",
    "DEFAULT_STAFF_LVL",
    "DEFAULT_WAND_LVL",
    "MAX_LANGUAGES",
    "MAX_SPELLS",
    "MIN_LANGUAGES",
    "SAVING_FORTITUDE",
    "SAVING_OBJ_BREATH",
    "SAVING_OBJ_COLD",
    "SAVING_OBJ_HEAT",
    "SAVING_OBJ_IMPACT",
    "SAVING_OBJ_SPELL",
    "SAVING_REFLEX",
    "SAVING_WILL",
    "SKILL_LANG_COMMON",
    "SKILL_LANG_DRACONIC",
    "SKILL_LANG_DRUIDIC",
    "SKILL_LANG_DWARVEN",
    "SKILL_LANG_ELVEN",
    "SKILL_LANG_GNOME",
    "SKILL_LANG_HALFLING",
    "SKILL_LANG_ORC",
    "SKILL_WP_UNARMED",
    "SKLEARN_BOOL",
    "SKLEARN_CANT",
    "SKLEARN_CLASS",
    "SKLEARN_CROSSCLASS",
    "SPELL_ACID_BREATH",
    "SPELL_ACID_SPLASH",
    "SPELL_ANIMAL_GROWTH",
    "SPELL_ANIMATE_DEAD",
    "SPELL_BALEFUL_POLYMORPH",
    "SPELL_BANE",
    "SPELL_BESTOW_CURSE",
    "SPELL_BLESS",
    "SPELL_BLINDNESS",
    "SPELL_BULL_STRENGTH",
    "SPELL_BURNING_HANDS",
    "SPELL_CALL_LIGHTNING",
    "SPELL_CHARM",
    "SPELL_CHILL_TOUCH",
    "SPELL_CLOUDKILL",
    "SPELL_COLOR_SPRAY",
    "SPELL_CONE_OF_COLD",
    "SPELL_CONTROL_WEATHER",
    "SPELL_CREATE_FOOD",
    "SPELL_CREATE_WATER",
    "SPELL_CURE_CRITIC",
    "SPELL_CURE_LIGHT",
    "SPELL_DARKVISION",
    "SPELL_DAZE",
    "SPELL_DETECT_ALIGN",
    "SPELL_DETECT_MAGIC",
    "SPELL_DETECT_POISON",
    "SPELL_DG_AFFECT",
    "SPELL_DISPEL_EVIL",
    "SPELL_DISPEL_GOOD",
    "SPELL_DISRUPT_UNDEAD",
    "SPELL_EARTHQUAKE",
    "SPELL_ENCHANT_WEAPON",
    "SPELL_ENERGY_DRAIN",
    "SPELL_FAERIE_FIRE",
    "SPELL_FEAR",
    "SPELL_FIREBALL",
    "SPELL_FIRE_BREATH",
    "SPELL_FIRE_SHIELD",
    "SPELL_FLARE",
    "SPELL_FROST_BREATH",
    "SPELL_GAS_BREATH",
    "SPELL_GROUP_ARMOR",
    "SPELL_GROUP_RECALL",
    "SPELL_HARM",
    "SPELL_HAYASA",
    "SPELL_HEAL",
    "SPELL_HOLD_MONSTER",
    "SPELL_ICE_STORM",
    "SPELL_IDENTIFY",
    "SPELL_INFLICT_CRITIC",
    "SPELL_INFLICT_LIGHT",
    "SPELL_INVISIBLE",
    "SPELL_LESSER_GLOBE_OF_INVUL",
    "SPELL_LIGHTNING_BOLT",
    "SPELL_LIGHTNING_BREATH",
    "SPELL_LOCATE_OBJECT",
    "SPELL_MAGE_ARMOR",
    "SPELL_MAGIC_MISSILE",
    "SPELL_MAJOR_CREATION",
    "SPELL_MASS_HEAL",
    "SPELL_MINOR_CREATION",
    "SPELL_NEUTRALIZE_POISON",
    "SPELL_PARALYZE",
    "SPELL_PASSWALL",
    "SPELL_POISON",
    "SPELL_PORTAL",
    "SPELL_PROT_FROM_EVIL",
    "SPELL_RAY_OF_FROST",
    "SPELL_REMOVE_BLINDNESS",
    "SPELL_REMOVE_CURSE",
    "SPELL_RESERVED_DBC",
    "SPELL_RESISTANCE",
    "SPELL_SANCTUARY",
    "SPELL_SEE_INVIS",
    "SPELL_SENSE_LIFE",
    "SPELL_SENSU",
    "SPELL_SHOCKING_GRASP",
    "SPELL_SHOUT",
    "SPELL_SLEEP",
    "SPELL_STONESKIN",
    "SPELL_SUMMON",
    "SPELL_SUMMON_MONSTER_I",
    "SPELL_SUMMON_MONSTER_II",
    "SPELL_SUMMON_MONSTER_III",
    "SPELL_SUMMON_MONSTER_IV",
    "SPELL_SUMMON_MONSTER_IX",
    "SPELL_SUMMON_MONSTER_V",
    "SPELL_SUMMON_MONSTER_VI",
    "SPELL_SUMMON_MONSTER_VII",
    "SPELL_SUMMON_MONSTER_VIII",
    "SPELL_TELEPORT",
    "SPELL_TYPE_POTION",
    "SPELL_TYPE_SCROLL",
    "SPELL_TYPE_SPELL",
    "SPELL_TYPE_STAFF",
    "SPELL_TYPE_WAND",
    "SPELL_VENTRILOQUATE",
    "SPELL_WATERWALK",
    "SPELL_WORD_OF_RECALL",
    "TYPE_UNDEFINED",
    "component_bits",
    "mag_component",
    "mag_routine",
    "mag_save",
    "routine_bits",
    "save_bits",
    "skill_flag",
    "skill_flag_bits",
    "skill_kind",
    "skill_kind_bits",
    "spell_target",
    "target_bits",
]

DEFAULT_STAFF_LVL: Final = 12
DEFAULT_WAND_LVL: Final = 12
CAST_UNDEFINED: Final = -1
CAST_SPELL: Final = 0
CAST_POTION: Final = 1
CAST_WAND: Final = 2
CAST_STAFF: Final = 3
CAST_SCROLL: Final = 4
CAST_STRIKE: Final = 5
routine_bits: Final = name_table(
    (
        "DAMAGE",
        "AFFECTS",
        "UNAFFECTS",
        "POINTS",
        "ALTER_OBJS",
        "GROUPS",
        "MASSES",
        "AREAS",
        "SUMMONS",
        "CREATIONS",
        "MANUAL",
        "AFFECTSV",
        "ACTION_FREE",
        "ACTION_PARTIAL",
        "ACTION_FULL",
        "NEXTSTRIKE",
        "TOUCH_MELEE",
        "TOUCH_RANGED",
    )
)


class mag_routine(flag_family):
    damage = 0
    affects = 1
    unaffects = 2
    points = 3
    alter_objs = 4
    groups = 5
    masses = 6
    areas = 7
    summons = 8
    creations = 9
    manual = 10
    affectsv = 11
    action_free = 12
    action_partial = 13
    action_full = 14
    nextstrike = 15
    touch_melee = 16
    touch_ranged = 17
    count_ = 18


save_bits: Final = name_table(
    (
        "FORT",
        "REFLEX",
        "WILL",
        "HALF",
        "NONE",
        "PARTIAL",
    )
)


class mag_save(flag_family):
    fort = 0
    reflex = 1
    will = 2
    half = 3
    none = 4
    partial = 5
    count_ = 6


component_bits: Final = name_table(
    (
        "DIVINE_FOCUS",
        "EXP_COST",
        "FOCUS",
        "MATERIAL",
        "SOMATIC",
        "VERBAL",
    )
)


class mag_component(flag_family):
    divine_focus = 0
    exp_cost = 1
    focus = 2
    material = 3
    somatic = 4
    verbal = 5
    count_ = 6


TYPE_UNDEFINED: Final = -1
SPELL_RESERVED_DBC: Final = 0
SPELL_MAGE_ARMOR: Final = 1
SPELL_TELEPORT: Final = 2
SPELL_BLESS: Final = 3
SPELL_BLINDNESS: Final = 4
SPELL_BURNING_HANDS: Final = 5
SPELL_CALL_LIGHTNING: Final = 6
SPELL_CHARM: Final = 7
SPELL_CHILL_TOUCH: Final = 8
SPELL_COLOR_SPRAY: Final = 10
SPELL_CONTROL_WEATHER: Final = 11
SPELL_CREATE_FOOD: Final = 12
SPELL_CREATE_WATER: Final = 13
SPELL_REMOVE_BLINDNESS: Final = 14
SPELL_CURE_CRITIC: Final = 15
SPELL_CURE_LIGHT: Final = 16
SPELL_BANE: Final = 17
SPELL_DETECT_ALIGN: Final = 18
SPELL_SEE_INVIS: Final = 19
SPELL_DETECT_MAGIC: Final = 20
SPELL_DETECT_POISON: Final = 21
SPELL_DISPEL_EVIL: Final = 22
SPELL_EARTHQUAKE: Final = 23
SPELL_ENCHANT_WEAPON: Final = 24
SPELL_ENERGY_DRAIN: Final = 25
SPELL_FIREBALL: Final = 26
SPELL_HARM: Final = 27
SPELL_HEAL: Final = 28
SPELL_INVISIBLE: Final = 29
SPELL_LIGHTNING_BOLT: Final = 30
SPELL_LOCATE_OBJECT: Final = 31
SPELL_MAGIC_MISSILE: Final = 32
SPELL_POISON: Final = 33
SPELL_PROT_FROM_EVIL: Final = 34
SPELL_REMOVE_CURSE: Final = 35
SPELL_SANCTUARY: Final = 36
SPELL_SHOCKING_GRASP: Final = 37
SPELL_SLEEP: Final = 38
SPELL_BULL_STRENGTH: Final = 39
SPELL_SUMMON: Final = 40
SPELL_VENTRILOQUATE: Final = 41
SPELL_WORD_OF_RECALL: Final = 42
SPELL_NEUTRALIZE_POISON: Final = 43
SPELL_SENSE_LIFE: Final = 44
SPELL_ANIMATE_DEAD: Final = 45
SPELL_DISPEL_GOOD: Final = 46
SPELL_GROUP_ARMOR: Final = 47
SPELL_MASS_HEAL: Final = 48
SPELL_GROUP_RECALL: Final = 49
SPELL_DARKVISION: Final = 50
SPELL_WATERWALK: Final = 51
SPELL_PORTAL: Final = 52
SPELL_PARALYZE: Final = 53
SPELL_INFLICT_LIGHT: Final = 54
SPELL_INFLICT_CRITIC: Final = 55
SPELL_IDENTIFY: Final = 56
SPELL_FAERIE_FIRE: Final = 57
ABIL_TURNING: Final = 58
ABIL_LAY_HANDS: Final = 59
SPELL_RESISTANCE: Final = 60
SPELL_ACID_SPLASH: Final = 61
SPELL_DAZE: Final = 62
SPELL_FLARE: Final = 63
SPELL_RAY_OF_FROST: Final = 64
SPELL_DISRUPT_UNDEAD: Final = 65
SPELL_LESSER_GLOBE_OF_INVUL: Final = 66
SPELL_STONESKIN: Final = 67
SPELL_MINOR_CREATION: Final = 68
SPELL_SUMMON_MONSTER_I: Final = 69
SPELL_SUMMON_MONSTER_II: Final = 70
SPELL_SUMMON_MONSTER_III: Final = 71
SPELL_SUMMON_MONSTER_IV: Final = 72
SPELL_SUMMON_MONSTER_V: Final = 73
SPELL_SUMMON_MONSTER_VI: Final = 74
SPELL_SUMMON_MONSTER_VII: Final = 75
SPELL_SUMMON_MONSTER_VIII: Final = 76
SPELL_SUMMON_MONSTER_IX: Final = 77
SPELL_FIRE_SHIELD: Final = 78
SPELL_ICE_STORM: Final = 79
SPELL_SHOUT: Final = 80
SPELL_FEAR: Final = 81
SPELL_CLOUDKILL: Final = 82
SPELL_MAJOR_CREATION: Final = 83
SPELL_HOLD_MONSTER: Final = 84
SPELL_CONE_OF_COLD: Final = 85
SPELL_ANIMAL_GROWTH: Final = 86
SPELL_BALEFUL_POLYMORPH: Final = 87
SPELL_PASSWALL: Final = 88
SPELL_BESTOW_CURSE: Final = 89
SPELL_SENSU: Final = 90
SPELL_HAYASA: Final = 91
SKILL_LANG_COMMON: Final = 141
MIN_LANGUAGES: Final = 141
SKILL_LANG_ELVEN: Final = 142
SKILL_LANG_GNOME: Final = 143
SKILL_LANG_DWARVEN: Final = 144
SKILL_LANG_HALFLING: Final = 145
SKILL_LANG_ORC: Final = 146
SKILL_LANG_DRUIDIC: Final = 147
SKILL_LANG_DRACONIC: Final = 148
MAX_LANGUAGES: Final = 148
SKILL_WP_UNARMED: Final = 179
SPELL_FIRE_BREATH: Final = 202
SPELL_GAS_BREATH: Final = 203
SPELL_FROST_BREATH: Final = 204
SPELL_ACID_BREATH: Final = 205
SPELL_LIGHTNING_BREATH: Final = 206
MAX_SPELLS: Final = 90
SPELL_DG_AFFECT: Final = 298
ART_STUNNING_FIST: Final = 1000
ART_WHOLENESS_OF_BODY: Final = 1001
ART_ABUNDANT_STEP: Final = 1002
ART_QUIVERING_PALM: Final = 1003
ART_EMPTY_BODY: Final = 1004
SAVING_FORTITUDE: Final = 0
SAVING_REFLEX: Final = 1
SAVING_WILL: Final = 2
SAVING_OBJ_IMPACT: Final = 0
SAVING_OBJ_HEAT: Final = 1
SAVING_OBJ_COLD: Final = 2
SAVING_OBJ_BREATH: Final = 3
SAVING_OBJ_SPELL: Final = 4
target_bits: Final = name_table(
    (
        "IGNORE",
        "CHAR_ROOM",
        "CHAR_WORLD",
        "FIGHT_SELF",
        "FIGHT_VICT",
        "SELF_ONLY",
        "NOT_SELF",
        "OBJ_INV",
        "OBJ_ROOM",
        "OBJ_WORLD",
        "OBJ_EQUIP",
    )
)


class spell_target(flag_family):
    ignore = 0
    char_room = 1
    char_world = 2
    fight_self = 3
    fight_vict = 4
    self_only = 5
    not_self = 6
    obj_inv = 7
    obj_room = 8
    obj_world = 9
    obj_equip = 10
    count_ = 11


skill_kind_bits: Final = name_table(
    (
        "SPELL",
        "SKILL",
        "LANG",
        "WEAPON",
        "ART",
    )
)


class skill_kind(flag_family):
    spell = 0
    skill = 1
    lang = 2
    weapon = 3
    art = 4
    count_ = 5


skill_flag_bits: Final = name_table(
    (
        "NEEDTRAIN",
        "STRMOD",
        "DEXMOD",
        "CONMOD",
        "INTMOD",
        "WISMOD",
        "CHAMOD",
        "ARMORBAD",
        "ARMORALL",
        "TIER1",
        "TIER2",
        "TIER3",
        "TIER4",
        "TIER5",
    )
)


class skill_flag(flag_family):
    needtrain = 0
    strmod = 1
    dexmod = 2
    conmod = 3
    intmod = 4
    wismod = 5
    chamod = 6
    armorbad = 7
    armorall = 8
    tier1 = 9
    tier2 = 10
    tier3 = 11
    tier4 = 12
    tier5 = 13
    count_ = 14


SKLEARN_CANT: Final = 0
SKLEARN_CROSSCLASS: Final = 1
SKLEARN_CLASS: Final = 2
SKLEARN_BOOL: Final = 3
SPELL_TYPE_SPELL: Final = 0
SPELL_TYPE_POTION: Final = 1
SPELL_TYPE_WAND: Final = 2
SPELL_TYPE_STAFF: Final = 3
SPELL_TYPE_SCROLL: Final = 4
flag_traits(mag_routine, routine_bits)
flag_traits(mag_save, save_bits)
flag_traits(mag_component, component_bits)
flag_traits(spell_target, target_bits)
flag_traits(skill_kind, skill_kind_bits)
flag_traits(skill_flag, skill_flag_bits)

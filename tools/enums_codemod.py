#!/usr/bin/env python3
"""One-off (PYTHON_PORT.md §8.11): moves the code from a family's constants and tables to its GameEnum class.

usage: enums_codemod.py direction|position|sex|size|adminlevel|sector|itemtype|wearslot|apply|
           material|liquid|weapontype|assemblytype|wieldease|eyecolor|hairlength|haircolor|
           hairstyle|skincolor|auracolor|feature|bonus|condition|preference|song|deathtype|fishstate|attacktype   (run from py/; what's left is pyright's and a hand pass's)

Renames each constant to its member, and drops the tables: `dirs[x]` is `x.label`, `rev_dir[x]` `x.reverse()`,
`range(NUM_OF_DIRS)` `Direction`. Imports are fixed by rewriting the from-imports of dbat.consts."""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

SRC = [Path("src/dbat"), Path("tests")]
DIRECTIONS = ["NORTH", "EAST", "SOUTH", "WEST", "UP", "DOWN"]
DIRECTIONS += ["NORTHWEST", "NORTHEAST", "SOUTHEAST", "SOUTHWEST"]
FAMILIES: dict[str, dict[str, object]] = {
    "direction": {
        "class": "Direction",
        "members": {
            **{n: n for n in DIRECTIONS},
            "INDIR": "INSIDE",
            "OUTDIR": "OUTSIDE",
        },
        "tables": {"dirs": ".label", "abbr_dirs": ".abbr", "rev_dir": ".reverse()"},
        "count": "NUM_OF_DIRS",
        "drop": ["NUM_OF_DIRS", "dirs", "abbr_dirs", "rev_dir"],
        "exits": True,
        "params": {"dir_", "door", "direction", "curr_dir"},
    },
    "position": {
        "class": "Position",
        "members": {
            "POS_DEAD": "DEAD",
            "POS_MORTALLYW": "MORTALLY_WOUNDED",
            "POS_INCAP": "INCAPACITATED",
            "POS_STUNNED": "STUNNED",
            "POS_SLEEPING": "SLEEPING",
            "POS_RESTING": "RESTING",
            "POS_SITTING": "SITTING",
            "POS_FIGHTING": "FIGHTING",
            "POS_STANDING": "STANDING",
        },
        "tables": {"position_types": ".label"},
        "count": "NUM_POSITIONS",
    },
    "sex": {
        "class": "Sex",
        "members": {
            "SEX_NEUTRAL": "NEUTRAL",
            "SEX_MALE": "MALE",
            "SEX_FEMALE": "FEMALE",
        },
        "tables": {"genders": ".label"},
        "count": "NUM_SEX",
    },
    "size": {
        "class": "Size",
        "members": {
            "SIZE_FINE": "FINE",
            "SIZE_DIMINUTIVE": "DIMINUTIVE",
            "SIZE_TINY": "TINY",
            "SIZE_SMALL": "SMALL",
            "SIZE_MEDIUM": "MEDIUM",
            "SIZE_LARGE": "LARGE",
            "SIZE_HUGE": "HUGE",
            "SIZE_GARGANTUAN": "GARGANTUAN",
            "SIZE_COLOSSAL": "COLOSSAL",
        },
        "tables": {"size_names": ".label"},
        "count": "NUM_SIZES",
    },
    "adminlevel": {
        "class": "AdminLevel",
        "members": {
            "ADMLVL_NONE": "MORTAL",
            "ADMLVL_IMMORT": "IMMORTAL",
            "ADMLVL_BUILDER": "BUILDER",
            "ADMLVL_GOD": "GOD",
            "ADMLVL_VICE": "VICE_ADMIN",
            "ADMLVL_GRGOD": "GREATER_GOD",
            "ADMLVL_IMPL": "IMPLEMENTOR",
            "ADMLVL_FREEZE": "GREATER_GOD",
        },
        "tables": {"admin_level_names": ".label"},
        "count": "NUM_ADMLVLS",
    },
    "sector": {
        "class": "Sector",
        "members": {
            "SECT_INSIDE": "INSIDE",
            "SECT_CITY": "CITY",
            "SECT_FIELD": "FIELD",
            "SECT_FOREST": "FOREST",
            "SECT_HILLS": "HILLS",
            "SECT_MOUNTAIN": "MOUNTAIN",
            "SECT_WATER_SWIM": "SHALLOWS",
            "SECT_WATER_NOSWIM": "WATER",
            "SECT_FLYING": "FLYING",
            "SECT_UNDERWATER": "UNDERWATER",
            "SECT_SHOP": "SHOP",
            "SECT_IMPORTANT": "IMPORTANT",
            "SECT_DESERT": "DESERT",
            "SECT_SPACE": "SPACE",
            "SECT_LAVA": "LAVA",
        },
        "tables": {"sector_types": ".label"},
        "count": "NUM_ROOM_SECTORS",
    },
    "itemtype": {
        "class": "ItemType",
        "members": {
            "ITEM_LIGHT": "LIGHT",
            "ITEM_SCROLL": "SCROLL",
            "ITEM_WAND": "WAND",
            "ITEM_STAFF": "STAFF",
            "ITEM_WEAPON": "WEAPON",
            "ITEM_FIREWEAPON": "FIRE_WEAPON",
            "ITEM_CAMPFIRE": "CAMPFIRE",
            "ITEM_TREASURE": "TREASURE",
            "ITEM_ARMOR": "ARMOR",
            "ITEM_POTION": "SENSU",
            "ITEM_WORN": "WORN",
            "ITEM_OTHER": "OTHER",
            "ITEM_TRASH": "TRASH",
            "ITEM_TRAP": "TRAP",
            "ITEM_CONTAINER": "CONTAINER",
            "ITEM_NOTE": "NOTE",
            "ITEM_DRINKCON": "DRINK_CONTAINER",
            "ITEM_KEY": "KEY",
            "ITEM_FOOD": "FOOD",
            "ITEM_MONEY": "MONEY",
            "ITEM_PEN": "PEN",
            "ITEM_BOAT": "BOAT",
            "ITEM_FOUNTAIN": "FOUNTAIN",
            "ITEM_VEHICLE": "VEHICLE",
            "ITEM_HATCH": "HATCH",
            "ITEM_WINDOW": "WINDOW",
            "ITEM_CONTROL": "CONTROL",
            "ITEM_PORTAL": "PORTAL",
            "ITEM_SPELLBOOK": "SPELLBOOK",
            "ITEM_BOARD": "BOARD",
            "ITEM_CHAIR": "CHAIR",
            "ITEM_BED": "BED",
            "ITEM_YUM": "YUM",
            "ITEM_PLANT": "PLANT",
            "ITEM_FISHPOLE": "FISHING_POLE",
            "ITEM_FISHBAIT": "FISH_BAIT",
        },
        "tables": {"item_types": ".label"},
        "count": "NUM_ITEM_TYPES",
    },
    "wearslot": {
        "class": "WearSlot",
        "members": {
            "WEAR_UNUSED0": "LIGHT",
            "WEAR_FINGER_R": "FINGER_RIGHT",
            "WEAR_FINGER_L": "FINGER_LEFT",
            "WEAR_NECK_1": "NECK_1",
            "WEAR_NECK_2": "NECK_2",
            "WEAR_BODY": "BODY",
            "WEAR_HEAD": "HEAD",
            "WEAR_LEGS": "LEGS",
            "WEAR_FEET": "FEET",
            "WEAR_HANDS": "HANDS",
            "WEAR_ARMS": "ARMS",
            "WEAR_UNUSED1": "SHIELD",
            "WEAR_ABOUT": "ABOUT",
            "WEAR_WAIST": "WAIST",
            "WEAR_WRIST_R": "WRIST_RIGHT",
            "WEAR_WRIST_L": "WRIST_LEFT",
            "WEAR_WIELD1": "WIELD",
            "WEAR_WIELD2": "OFFHAND",
            "WEAR_BACKPACK": "BACKPACK",
            "WEAR_EAR_R": "EAR_RIGHT",
            "WEAR_EAR_L": "EAR_LEFT",
            "WEAR_SH": "SHOULDERS",
            "WEAR_EYE": "EYE",
        },
        "tables": {"wear_where": ".shown"},
        "count": "NUM_WEARS",
    },
    "apply": {
        "class": "Apply",
        "members": {
            "APPLY_NONE": "NONE",
            "APPLY_STR": "STRENGTH",
            "APPLY_DEX": "AGILITY",
            "APPLY_INT": "INTELLIGENCE",
            "APPLY_WIS": "WISDOM",
            "APPLY_CON": "CONSTITUTION",
            "APPLY_CHA": "SPEED",
            "APPLY_CLASS": "CLASS",
            "APPLY_LEVEL": "LEVEL",
            "APPLY_AGE": "AGE",
            "APPLY_CHAR_WEIGHT": "CHAR_WEIGHT",
            "APPLY_CHAR_HEIGHT": "CHAR_HEIGHT",
            "APPLY_MANA": "MAX_KI",
            "APPLY_HIT": "MAX_POWERLEVEL",
            "APPLY_MOVE": "MAX_STAMINA",
            "APPLY_GOLD": "GOLD",
            "APPLY_EXP": "EXP",
            "APPLY_AC": "ARMOR",
            "APPLY_ACCURACY": "FISHING",
            "APPLY_DAMAGE": "DAMAGE",
            "APPLY_REGEN": "REGENERATION",
            "APPLY_TRAIN": "AUTO_TRAIN",
            "APPLY_LIFEMAX": "LIFEFORCE",
            "APPLY_UNUSED3": "UNUSED3",
            "APPLY_UNUSED4": "UNUSED4",
            "APPLY_RACE": "RACE",
            "APPLY_TURN_LEVEL": "TURN_LEVEL",
            "APPLY_SPELL_LVL_0": "SPELL_LVL_0",
            "APPLY_SPELL_LVL_1": "SPELL_LVL_1",
            "APPLY_SPELL_LVL_2": "SPELL_LVL_2",
            "APPLY_SPELL_LVL_3": "SPELL_LVL_3",
            "APPLY_SPELL_LVL_4": "SPELL_LVL_4",
            "APPLY_SPELL_LVL_5": "SPELL_LVL_5",
            "APPLY_SPELL_LVL_6": "SPELL_LVL_6",
            "APPLY_SPELL_LVL_7": "SPELL_LVL_7",
            "APPLY_SPELL_LVL_8": "SPELL_LVL_8",
            "APPLY_SPELL_LVL_9": "SPELL_LVL_9",
            "APPLY_KI": "KI",
            "APPLY_FORTITUDE": "FORTITUDE",
            "APPLY_REFLEX": "REFLEX",
            "APPLY_WILL": "WILL",
            "APPLY_SKILL": "SKILL",
            "APPLY_FEAT": "FEAT",
            "APPLY_ALLSAVES": "ALL_SAVES",
            "APPLY_RESISTANCE": "RESISTANCE",
            "APPLY_ALL_STATS": "ALL_STATS",
        },
        "tables": {"apply_types": ".label"},
        "count": "NUM_APPLIES",
    },
    "material": {
        "class": "Material",
        "members": {
            "MATERIAL_BONE": "BONE",
            "MATERIAL_CERAMIC": "CERAMIC",
            "MATERIAL_COPPER": "COPPER",
            "MATERIAL_DIAMOND": "DIAMOND",
            "MATERIAL_GOLD": "GOLD",
            "MATERIAL_IRON": "IRON",
            "MATERIAL_LEATHER": "LEATHER",
            "MATERIAL_MITHRIL": "MITHRIL",
            "MATERIAL_OBSIDIAN": "OBSIDIAN",
            "MATERIAL_STEEL": "STEEL",
            "MATERIAL_STONE": "STONE",
            "MATERIAL_SILVER": "SILVER",
            "MATERIAL_WOOD": "WOOD",
            "MATERIAL_GLASS": "GLASS",
            "MATERIAL_ORGANIC": "ORGANIC",
            "MATERIAL_CURRENCY": "CURRENCY",
            "MATERIAL_PAPER": "PAPER",
            "MATERIAL_COTTON": "COTTON",
            "MATERIAL_SATIN": "SATIN",
            "MATERIAL_SILK": "SILK",
            "MATERIAL_BURLAP": "BURLAP",
            "MATERIAL_VELVET": "VELVET",
            "MATERIAL_PLATINUM": "PLATINUM",
            "MATERIAL_ADAMANTINE": "ADAMANTINE",
            "MATERIAL_WOOL": "WOOL",
            "MATERIAL_ONYX": "ONYX",
            "MATERIAL_IVORY": "IVORY",
            "MATERIAL_BRASS": "BRASS",
            "MATERIAL_MARBLE": "MARBLE",
            "MATERIAL_BRONZE": "BRONZE",
            "MATERIAL_KACHIN": "KACHIN",
            "MATERIAL_RUBY": "RUBY",
            "MATERIAL_SAPPHIRE": "SAPPHIRE",
            "MATERIAL_EMERALD": "EMERALD",
            "MATERIAL_GEMSTONE": "GEMSTONE",
            "MATERIAL_GRANITE": "GRANITE",
            "MATERIAL_ENERGY": "ENERGY",
            "MATERIAL_HEMP": "HEMP",
            "MATERIAL_CRYSTAL": "CRYSTAL",
            "MATERIAL_EARTH": "EARTH",
            "MATERIAL_LIQUID": "LIQUID",
            "MATERIAL_CLOTH": "CLOTH",
            "MATERIAL_METAL": "METAL",
            "MATERIAL_WAX": "WAX",
            "MATERIAL_OTHER": "OTHER",
            "MATERIAL_FOOD": "FOOD",
            "MATERIAL_OIL": "OIL",
        },
        "tables": {"material_names": "Material.label_of({})"},
        "count": "NUM_MATERIALS",
    },
    "liquid": {
        "class": "Liquid",
        "members": {
            "LIQ_WATER": "WATER",
            "LIQ_BEER": "BEER",
            "LIQ_WINE": "WINE",
            "LIQ_ALE": "ALE",
            "LIQ_DARKALE": "DARK_ALE",
            "LIQ_WHISKY": "WHISKY",
            "LIQ_LEMONADE": "LEMONADE",
            "LIQ_FIREBRT": "FIREBREATHER",
            "LIQ_LOCALSPC": "LOCAL_SPECIALITY",
            "LIQ_SLIME": "JUICE",
            "LIQ_MILK": "MILK",
            "LIQ_TEA": "TEA",
            "LIQ_COFFE": "COFFEE",
            "LIQ_BLOOD": "BLOOD",
            "LIQ_SALTWATER": "SALT_WATER",
            "LIQ_CLEARWATER": "CLEAR_WATER",
        },
        "tables": {"drinks": "Liquid.label_of({})"},
        "count": "NUM_LIQ_TYPES",
    },
    "weapontype": {
        "class": "WeaponType",
        "members": {
            "WEAPON_TYPE_UNDEFINED": "UNDEFINED",
            "WEAPON_TYPE_UNARMED": "UNARMED",
            "WEAPON_TYPE_DAGGER": "DAGGER",
            "WEAPON_TYPE_MACE": "MACE",
            "WEAPON_TYPE_SICKLE": "SICKLE",
            "WEAPON_TYPE_SPEAR": "SPEAR",
            "WEAPON_TYPE_STAFF": "STAFF",
            "WEAPON_TYPE_CROSSBOW": "CROSSBOW",
            "WEAPON_TYPE_LONGBOW": "LONGBOW",
            "WEAPON_TYPE_SHORTBOW": "SHORTBOW",
            "WEAPON_TYPE_SLING": "SLING",
            "WEAPON_TYPE_THROWN": "THROWN",
            "WEAPON_TYPE_HAMMER": "HAMMER",
            "WEAPON_TYPE_LANCE": "LANCE",
            "WEAPON_TYPE_FLAIL": "FLAIL",
            "WEAPON_TYPE_LONGSWORD": "LONGSWORD",
            "WEAPON_TYPE_SHORTSWORD": "SHORTSWORD",
            "WEAPON_TYPE_GREATSWORD": "GREATSWORD",
            "WEAPON_TYPE_RAPIER": "RAPIER",
            "WEAPON_TYPE_SCIMITAR": "SCIMITAR",
            "WEAPON_TYPE_POLEARM": "POLEARM",
            "WEAPON_TYPE_CLUB": "CLUB",
            "WEAPON_TYPE_BASTARD_SWORD": "BASTARD_SWORD",
            "WEAPON_TYPE_MONK_WEAPON": "MONK_WEAPON",
            "WEAPON_TYPE_DOUBLE_WEAPON": "DOUBLE_WEAPON",
            "WEAPON_TYPE_AXE": "AXE",
            "WEAPON_TYPE_WHIP": "WHIP",
        },
        "tables": {"weapon_type": "WeaponType.label_of({})"},
        "count": "MAX_WEAPON_TYPES",
    },
    "assemblytype": {
        "class": "AssemblyType",
        "members": {
            "ASSM_MAKE": "MAKE",
            "ASSM_BAKE": "BAKE",
            "ASSM_BREW": "BREW",
            "ASSM_ASSEMBLE": "ASSEMBLE",
            "ASSM_CRAFT": "CRAFT",
            "ASSM_FLETCH": "FLETCH",
            "ASSM_KNIT": "KNIT",
            "ASSM_MIX": "MIX",
            "ASSM_THATCH": "THATCH",
            "ASSM_WEAVE": "WEAVE",
            "ASSM_FORGE": "FORGE",
        },
        "tables": {"AssemblyTypes": ".label"},
        "count": "MAX_ASSM",
    },
    "wieldease": {
        "class": "WieldEase",
        "members": {
            "WIELD_NONE": "NONE",
            "WIELD_LIGHT": "LIGHT",
            "WIELD_ONEHAND": "ONEHAND",
            "WIELD_TWOHAND": "TWOHAND",
        },
        "tables": {"wield_names": ".label"},
        "count": "NUM_WIELD_NAMES",
    },
    "eyecolor": {
        "class": "EyeColor",
        "members": {
            "EYE_BLUE": "BLUE",
            "EYE_BLACK": "BLACK",
            "EYE_GREEN": "GREEN",
            "EYE_BROWN": "BROWN",
            "EYE_RED": "RED",
            "EYE_AQUA": "AQUA",
            "EYE_PINK": "PINK",
            "EYE_PURPLE": "PURPLE",
            "EYE_CRIMSON": "CRIMSON",
            "EYE_GOLD": "GOLD",
            "EYE_AMBER": "AMBER",
            "EYE_EMERALD": "EMERALD",
        },
        "tables": {"eye_types": ".label"},
        "count": "NUM_EYECOLOR",
    },
    "hairlength": {
        "class": "HairLength",
        "members": {
            "HAIRL_BALD": "BALD",
            "HAIRL_SHORT": "SHORT",
            "HAIRL_MEDIUM": "MEDIUM",
            "HAIRL_LONG": "LONG",
            "HAIRL_RLONG": "REALLY_LONG",
        },
        "tables": {"hairl_types": ".label", "FHA_types": ".feature"},
        "count": "NUM_HAIRLENGTH",
    },
    "haircolor": {
        "class": "HairColor",
        "members": {
            "HAIRC_NONE": "NONE",
            "HAIRC_BLACK": "BLACK",
            "HAIRC_BROWN": "BROWN",
            "HAIRC_BLONDE": "BLONDE",
            "HAIRC_GREY": "GREY",
            "HAIRC_RED": "RED",
            "HAIRC_ORANGE": "ORANGE",
            "HAIRC_GREEN": "GREEN",
            "HAIRC_BLUE": "BLUE",
            "HAIRC_PINK": "PINK",
            "HAIRC_PURPLE": "PURPLE",
            "HAIRC_SILVER": "SILVER",
            "HAIRC_CRIMSON": "CRIMSON",
            "HAIRC_WHITE": "WHITE",
        },
        "tables": {"hairc_types": ".label"},
        "count": "NUM_HAIRCOLOR",
    },
    "hairstyle": {
        "class": "HairStyle",
        "members": {
            "HAIRS_NONE": "NONE",
            "HAIRS_PLAIN": "PLAIN",
            "HAIRS_MOHAWK": "MOHAWK",
            "HAIRS_SPIKY": "SPIKY",
            "HAIRS_CURLY": "CURLY",
            "HAIRS_UNEVEN": "UNEVEN",
            "HAIRS_PONYTAIL": "PONYTAIL",
            "HAIRS_AFRO": "AFRO",
            "HAIRS_FADE": "FADE",
            "HAIRS_CREW": "CREW_CUT",
            "HAIRS_FEATHERED": "FEATHERED",
            "HAIRS_DRED": "DREADLOCKS",
        },
        "tables": {"hairs_types": ".label"},
        "count": "NUM_HAIRSTYLE",
    },
    "skincolor": {
        "class": "SkinColor",
        "members": {
            "SKIN_WHITE": "WHITE",
            "SKIN_BLACK": "BLACK",
            "SKIN_GREEN": "GREEN",
            "SKIN_ORANGE": "ORANGE",
            "SKIN_YELLOW": "YELLOW",
            "SKIN_RED": "RED",
            "SKIN_GREY": "GREY",
            "SKIN_BLUE": "BLUE",
            "SKIN_AQUA": "AQUA",
            "SKIN_PINK": "PINK",
            "SKIN_PURPLE": "PURPLE",
            "SKIN_TAN": "TAN",
        },
        "tables": {"skin_types": ".label"},
        "count": "NUM_SKINCOLOR",
    },
    "auracolor": {
        "class": "AuraColor",
        "members": {
            "AURA_WHITE": "WHITE",
            "AURA_BLUE": "BLUE",
            "AURA_RED": "RED",
            "AURA_GREEN": "GREEN",
            "AURA_PINK": "PINK",
            "AURA_PURPLE": "PURPLE",
            "AURA_YELLOW": "YELLOW",
            "AURA_BLACK": "BLACK",
            "AURA_ORANGE": "ORANGE",
        },
        "tables": {"aura_types": ".label"},
        "count": "NUM_AURACOLOR",
    },
    "feature": {
        "class": "DistinguishingFeature",
        "members": {
            "DISTFEA_EYE": "EYE",
            "DISTFEA_HAIR": "HAIR",
            "DISTFEA_SKIN": "SKIN",
            "DISTFEA_HEIGHT": "HEIGHT",
            "DISTFEA_WEIGHT": "WEIGHT",
        },
        "tables": {},
        "count": "NUM_DISTINGUISHINGFEATURE",
    },
    "bonus": {
        "class": "BonusTrait",
        "members": {
            "BONUS_THRIFTY": "THRIFTY",
            "BONUS_PRODIGY": "PRODIGY",
            "BONUS_QUICK_STUDY": "QUICK_STUDY",
            "BONUS_DIEHARD": "DIEHARD",
            "BONUS_BRAWLER": "BRAWLER",
            "BONUS_DESTROYER": "DESTROYER",
            "BONUS_HARDWORKER": "HARD_WORKER",
            "BONUS_HEALER": "HEALER",
            "BONUS_LOYAL": "LOYAL",
            "BONUS_BRAWNY": "BRAWNY",
            "BONUS_SCHOLARLY": "SCHOLARLY",
            "BONUS_SAGE": "SAGE",
            "BONUS_AGILE": "AGILE",
            "BONUS_QUICK": "QUICK",
            "BONUS_STURDY": "STURDY",
            "BONUS_THICKSKIN": "THICK_SKIN",
            "BONUS_RECIPE": "RECIPE",
            "BONUS_FIREPROOF": "FIREPROOF",
            "BONUS_POWERHIT": "POWER_HIT",
            "BONUS_HEALTHY": "HEALTHY",
            "BONUS_INSOMNIAC": "INSOMNIAC",
            "BONUS_EVASIVE": "EVASIVE",
            "BONUS_WALL": "WALL",
            "BONUS_ACCURATE": "ACCURATE",
            "BONUS_LEECH": "LEECH",
            "BONUS_GMEMORY": "GOOD_MEMORY",
            "BONUS_SOFT": "SOFT",
            "BONUS_LATE": "LATE",
            "BONUS_IMPULSE": "IMPULSE",
            "BONUS_SICKLY": "SICKLY",
            "BONUS_PUNCHINGBAG": "PUNCHING_BAG",
            "BONUS_PUSHOVER": "PUSHOVER",
            "BONUS_POORDEPTH": "POOR_DEPTH",
            "BONUS_THINSKIN": "THIN_SKIN",
            "BONUS_FIREPRONE": "FIRE_PRONE",
            "BONUS_INTOLERANT": "INTOLERANT",
            "BONUS_COWARD": "COWARD",
            "BONUS_ARROGANT": "ARROGANT",
            "BONUS_UNFOCUSED": "UNFOCUSED",
            "BONUS_SLACKER": "SLACKER",
            "BONUS_SLOW_LEARNER": "SLOW_LEARNER",
            "BONUS_MASOCHISTIC": "MASOCHISTIC",
            "BONUS_MUTE": "MUTE",
            "BONUS_WIMP": "WIMP",
            "BONUS_DULL": "DULL",
            "BONUS_FOOLISH": "FOOLISH",
            "BONUS_CLUMSY": "CLUMSY",
            "BONUS_SLOW": "SLOW",
            "BONUS_FRAIL": "FRAIL",
            "BONUS_SADISTIC": "SADISTIC",
            "BONUS_LONER": "LONER",
            "BONUS_BMEMORY": "BAD_MEMORY",
        },
        "tables": {},
        "count": "MAX_BONUSES",
    },
    "condition": {
        "class": "Condition",
        "members": {
            "DRUNK": "DRUNK",
            "HUNGER": "HUNGER",
            "THIRST": "THIRST",
        },
        "tables": {},
        "count": "NUM_CONDITIONS",
    },
    "preference": {
        "class": "FightPreference",
        "members": {
            "PREFERENCE_THROWING": "THROWING",
            "PREFERENCE_H2H": "HAND_TO_HAND",
            "PREFERENCE_KI": "KI",
            "PREFERENCE_WEAPON": "WEAPON",
        },
        "tables": {},
        "count": "NUM_FIGHTPREFERENCE",
    },
    "song": {
        "class": "Song",
        "members": {
            "SONG_SAFETY": "SAFETY",
            "SONG_SHIELDING": "SHIELDING",
            "SONG_SHADOW_STITCH": "SHADOW_STITCH",
            "SONG_TELEPORT_EARTH": "TELEPORT_EARTH",
            "SONG_TELEPORT_KONACK": "TELEPORT_KONACK",
            "SONG_TELEPORT_ARLIA": "TELEPORT_ARLIA",
            "SONG_TELEPORT_NAMEK": "TELEPORT_NAMEK",
            "SONG_TELEPORT_VEGETA": "TELEPORT_VEGETA",
            "SONG_TELEPORT_FRIGID": "TELEPORT_FRIGID",
            "SONG_TELEPORT_AETHER": "TELEPORT_AETHER",
            "SONG_TELEPORT_KANASSA": "TELEPORT_KANASSA",
        },
        "tables": {"song_types": ".label"},
        "count": "NUM_SONG_NAMES",
    },
    "deathtype": {
        "class": "DeathType",
        "members": {
            "DTYPE_NORMAL": "NORMAL",
            "DTYPE_HEAD": "HEAD",
            "DTYPE_HALF": "HALF",
            "DTYPE_VAPOR": "VAPOR",
            "DTYPE_PULP": "PULP",
        },
        "tables": {},
        "count": "NUM_DEATHTYPE",
    },
    "fishstate": {
        "class": "FishState",
        "members": {
            "FISH_NOFISH": "NONE",
            "FISH_BITE": "BITE",
            "FISH_HOOKED": "HOOKED",
            "FISH_REELING": "REELING",
        },
        "tables": {},
        "count": "NUM_FISHSTATE",
    },
    "attacktype": {
        "class": "AttackType",
        "members": {
            "TYPE_HIT": "HIT",
            "TYPE_STING": "STING",
            "TYPE_WHIP": "WHIP",
            "TYPE_SLASH": "SLASH",
            "TYPE_BITE": "BITE",
            "TYPE_BLUDGEON": "BLUDGEON",
            "TYPE_CRUSH": "CRUSH",
            "TYPE_POUND": "POUND",
            "TYPE_CLAW": "CLAW",
            "TYPE_MAUL": "MAUL",
            "TYPE_THRASH": "THRASH",
            "TYPE_PIERCE": "PIERCE",
            "TYPE_BLAST": "BLAST",
            "TYPE_PUNCH": "PUNCH",
            "TYPE_STAB": "STAB",
            "TYPE_SUFFERING": "SUFFERING",
        },
        "tables": {},
        "count": "NUM_ATTACK_TYPES",
    },
}


def _table(n: ast.AST) -> ast.AST:
    """The table of `table` or `table.names`."""
    return n.value if isinstance(n, ast.Attribute) and n.attr == "names" else n


def convert(path: Path, fam: dict[str, object]) -> bool:
    text = path.read_text()
    cls: str = fam["class"]  # type: ignore[assignment]
    members: dict[str, str] = fam["members"]  # type: ignore[assignment]
    tables: dict[str, str] = fam["tables"]  # type: ignore[assignment]
    count = fam["count"]
    names = set(members) | set(tables) | {count}
    if not (any(re.search(rf"\b{n}\b", text) for n in names) or "dir_option" in text):  # type: ignore[arg-type]
        return False
    tree = ast.parse(text)
    data = text.encode()
    off = [0]
    for line in data.splitlines(keepends=True):
        off.append(off[-1] + len(line))

    def span(n: ast.AST) -> tuple[int, int]:
        return off[n.lineno - 1] + n.col_offset, off[n.end_lineno - 1] + n.end_col_offset  # type: ignore[attr-defined]

    edits: list[tuple[int, int, str]] = []
    imported = False
    used_members = False

    def name_of(n: ast.AST) -> str | None:
        if isinstance(n, ast.Name):
            return n.id
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "c":
            return n.attr
        return None

    def src(n: ast.AST) -> str:
        s, e = span(n)
        return data[s:e].decode()

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("dbat.consts"):
            if any(a.name in names for a in node.names):
                imported = True
        elif isinstance(node, ast.Subscript):
            base = name_of(node.value)
            if base in tables:
                s, e = span(node)
                inner = src(node.slice)
                if not re.fullmatch(r"[\w.]+", inner):
                    inner = f"({inner})" if "(" not in inner and "[" not in inner else inner
                form = tables[base] if "{}" in tables[base] else "{}" + tables[base]
                edits.append((s, e, "\0" + form.format(inner) + "\0"))
                used_members = True
        elif (  # type_name(sector_types, x): a field's own label
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "type_name"
            and (base := name_of(_table(node.args[0]))) in tables
            and "{}" not in tables[base]
        ):
            s, e = span(node)
            edits.append((s, e, src(node.args[1]) + tables[base]))
            used_members = True
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "range":
            if len(node.args) == 1 and name_of(node.args[0]) == count:
                s, e = span(node)
                edits.append((s, e, cls))
                used_members = True
        elif name_of(node) in tables and isinstance(getattr(node, "ctx", None), ast.Load):
            s, e = span(node)
            edits.append((s, e, f"{cls}.labels()"))
            used_members = True
        elif (n := name_of(node)) in members and isinstance(getattr(node, "ctx", None), ast.Load):
            s, e = span(node)
            edits.append((s, e, f"{cls}.{members[n]}"))  # type: ignore[index]
            used_members = True
    # outermost edits win (a table's subscript over the constant inside it)
    edits.sort(key=lambda x: (x[0], -x[1]))
    keep: list[tuple[int, int, str]] = []
    for ed in edits:
        if keep and ed[0] < keep[-1][1]:
            continue
        keep.append(ed)
    for s, e, new in reversed(keep):
        data = data[:s] + new.replace("\0", "").encode() + data[e:]
    out = data.decode()
    if imported or used_members:
        for n in names:
            out = re.sub(rf"^(    +){n},\n", "", out, flags=re.M)
            out = re.sub(rf"(^[ \t]*(?:lazy )?from dbat\.consts[\w.]* import .*?)\b{n}\b(, )?", r"\1", out, flags=re.M)
        out = re.sub(r"^([ \t]*(?:lazy )?from dbat\.consts[\w.]* import .*?),[ \t]*$", r"\1", out, flags=re.M)
        out = re.sub(r"^[ \t]*(?:lazy )?from dbat\.consts[\w.]* import[ \t]*$\n", "", out, flags=re.M)
        k = "from __future__ import annotations\n"
        i = out.index(k) + len(k)
        out = out[:i] + f"\nfrom dbat.consts import {cls}\n" + out[i:]
    path.write_text(out)
    return True


def main() -> int:
    fam = FAMILIES[sys.argv[1]]
    n = 0
    for root in SRC:
        for p in sorted(root.rglob("*.py")):
            if "consts" in p.parts or p.name == "game_enum.py":
                continue
            n += convert(p, fam)
    print(n, "files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

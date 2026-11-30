"""Generated from dbat/consts/itemdata.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.flags import GameFlag
from dbat.name_table import name_table

__all__ = [
    "ITEM_ARMOR",
    "ITEM_BED",
    "ITEM_BOARD",
    "ITEM_BOAT",
    "ITEM_CAMPFIRE",
    "ITEM_CHAIR",
    "ITEM_CONTAINER",
    "ITEM_CONTROL",
    "ITEM_DRINKCON",
    "ITEM_FIREWEAPON",
    "ITEM_FISHBAIT",
    "ITEM_FISHPOLE",
    "ITEM_FOOD",
    "ITEM_FOUNTAIN",
    "ITEM_HATCH",
    "ITEM_KEY",
    "ITEM_LIGHT",
    "ITEM_MONEY",
    "ITEM_NOTE",
    "ITEM_OTHER",
    "ITEM_PEN",
    "ITEM_PLANT",
    "ITEM_PORTAL",
    "ITEM_POTION",
    "ITEM_SCROLL",
    "ITEM_SPELLBOOK",
    "ITEM_STAFF",
    "ITEM_TRAP",
    "ITEM_TRASH",
    "ITEM_TREASURE",
    "ITEM_VEHICLE",
    "ITEM_WAND",
    "ITEM_WEAPON",
    "ITEM_WINDOW",
    "ITEM_WORN",
    "ITEM_YUM",
    "NUM_FULLNESS",
    "NUM_ITEM_TYPES",
    "NUM_OBJ_VAL_POSITIONS",
    "NUM_WEARS",
    "VAL_ALL_HEALTH",
    "VAL_ALL_MATERIAL",
    "VAL_ALL_MAXHEALTH",
    "VAL_ARMOR_APPLYAC",
    "VAL_ARMOR_CHECK",
    "VAL_ARMOR_HEALTH",
    "VAL_ARMOR_MATERIAL",
    "VAL_ARMOR_MAXDEXMOD",
    "VAL_ARMOR_MAXHEALTH",
    "VAL_ARMOR_SKILL",
    "VAL_ARMOR_SPELLFAIL",
    "VAL_BOARD_ERASE",
    "VAL_BOARD_HEALTH",
    "VAL_BOARD_MATERIAL",
    "VAL_BOARD_MAXHEALTH",
    "VAL_BOARD_READ",
    "VAL_BOARD_UNUSED4",
    "VAL_BOARD_UNUSED7",
    "VAL_BOARD_WRITE",
    "VAL_BOAT_HEALTH",
    "VAL_BOAT_MATERIAL",
    "VAL_BOAT_MAXHEALTH",
    "VAL_BOAT_UNUSED1",
    "VAL_BOAT_UNUSED2",
    "VAL_BOAT_UNUSED3",
    "VAL_BOAT_UNUSED4",
    "VAL_BOAT_UNUSED7",
    "VAL_CONTAINER_CAPACITY",
    "VAL_CONTAINER_CORPSE",
    "VAL_CONTAINER_FLAGS",
    "VAL_CONTAINER_HEALTH",
    "VAL_CONTAINER_KEY",
    "VAL_CONTAINER_MATERIAL",
    "VAL_CONTAINER_MAXHEALTH",
    "VAL_CONTAINER_OWNER",
    "VAL_CONTAINER_UNUSED7",
    "VAL_CONTROL_HEALTH",
    "VAL_CONTROL_MATERIAL",
    "VAL_CONTROL_MAXHEALTH",
    "VAL_CONTROL_UNUSED1",
    "VAL_CONTROL_UNUSED2",
    "VAL_CONTROL_UNUSED3",
    "VAL_CONTROL_UNUSED4",
    "VAL_CONTROL_UNUSED7",
    "VAL_CORPSE_HEAD",
    "VAL_CORPSE_LARM",
    "VAL_CORPSE_LLEG",
    "VAL_CORPSE_RARM",
    "VAL_CORPSE_RLEG",
    "VAL_DOOR_DCHIDE",
    "VAL_DOOR_DCLOCK",
    "VAL_DRINKCON_CAPACITY",
    "VAL_DRINKCON_HEALTH",
    "VAL_DRINKCON_HOWFULL",
    "VAL_DRINKCON_LIQUID",
    "VAL_DRINKCON_MATERIAL",
    "VAL_DRINKCON_MAXHEALTH",
    "VAL_DRINKCON_POISON",
    "VAL_DRINKCON_UNUSED7",
    "VAL_FIREWEAPON_HEALTH",
    "VAL_FIREWEAPON_MATERIAL",
    "VAL_FIREWEAPON_MAXHEALTH",
    "VAL_FIREWEAPON_UNUSED1",
    "VAL_FIREWEAPON_UNUSED2",
    "VAL_FIREWEAPON_UNUSED3",
    "VAL_FIREWEAPON_UNUSED4",
    "VAL_FIREWEAPON_UNUSED7",
    "VAL_FOOD_EXPBONUS",
    "VAL_FOOD_FOODVAL",
    "VAL_FOOD_HEALTH",
    "VAL_FOOD_MATERIAL",
    "VAL_FOOD_MAXFOODVAL",
    "VAL_FOOD_MAXHEALTH",
    "VAL_FOOD_POISON",
    "VAL_FOOD_PSBONUS",
    "VAL_FOUNTAIN_CAPACITY",
    "VAL_FOUNTAIN_HEALTH",
    "VAL_FOUNTAIN_HOWFULL",
    "VAL_FOUNTAIN_LIQUID",
    "VAL_FOUNTAIN_MATERIAL",
    "VAL_FOUNTAIN_MAXHEALTH",
    "VAL_FOUNTAIN_POISON",
    "VAL_FOUNTAIN_UNUSED7",
    "VAL_GROWTH",
    "VAL_HATCH_DCHIDE",
    "VAL_HATCH_DCLOCK",
    "VAL_HATCH_DCMOVE",
    "VAL_HATCH_DCSKILL",
    "VAL_HATCH_DEST",
    "VAL_HATCH_FLAGS",
    "VAL_HATCH_HEALTH",
    "VAL_HATCH_MATERIAL",
    "VAL_HATCH_MAXHEALTH",
    "VAL_HATCH_UNUSED7",
    "VAL_KEY_HEALTH",
    "VAL_KEY_KEYCODE",
    "VAL_KEY_MATERIAL",
    "VAL_KEY_MAXHEALTH",
    "VAL_KEY_UNUSED1",
    "VAL_KEY_UNUSED2",
    "VAL_KEY_UNUSED4",
    "VAL_KEY_UNUSED7",
    "VAL_LIGHT_HEALTH",
    "VAL_LIGHT_HOURS",
    "VAL_LIGHT_MATERIAL",
    "VAL_LIGHT_MAXHEALTH",
    "VAL_LIGHT_TIME",
    "VAL_LIGHT_UNUSED2",
    "VAL_LIGHT_UNUSED4",
    "VAL_LIGHT_UNUSED7",
    "VAL_MATGOAL",
    "VAL_MATURITY",
    "VAL_MAXMATURE",
    "VAL_MISSILE_HEALTH",
    "VAL_MISSILE_MATERIAL",
    "VAL_MISSILE_MAXHEALTH",
    "VAL_MISSILE_UNUSED1",
    "VAL_MISSILE_UNUSED2",
    "VAL_MISSILE_UNUSED3",
    "VAL_MISSILE_UNUSED4",
    "VAL_MISSILE_UNUSED7",
    "VAL_MONEY_HEALTH",
    "VAL_MONEY_MATERIAL",
    "VAL_MONEY_MAXHEALTH",
    "VAL_MONEY_SIZE",
    "VAL_MONEY_UNUSED2",
    "VAL_MONEY_UNUSED3",
    "VAL_MONEY_UNUSED4",
    "VAL_MONEY_UNUSED7",
    "VAL_NOTE_HEALTH",
    "VAL_NOTE_LANGUAGE",
    "VAL_NOTE_MATERIAL",
    "VAL_NOTE_MAXHEALTH",
    "VAL_NOTE_UNUSED2",
    "VAL_NOTE_UNUSED3",
    "VAL_NOTE_UNUSED4",
    "VAL_NOTE_UNUSED7",
    "VAL_OTHER_HEALTH",
    "VAL_OTHER_MATERIAL",
    "VAL_OTHER_MAXHEALTH",
    "VAL_OTHER_UNUSED1",
    "VAL_OTHER_UNUSED2",
    "VAL_OTHER_UNUSED3",
    "VAL_OTHER_UNUSED4",
    "VAL_OTHER_UNUSED7",
    "VAL_PEN_HEALTH",
    "VAL_PEN_MATERIAL",
    "VAL_PEN_MAXHEALTH",
    "VAL_PEN_UNUSED1",
    "VAL_PEN_UNUSED2",
    "VAL_PEN_UNUSED3",
    "VAL_PEN_UNUSED4",
    "VAL_PEN_UNUSED7",
    "VAL_PORTAL_APPEAR",
    "VAL_PORTAL_DCHIDE",
    "VAL_PORTAL_DCLOCK",
    "VAL_PORTAL_DCMOVE",
    "VAL_PORTAL_DCSKILL",
    "VAL_PORTAL_DEST",
    "VAL_PORTAL_HEALTH",
    "VAL_PORTAL_MATERIAL",
    "VAL_PORTAL_MAXHEALTH",
    "VAL_PORTAL_UNUSED7",
    "VAL_POTION_HEALTH",
    "VAL_POTION_LEVEL",
    "VAL_POTION_MATERIAL",
    "VAL_POTION_MAXHEALTH",
    "VAL_POTION_SPELL1",
    "VAL_POTION_SPELL2",
    "VAL_POTION_SPELL3",
    "VAL_POTION_UNUSED7",
    "VAL_SCROLL_HEALTH",
    "VAL_SCROLL_LEVEL",
    "VAL_SCROLL_MATERIAL",
    "VAL_SCROLL_MAXHEALTH",
    "VAL_SCROLL_SPELL1",
    "VAL_SCROLL_SPELL2",
    "VAL_SCROLL_SPELL3",
    "VAL_SCROLL_UNUSED7",
    "VAL_SOILQ",
    "VAL_STAFF_CHARGES",
    "VAL_STAFF_HEALTH",
    "VAL_STAFF_LEVEL",
    "VAL_STAFF_MATERIAL",
    "VAL_STAFF_MAXCHARGES",
    "VAL_STAFF_MAXHEALTH",
    "VAL_STAFF_SPELL",
    "VAL_STAFF_UNUSED7",
    "VAL_TRAP_HEALTH",
    "VAL_TRAP_HITPOINTS",
    "VAL_TRAP_MATERIAL",
    "VAL_TRAP_MAXHEALTH",
    "VAL_TRAP_SPELL",
    "VAL_TRAP_UNUSED3",
    "VAL_TRAP_UNUSED4",
    "VAL_TRAP_UNUSED7",
    "VAL_TRASH_HEALTH",
    "VAL_TRASH_MATERIAL",
    "VAL_TRASH_MAXHEALTH",
    "VAL_TRASH_UNUSED1",
    "VAL_TRASH_UNUSED2",
    "VAL_TRASH_UNUSED3",
    "VAL_TRASH_UNUSED4",
    "VAL_TRASH_UNUSED7",
    "VAL_TREASURE_HEALTH",
    "VAL_TREASURE_MATERIAL",
    "VAL_TREASURE_MAXHEALTH",
    "VAL_TREASURE_UNUSED1",
    "VAL_TREASURE_UNUSED2",
    "VAL_TREASURE_UNUSED3",
    "VAL_TREASURE_UNUSED4",
    "VAL_TREASURE_UNUSED7",
    "VAL_VEHICLE_APPEAR",
    "VAL_VEHICLE_HEALTH",
    "VAL_VEHICLE_MATERIAL",
    "VAL_VEHICLE_MAXHEALTH",
    "VAL_VEHICLE_ROOM",
    "VAL_VEHICLE_UNUSED2",
    "VAL_VEHICLE_UNUSED3",
    "VAL_VEHICLE_UNUSED7",
    "VAL_WAND_CHARGES",
    "VAL_WAND_HEALTH",
    "VAL_WAND_LEVEL",
    "VAL_WAND_MATERIAL",
    "VAL_WAND_MAXCHARGES",
    "VAL_WAND_MAXHEALTH",
    "VAL_WAND_SPELL",
    "VAL_WAND_UNUSED7",
    "VAL_WATERLEVEL",
    "VAL_WEAPON_CRITRANGE",
    "VAL_WEAPON_CRITTYPE",
    "VAL_WEAPON_DAMDICE",
    "VAL_WEAPON_DAMSIZE",
    "VAL_WEAPON_DAMTYPE",
    "VAL_WEAPON_HEALTH",
    "VAL_WEAPON_MATERIAL",
    "VAL_WEAPON_MAXHEALTH",
    "VAL_WEAPON_SKILL",
    "VAL_WINDOW_HEALTH",
    "VAL_WINDOW_MATERIAL",
    "VAL_WINDOW_MAXHEALTH",
    "VAL_WINDOW_UNUSED1",
    "VAL_WINDOW_UNUSED2",
    "VAL_WINDOW_UNUSED3",
    "VAL_WINDOW_UNUSED4",
    "VAL_WINDOW_UNUSED7",
    "VAL_WORN_HEALTH",
    "VAL_WORN_MATERIAL",
    "VAL_WORN_MAXHEALTH",
    "VAL_WORN_UNUSED1",
    "VAL_WORN_UNUSED2",
    "VAL_WORN_UNUSED3",
    "VAL_WORN_UNUSED4",
    "VAL_WORN_UNUSED7",
    "WEAR_ABOUT",
    "WEAR_ARMS",
    "WEAR_BACKPACK",
    "WEAR_BODY",
    "WEAR_EAR_L",
    "WEAR_EAR_R",
    "WEAR_EYE",
    "WEAR_FEET",
    "WEAR_FINGER_L",
    "WEAR_FINGER_R",
    "WEAR_HANDS",
    "WEAR_HEAD",
    "WEAR_LEGS",
    "WEAR_NECK_1",
    "WEAR_NECK_2",
    "WEAR_SH",
    "WEAR_UNUSED0",
    "WEAR_UNUSED1",
    "WEAR_WAIST",
    "WEAR_WIELD1",
    "WEAR_WIELD2",
    "WEAR_WRIST_L",
    "WEAR_WRIST_R",
    "BodyPart",
    "ContainerFlag",
    "ExtraFlag",
    "WearFlag",
    "color_liquid",
    "container_bits",
    "drink_aff",
    "drinknames",
    "drinks",
    "equipment_types",
    "extra_bits",
    "item_types",
    "material_names",
    "wear_bits",
    "wear_where",
]

WEAR_UNUSED0: Final = 0
WEAR_FINGER_R: Final = 1
WEAR_FINGER_L: Final = 2
WEAR_NECK_1: Final = 3
WEAR_NECK_2: Final = 4
WEAR_BODY: Final = 5
WEAR_HEAD: Final = 6
WEAR_LEGS: Final = 7
WEAR_FEET: Final = 8
WEAR_HANDS: Final = 9
WEAR_ARMS: Final = 10
WEAR_UNUSED1: Final = 11
WEAR_ABOUT: Final = 12
WEAR_WAIST: Final = 13
WEAR_WRIST_R: Final = 14
WEAR_WRIST_L: Final = 15
WEAR_WIELD1: Final = 16
WEAR_WIELD2: Final = 17
WEAR_BACKPACK: Final = 18
WEAR_EAR_R: Final = 19
WEAR_EAR_L: Final = 20
WEAR_SH: Final = 21
WEAR_EYE: Final = 22
NUM_WEARS: Final = 23
equipment_types: Final = name_table(
    (
        "Used as light",
        "Worn on right finger",
        "Worn on left finger",
        "First worn around Neck",
        "Second worn around Neck",
        "Worn on body",
        "Worn on head",
        "Worn on legs",
        "Worn on feet",
        "Worn on hands",
        "Worn on arms",
        "Worn as shield",
        "Worn about body",
        "Worn around waist",
        "Worn around right wrist",
        "Worn around left wrist",
        "Wielded",
        "Held",
        "Worn on back",
        "Worn in ear",
        "Worn in ear",
        "Worn on shoulders",
        "Worn on eye",
    )
)


ITEM_LIGHT: Final = 1
ITEM_SCROLL: Final = 2
ITEM_WAND: Final = 3
ITEM_STAFF: Final = 4
ITEM_WEAPON: Final = 5
ITEM_FIREWEAPON: Final = 6
ITEM_CAMPFIRE: Final = 7
ITEM_TREASURE: Final = 8
ITEM_ARMOR: Final = 9
ITEM_POTION: Final = 10
ITEM_WORN: Final = 11
ITEM_OTHER: Final = 12
ITEM_TRASH: Final = 13
ITEM_TRAP: Final = 14
ITEM_CONTAINER: Final = 15
ITEM_NOTE: Final = 16
ITEM_DRINKCON: Final = 17
ITEM_KEY: Final = 18
ITEM_FOOD: Final = 19
ITEM_MONEY: Final = 20
ITEM_PEN: Final = 21
ITEM_BOAT: Final = 22
ITEM_FOUNTAIN: Final = 23
ITEM_VEHICLE: Final = 24
ITEM_HATCH: Final = 25
ITEM_WINDOW: Final = 26
ITEM_CONTROL: Final = 27
ITEM_PORTAL: Final = 28
ITEM_SPELLBOOK: Final = 29
ITEM_BOARD: Final = 30
ITEM_CHAIR: Final = 31
ITEM_BED: Final = 32
ITEM_YUM: Final = 33
ITEM_PLANT: Final = 34
ITEM_FISHPOLE: Final = 35
ITEM_FISHBAIT: Final = 36
NUM_ITEM_TYPES: Final = 37
wear_bits: Final = name_table(
    (
        "TAKE",
        "FINGER",
        "NECK",
        "BODY",
        "HEAD",
        "LEGS",
        "FEET",
        "HANDS",
        "ARMS",
        "SHIELD",
        "ABOUT",
        "WAIST",
        "WRIST",
        "WIELD",
        "HOLD",
        "BACK",
        "EAR",
        "SHOULDERS",
        "SCOUTER",
    )
)


extra_bits: Final = name_table(
    (
        "GLOW",
        "HUM",
        "NO_RENT",
        "NO_DONATE",
        "NO_INVIS",
        "INVISIBLE",
        "MAGIC",
        "NO_DROP",
        "BLESS",
        "ANTI_GOOD",
        "ANTI_EVIL",
        "ANTI_NEUTRAL",
        "ANTI_ROSHI",
        "ANTI_PICCOLO",
        "ANTI_KRANE",
        "ANTI_NAIL",
        "NO_SELL",
        "ANTI_TAPION",
        "2H",
        "ANTI_ANDSIX",
        "ANTI_DABURA",
        "ANTI_GINYU",
        "ANTI_HUMAN",
        "ANTI_DWARF",
        "ANTI_ELF",
        "ANTI_GNOME",
        "UNIQUE",
        "BROKEN",
        "UNBREAKABLE",
        "ANTI_BARDOCK",
        "ANTI_KABITO",
        "ANTI_FRIEZA",
        "DOUBLE",
        "ONLY_ROSHI",
        "ONLY_PICCOLO",
        "ONLY_KRANE",
        "ONLY_NAIL",
        "ONLY_TAPION",
        "ONLY_ANDSIX",
        "ONLY_DABURA",
        "ONLY_GINYU",
        "ONLY_HUMAN",
        "ONLY_ICER",
        "ONLY_SAIYAN",
        "ONLY_KONATSU",
        "ONLY_BARDOCK",
        "ONLY_KABITO",
        "ONLY_FRIEZA",
        "ANTI_ARC_ARCH",
        "ANTI_ARC_TRICK",
        "ANTI_KURZAK",
        "ONLY_KURZAK",
        "ANTI_BLACKGUARD",
        "ANTI_DRAG_DIS",
        "ANTI_DUEL",
        "ANTI_DWAR_DEF",
        "ANTI_EL_KNIGHT",
        "ANTI_HIERO",
        "ANTI_HORI_WALK",
        "ANTI_LORE",
        "ANTI_MYSTIC_TH",
        "ANTI_SHADOW",
        "ANTI_THAUM",
        "Basic Scouter",
        "Midi Scouter",
        "Advanced Scouter",
        "Ultra Scouter",
        "Weapon Lvl 1",
        "Weapon Lvl 2",
        "Weapon Lvl 3",
        "Weapon Lvl 4",
        "Weapon Lvl 5",
        "Clan Board",
        "FORGED",
        "SHEATH",
        "ONLY_JINTO",
        "BURIED",
        "SLOT1",
        "SLOT2",
        "Token",
        "ONEFILL",
        "FILLED",
        "RESTRING",
        "CUSTOM",
        "PROTECTED",
        "NORANDOMSTATS",
        "THROW",
        "HOT",
        "DON'T USE",
        "MELTING",
        "DUPLICATE",
        "MATUREPLANT",
        "CARDCASE",
        "MOB_NOPICKUP",
        "NOSTEAL",
    )
)


container_bits: Final = name_table(
    (
        "CLOSEABLE",
        "PICKPROOF",
        "CLOSED",
        "LOCKED",
    )
)


NUM_OBJ_VAL_POSITIONS: Final = 16
VAL_ALL_HEALTH: Final = 4
VAL_ALL_MAXHEALTH: Final = 5
VAL_ALL_MATERIAL: Final = 7
VAL_LIGHT_TIME: Final = 0
VAL_LIGHT_UNUSED2: Final = 1
VAL_LIGHT_HOURS: Final = 2
VAL_LIGHT_UNUSED4: Final = 3
VAL_LIGHT_HEALTH: Final = 4
VAL_LIGHT_MAXHEALTH: Final = 5
VAL_LIGHT_UNUSED7: Final = 6
VAL_LIGHT_MATERIAL: Final = 7
VAL_SCROLL_LEVEL: Final = 0
VAL_SCROLL_SPELL1: Final = 1
VAL_SCROLL_SPELL2: Final = 2
VAL_SCROLL_SPELL3: Final = 3
VAL_SCROLL_HEALTH: Final = 4
VAL_SCROLL_MAXHEALTH: Final = 5
VAL_SCROLL_UNUSED7: Final = 6
VAL_SCROLL_MATERIAL: Final = 7
VAL_WAND_LEVEL: Final = 0
VAL_WAND_MAXCHARGES: Final = 1
VAL_WAND_CHARGES: Final = 2
VAL_WAND_SPELL: Final = 3
VAL_WAND_HEALTH: Final = 4
VAL_WAND_MAXHEALTH: Final = 5
VAL_WAND_UNUSED7: Final = 6
VAL_WAND_MATERIAL: Final = 7
VAL_STAFF_LEVEL: Final = 0
VAL_STAFF_MAXCHARGES: Final = 1
VAL_STAFF_CHARGES: Final = 2
VAL_STAFF_SPELL: Final = 3
VAL_STAFF_HEALTH: Final = 4
VAL_STAFF_MAXHEALTH: Final = 5
VAL_STAFF_UNUSED7: Final = 6
VAL_STAFF_MATERIAL: Final = 7
VAL_WEAPON_SKILL: Final = 0
VAL_WEAPON_DAMDICE: Final = 1
VAL_WEAPON_DAMSIZE: Final = 2
VAL_WEAPON_DAMTYPE: Final = 3
VAL_WEAPON_HEALTH: Final = 4
VAL_WEAPON_MAXHEALTH: Final = 5
VAL_WEAPON_CRITTYPE: Final = 6
VAL_WEAPON_MATERIAL: Final = 7
VAL_WEAPON_CRITRANGE: Final = 8
VAL_FIREWEAPON_UNUSED1: Final = 0
VAL_FIREWEAPON_UNUSED2: Final = 1
VAL_FIREWEAPON_UNUSED3: Final = 2
VAL_FIREWEAPON_UNUSED4: Final = 3
VAL_FIREWEAPON_HEALTH: Final = 4
VAL_FIREWEAPON_MAXHEALTH: Final = 5
VAL_FIREWEAPON_UNUSED7: Final = 6
VAL_FIREWEAPON_MATERIAL: Final = 7
VAL_MISSILE_UNUSED1: Final = 0
VAL_MISSILE_UNUSED2: Final = 1
VAL_MISSILE_UNUSED3: Final = 2
VAL_MISSILE_UNUSED4: Final = 3
VAL_MISSILE_HEALTH: Final = 4
VAL_MISSILE_MAXHEALTH: Final = 5
VAL_MISSILE_UNUSED7: Final = 6
VAL_MISSILE_MATERIAL: Final = 7
VAL_TREASURE_UNUSED1: Final = 0
VAL_TREASURE_UNUSED2: Final = 1
VAL_TREASURE_UNUSED3: Final = 2
VAL_TREASURE_UNUSED4: Final = 3
VAL_TREASURE_HEALTH: Final = 4
VAL_TREASURE_MAXHEALTH: Final = 5
VAL_TREASURE_UNUSED7: Final = 6
VAL_TREASURE_MATERIAL: Final = 7
VAL_ARMOR_APPLYAC: Final = 0
VAL_ARMOR_SKILL: Final = 1
VAL_ARMOR_MAXDEXMOD: Final = 2
VAL_ARMOR_CHECK: Final = 3
VAL_ARMOR_HEALTH: Final = 4
VAL_ARMOR_MAXHEALTH: Final = 5
VAL_ARMOR_SPELLFAIL: Final = 6
VAL_ARMOR_MATERIAL: Final = 7
VAL_POTION_LEVEL: Final = 0
VAL_POTION_SPELL1: Final = 1
VAL_POTION_SPELL2: Final = 2
VAL_POTION_SPELL3: Final = 3
VAL_POTION_HEALTH: Final = 4
VAL_POTION_MAXHEALTH: Final = 5
VAL_POTION_UNUSED7: Final = 6
VAL_POTION_MATERIAL: Final = 7
VAL_WORN_UNUSED1: Final = 0
VAL_WORN_UNUSED2: Final = 1
VAL_WORN_UNUSED3: Final = 2
VAL_WORN_UNUSED4: Final = 3
VAL_WORN_HEALTH: Final = 4
VAL_WORN_MAXHEALTH: Final = 5
VAL_WORN_UNUSED7: Final = 6
VAL_WORN_MATERIAL: Final = 7
VAL_OTHER_UNUSED1: Final = 0
VAL_OTHER_UNUSED2: Final = 1
VAL_OTHER_UNUSED3: Final = 2
VAL_OTHER_UNUSED4: Final = 3
VAL_OTHER_HEALTH: Final = 4
VAL_OTHER_MAXHEALTH: Final = 5
VAL_OTHER_UNUSED7: Final = 6
VAL_OTHER_MATERIAL: Final = 7
VAL_TRASH_UNUSED1: Final = 0
VAL_TRASH_UNUSED2: Final = 1
VAL_TRASH_UNUSED3: Final = 2
VAL_TRASH_UNUSED4: Final = 3
VAL_TRASH_HEALTH: Final = 4
VAL_TRASH_MAXHEALTH: Final = 5
VAL_TRASH_UNUSED7: Final = 6
VAL_TRASH_MATERIAL: Final = 7
VAL_TRAP_SPELL: Final = 0
VAL_TRAP_HITPOINTS: Final = 1
VAL_TRAP_UNUSED3: Final = 2
VAL_TRAP_UNUSED4: Final = 3
VAL_TRAP_HEALTH: Final = 4
VAL_TRAP_MAXHEALTH: Final = 5
VAL_TRAP_UNUSED7: Final = 6
VAL_TRAP_MATERIAL: Final = 7
VAL_CONTAINER_CAPACITY: Final = 0
VAL_CONTAINER_FLAGS: Final = 1
VAL_CONTAINER_KEY: Final = 2
VAL_CONTAINER_CORPSE: Final = 3
VAL_CONTAINER_HEALTH: Final = 4
VAL_CONTAINER_MAXHEALTH: Final = 5
VAL_CONTAINER_UNUSED7: Final = 6
VAL_CONTAINER_MATERIAL: Final = 7
VAL_CONTAINER_OWNER: Final = 8
VAL_NOTE_LANGUAGE: Final = 0
VAL_NOTE_UNUSED2: Final = 1
VAL_NOTE_UNUSED3: Final = 2
VAL_NOTE_UNUSED4: Final = 3
VAL_NOTE_HEALTH: Final = 4
VAL_NOTE_MAXHEALTH: Final = 5
VAL_NOTE_UNUSED7: Final = 6
VAL_NOTE_MATERIAL: Final = 7
VAL_DRINKCON_CAPACITY: Final = 0
VAL_DRINKCON_HOWFULL: Final = 1
VAL_DRINKCON_LIQUID: Final = 2
VAL_DRINKCON_POISON: Final = 3
VAL_DRINKCON_HEALTH: Final = 4
VAL_DRINKCON_MAXHEALTH: Final = 5
VAL_DRINKCON_UNUSED7: Final = 6
VAL_DRINKCON_MATERIAL: Final = 7
VAL_KEY_UNUSED1: Final = 0
VAL_KEY_UNUSED2: Final = 1
VAL_KEY_KEYCODE: Final = 2
VAL_KEY_UNUSED4: Final = 3
VAL_KEY_HEALTH: Final = 4
VAL_KEY_MAXHEALTH: Final = 5
VAL_KEY_UNUSED7: Final = 6
VAL_KEY_MATERIAL: Final = 7
VAL_FOOD_FOODVAL: Final = 0
VAL_FOOD_MAXFOODVAL: Final = 1
VAL_FOOD_PSBONUS: Final = 2
VAL_FOOD_POISON: Final = 3
VAL_FOOD_HEALTH: Final = 4
VAL_FOOD_MAXHEALTH: Final = 5
VAL_FOOD_EXPBONUS: Final = 6
VAL_FOOD_MATERIAL: Final = 7
VAL_MONEY_SIZE: Final = 0
VAL_MONEY_UNUSED2: Final = 1
VAL_MONEY_UNUSED3: Final = 2
VAL_MONEY_UNUSED4: Final = 3
VAL_MONEY_HEALTH: Final = 4
VAL_MONEY_MAXHEALTH: Final = 5
VAL_MONEY_UNUSED7: Final = 6
VAL_MONEY_MATERIAL: Final = 7
VAL_PEN_UNUSED1: Final = 0
VAL_PEN_UNUSED2: Final = 1
VAL_PEN_UNUSED3: Final = 2
VAL_PEN_UNUSED4: Final = 3
VAL_PEN_HEALTH: Final = 4
VAL_PEN_MAXHEALTH: Final = 5
VAL_PEN_UNUSED7: Final = 6
VAL_PEN_MATERIAL: Final = 7
VAL_BOAT_UNUSED1: Final = 0
VAL_BOAT_UNUSED2: Final = 1
VAL_BOAT_UNUSED3: Final = 2
VAL_BOAT_UNUSED4: Final = 3
VAL_BOAT_HEALTH: Final = 4
VAL_BOAT_MAXHEALTH: Final = 5
VAL_BOAT_UNUSED7: Final = 6
VAL_BOAT_MATERIAL: Final = 7
VAL_FOUNTAIN_CAPACITY: Final = 0
VAL_FOUNTAIN_HOWFULL: Final = 1
VAL_FOUNTAIN_LIQUID: Final = 2
VAL_FOUNTAIN_POISON: Final = 3
VAL_FOUNTAIN_HEALTH: Final = 4
VAL_FOUNTAIN_MAXHEALTH: Final = 5
VAL_FOUNTAIN_UNUSED7: Final = 6
VAL_FOUNTAIN_MATERIAL: Final = 7
VAL_VEHICLE_ROOM: Final = 0
VAL_VEHICLE_UNUSED2: Final = 1
VAL_VEHICLE_UNUSED3: Final = 2
VAL_VEHICLE_APPEAR: Final = 3
VAL_VEHICLE_HEALTH: Final = 4
VAL_VEHICLE_MAXHEALTH: Final = 5
VAL_VEHICLE_UNUSED7: Final = 6
VAL_VEHICLE_MATERIAL: Final = 7
VAL_HATCH_DEST: Final = 0
VAL_HATCH_FLAGS: Final = 1
VAL_HATCH_DCSKILL: Final = 2
VAL_HATCH_DCMOVE: Final = 3
VAL_HATCH_HEALTH: Final = 4
VAL_HATCH_MAXHEALTH: Final = 5
VAL_HATCH_UNUSED7: Final = 6
VAL_HATCH_MATERIAL: Final = 7
VAL_HATCH_DCLOCK: Final = 8
VAL_HATCH_DCHIDE: Final = 9
VAL_WINDOW_UNUSED1: Final = 0
VAL_WINDOW_UNUSED2: Final = 1
VAL_WINDOW_UNUSED3: Final = 2
VAL_WINDOW_UNUSED4: Final = 3
VAL_WINDOW_HEALTH: Final = 4
VAL_WINDOW_MAXHEALTH: Final = 5
VAL_WINDOW_UNUSED7: Final = 6
VAL_WINDOW_MATERIAL: Final = 7
VAL_CONTROL_UNUSED1: Final = 0
VAL_CONTROL_UNUSED2: Final = 1
VAL_CONTROL_UNUSED3: Final = 2
VAL_CONTROL_UNUSED4: Final = 3
VAL_CONTROL_HEALTH: Final = 4
VAL_CONTROL_MAXHEALTH: Final = 5
VAL_CONTROL_UNUSED7: Final = 6
VAL_CONTROL_MATERIAL: Final = 7
VAL_PORTAL_DEST: Final = 0
VAL_PORTAL_DCSKILL: Final = 1
VAL_PORTAL_DCMOVE: Final = 2
VAL_PORTAL_APPEAR: Final = 3
VAL_PORTAL_HEALTH: Final = 4
VAL_PORTAL_MAXHEALTH: Final = 5
VAL_PORTAL_UNUSED7: Final = 6
VAL_PORTAL_MATERIAL: Final = 7
VAL_PORTAL_DCLOCK: Final = 8
VAL_PORTAL_DCHIDE: Final = 9
VAL_BOARD_READ: Final = 0
VAL_BOARD_WRITE: Final = 1
VAL_BOARD_ERASE: Final = 2
VAL_BOARD_UNUSED4: Final = 3
VAL_BOARD_HEALTH: Final = 4
VAL_BOARD_MAXHEALTH: Final = 5
VAL_BOARD_UNUSED7: Final = 6
VAL_BOARD_MATERIAL: Final = 7
VAL_DOOR_DCLOCK: Final = 8
VAL_DOOR_DCHIDE: Final = 9
VAL_CORPSE_HEAD: Final = 8
VAL_CORPSE_RARM: Final = 9
VAL_CORPSE_LARM: Final = 10
VAL_CORPSE_RLEG: Final = 11
VAL_CORPSE_LLEG: Final = 12
VAL_GROWTH: Final = 0
VAL_MATGOAL: Final = 1
VAL_MATURITY: Final = 2
VAL_MAXMATURE: Final = 3
VAL_WATERLEVEL: Final = 6
VAL_SOILQ: Final = 8
NUM_FULLNESS: Final = 5
wear_where: Final = name_table(
    (
        "@c<@CUsed Somewhere     @c>@n ",
        "@c<@CWorn On Finger     @c>@n ",
        "@c<@CWorn On Finger     @c>@n ",
        "@c<@CWorn Around Neck   @c>@n ",
        "@c<@CWorn Around Neck   @c>@n ",
        "@c<@CWorn On Body       @c>@n ",
        "@c<@CWorn On Head       @c>@n ",
        "@c<@CWorn On Legs       @c>@n ",
        "@c<@CWorn On Feet       @c>@n ",
        "@c<@CWorn On Hands      @c>@n ",
        "@c<@CWorn On Arms       @c>@n ",
        "@c<@CWorn Somewhere     @c>@n ",
        "@c<@CWorn About Body    @c>@n ",
        "@c<@CWorn About Waist   @c>@n ",
        "@c<@CWorn Around Wrist  @c>@n ",
        "@c<@CWorn Around Wrist  @c>@n ",
        "@c<@CWielded            @c>@n ",
        "@c<@COffhand            @c>@n ",
        "@c<@CWorn On Back       @c>@n ",
        "@c<@CWorn In Ear        @c>@n ",
        "@c<@CWorn In Ear        @c>@n ",
        "@c<@CWorn On Shoulders  @c>@n ",
        "@c<@CWorn On Eye        @c>@n ",
    )
)
item_types: Final = name_table(
    (
        "UNDEFINED",
        "LIGHT",
        "SCROLL",
        "WAND",
        "STAFF",
        "WEAPON",
        "FIRE WEAPON",
        "CAMPFIRE",
        "TREASURE",
        "ARMOR",
        "SENSU",
        "WORN",
        "OTHER",
        "TRASH",
        "TRAP",
        "CONTAINER",
        "NOTE",
        "LIQCONTAINER",
        "KEY",
        "FOOD",
        "MONEY",
        "PEN",
        "BOAT",
        "FOUNTAIN",
        "VEHICLE",
        "HATCH",
        "WINDOW",
        "CONTROL",
        "PORTAL",
        "SPELLBOOK",
        "BOARD",
        "CHAIR",
        "BED",
        "YUM",
        "PLANT",
        "FISHINGPOLE",
        "FISHBAIT",
    )
)
drinks: Final = name_table(
    (
        "water",
        "beer",
        "wine",
        "ale",
        "dark ale",
        "whisky",
        "lemonade",
        "firebreather",
        "local speciality",
        "juice",
        "milk",
        "tea",
        "coffee",
        "blood",
        "salt water",
        "clear water",
    )
)
drinknames: Final = name_table(
    (
        "water",
        "beer",
        "wine",
        "ale",
        "ale",
        "whisky",
        "lemonade",
        "firebreather",
        "local",
        "juice",
        "milk",
        "tea",
        "coffee",
        "blood",
        "salt",
        "water",
    )
)
color_liquid: Final = name_table(
    (
        "clear",
        "brown",
        "clear",
        "brown",
        "dark",
        "golden",
        "red",
        "green",
        "brown",
        "light green",
        "white",
        "brown",
        "black",
        "red",
        "clear",
        "crystal clear",
    )
)
drink_aff: Final = (
    (0, 0, 5),
    (3, 1, 1),
    (3, 1, 1),
    (3, 0, 2),
    (4, 0, 2),
    (6, 0, 0),
    (0, 0, 4),
    (6, 0, 0),
    (0, 0, 3),
    (0, 0, 4),
    (0, 1, 3),
    (0, 0, 3),
    (0, 0, 3),
    (0, 0, 2),
    (0, 0, 1),
    (0, 0, 8),
)
material_names: Final = name_table(
    (
        "bone",
        "ceramic",
        "copper",
        "diamond",
        "gold",
        "iron",
        "leather",
        "mithril",
        "obsidian",
        "steel",
        "stone",
        "silver",
        "wood",
        "glass",
        "organic material",
        "currency",
        "paper",
        "cotton",
        "satin",
        "silk",
        "burlap",
        "velvet",
        "platinum",
        "adamantine",
        "wool",
        "onyx",
        "ivory",
        "brass",
        "marble",
        "bronze",
        "kachin",
        "ruby",
        "sapphire",
        "emerald",
        "gemstone",
        "granite",
        "energy",
        "hemp",
        "crystal",
        "earth",
        "liquid",
        "cloth",
        "metal",
        "wax",
        "other",
        "food material",
        "oil",
    )
)


class BodyPart(GameFlag):
    """dbat/consts/itemdata.hpp"""

    UNUSED0 = 0, "Used as light", ""
    FINGER_R = 1, "Worn on right finger", ""
    FINGER_L = 2, "Worn on left finger", ""
    NECK_1 = 3, "First worn around Neck", ""
    NECK_2 = 4, "Second worn around Neck", ""
    BODY = 5, "Worn on body", ""
    HEAD = 6, "Worn on head", ""
    LEGS = 7, "Worn on legs", ""
    FEET = 8, "Worn on feet", ""
    HANDS = 9, "Worn on hands", ""
    ARMS = 10, "Worn on arms", ""
    UNUSED1 = 11, "Worn as shield", ""
    ABOUT = 12, "Worn about body", ""
    WAIST = 13, "Worn around waist", ""
    WRIST_R = 14, "Worn around right wrist", ""
    WRIST_L = 15, "Worn around left wrist", ""
    WIELD1 = 16, "Wielded", ""
    WIELD2 = 17, "Held", ""
    BACKPACK = 18, "Worn on back", ""
    EAR_R = 19, "Worn in ear", ""
    EAR_L = 20, "Worn in ear", ""
    SH = 21, "Worn on shoulders", ""
    EYE = 22, "Worn on eye", ""


class WearFlag(GameFlag):
    """dbat/consts/itemdata.hpp"""

    TAKE = 0, "TAKE", "Item can be taken"
    FINGER = 1, "FINGER", "Can be worn on finger"
    NECK = 2, "NECK", "Can be worn around neck"
    BODY = 3, "BODY", "Can be worn on body"
    HEAD = 4, "HEAD", "Can be worn on head"
    LEGS = 5, "LEGS", "Can be worn on legs"
    FEET = 6, "FEET", "Can be worn on feet"
    HANDS = 7, "HANDS", "Can be worn on hands"
    ARMS = 8, "ARMS", "Can be worn on arms"
    SHIELD = 9, "SHIELD", "Can be used as a shield"
    ABOUT = 10, "ABOUT", "Can be worn about body"
    WAIST = 11, "WAIST", "Can be worn around waist"
    WRIST = 12, "WRIST", "Can be worn on wrist"
    WIELD = 13, "WIELD", "Can be wielded"
    HOLD = 14, "HOLD", "Can be held"
    PACK = 15, "BACK", "Can be worn as a backpack"
    EAR = 16, "EAR", "Can be worn as an earring"
    SH = 17, "SHOULDERS", "Can be worn as wings"
    EYE = 18, "SCOUTER", "Can be worn as a mask"


class ExtraFlag(GameFlag):
    """dbat/consts/itemdata.hpp"""

    GLOW = 0, "GLOW", "Item is glowing"
    HUM = 1, "HUM", "Item is humming"
    NORENT = 2, "NO_RENT", "Item cannot be rented"
    NODONATE = 3, "NO_DONATE", "Item cannot be donated"
    NOINVIS = 4, "NO_INVIS", "Item cannot be made invis"
    INVISIBLE = 5, "INVISIBLE", "Item is invisible"
    MAGIC = 6, "MAGIC", "Item is magical"
    NODROP = 7, "NO_DROP", "Item is cursed: can't drop"
    BLESS = 8, "BLESS", "Item is blessed"
    ANTI_GOOD = 9, "ANTI_GOOD", "Not usable by good people"
    ANTI_EVIL = 10, "ANTI_EVIL", "Not usable by evil people"
    ANTI_NEUTRAL = 11, "ANTI_NEUTRAL", "Not usable by neutral people"
    ANTI_WIZARD = 12, "ANTI_ROSHI", "Not usable by mages"
    ANTI_CLERIC = 13, "ANTI_PICCOLO", "Not usable by clerics"
    ANTI_ROGUE = 14, "ANTI_KRANE", "Not usable by thieves"
    ANTI_FIGHTER = 15, "ANTI_NAIL", "Not usable by warriors"
    NOSELL = 16, "NO_SELL", "Shopkeepers won't touch it"
    ANTI_DRUID = 17, "ANTI_TAPION", "Not usable by druids"
    TWO_HANDED = 18, "2H", "Requires two free hands"
    ANTI_BARD = 19, "ANTI_ANDSIX", "Not usable by bards"
    ANTI_RANGER = 20, "ANTI_DABURA", "Not usable by rangers"
    ANTI_PALADIN = 21, "ANTI_GINYU", "Not usable by paladins"
    ANTI_HUMAN = 22, "ANTI_HUMAN", "Not usable by humans"
    ANTI_ICER = 23, "ANTI_DWARF", "Not usable by dwarves"
    ANTI_SAIYAN = 24, "ANTI_ELF", "Not usable by elves"
    ANTI_KONATSU = 25, "ANTI_GNOME", "Not usable by gnomes"
    UNIQUE_SAVE = 26, "UNIQUE", "unique object save"
    BROKEN = 27, "BROKEN", "Item is broken hands"
    UNBREAKABLE = 28, "UNBREAKABLE", "Item is unbreakable"
    ANTI_MONK = 29, "ANTI_BARDOCK", "Not usable by monks"
    ANTI_BARBARIAN = 30, "ANTI_KABITO", "Not usable by barbarians"
    ANTI_SORCERER = 31, "ANTI_FRIEZA", "Not usable by sorcerers"
    DOUBLE = 32, "DOUBLE", "Double weapon"
    ONLY_WIZARD = 33, "ONLY_ROSHI", "Only usable by mages"
    ONLY_CLERIC = 34, "ONLY_PICCOLO", "Only usable by clerics"
    ONLY_ROGUE = 35, "ONLY_KRANE", "Only usable by thieves"
    ONLY_FIGHTER = 36, "ONLY_NAIL", "Only usable by warriors"
    ONLY_DRUID = 37, "ONLY_TAPION", "Only usable by druids"
    ONLY_BARD = 38, "ONLY_ANDSIX", "Only usable by bards"
    ONLY_RANGER = 39, "ONLY_DABURA", "Only usable by rangers"
    ONLY_PALADIN = 40, "ONLY_GINYU", "Only usable by paladins"
    ONLY_HUMAN = 41, "ONLY_HUMAN", "Only usable by humans"
    ONLY_ICER = 42, "ONLY_ICER", "Only usable by dwarves"
    ONLY_SAIYAN = 43, "ONLY_SAIYAN", "Only usable by elves"
    ONLY_KONATSU = 44, "ONLY_KONATSU", "Only usable by gnomes"
    ONLY_MONK = 45, "ONLY_BARDOCK", "Only usable by monks"
    ONLY_BARBARIAN = 46, "ONLY_KABITO", "Only usable by barbarians"
    ONLY_SORCERER = 47, "ONLY_FRIEZA", "Only usable by sorcerers"
    ANTI_ARCANE_ARCHER = 48, "ANTI_ARC_ARCH", "Not usable by Aracane Archers"
    ANTI_ARCANE_TRICKSTER = 49, "ANTI_ARC_TRICK", "Not usable by Aracane tricksters"
    ANTI_ARCHMAGE = 50, "ANTI_KURZAK", "Not usable by Archmages"
    ANTI_ASSASSIN = 51, "ONLY_KURZAK", "Not usable by Assassins"
    ANTI_BLACKGUARD = 52, "ANTI_BLACKGUARD", "Not usable by Blackguards"
    ANTI_DRAGON_DISCIPLE = 53, "ANTI_DRAG_DIS", "Not usable by Dragon disciples"
    ANTI_DUELIST = 54, "ANTI_DUEL", "Not usable by Duelists"
    ANTI_DWARVEN_DEFENDER = 55, "ANTI_DWAR_DEF", "Not usable by Dwarven defenders"
    ANTI_ELDRITCH_KNIGHT = 56, "ANTI_EL_KNIGHT", "Not usable by Eldritch knights"
    ANTI_HIEROPHANT = 57, "ANTI_HIERO", "Not usable by Hierophants"
    ANTI_HORIZON_WALKER = 58, "ANTI_HORI_WALK", "Not usable by Horizon walkers"
    ANTI_LOREMASTER = 59, "ANTI_LORE", "Not usable by Loremasters"
    ANTI_MYSTIC_THEURGE = 60, "ANTI_MYSTIC_TH", "Not usable by Mystic theurges"
    ANTI_SHADOWDANCER = 61, "ANTI_SHADOW", "Not useable by shadowdancers"
    ANTI_THAUMATURGIST = 62, "ANTI_THAUM", "Not useable by thaumaturgists"
    BSCOUTER = 63, "Basic Scouter", ""
    MSCOUTER = 64, "Midi Scouter", ""
    ASCOUTER = 65, "Advanced Scouter", ""
    USCOUTER = 66, "Ultra Scouter", ""
    WEAPLVL1 = 67, "Weapon Lvl 1", ""
    WEAPLVL2 = 68, "Weapon Lvl 2", ""
    WEAPLVL3 = 69, "Weapon Lvl 3", ""
    WEAPLVL4 = 70, "Weapon Lvl 4", ""
    WEAPLVL5 = 71, "Weapon Lvl 5", ""
    CBOARD = 72, "Clan Board", ""
    FORGED = 73, "FORGED", ""
    SHEATH = 74, "SHEATH", ""
    ONLY_JINTO = 75, "ONLY_JINTO", ""
    BURIED = 76, "BURIED", ""
    SLOT1 = 77, "SLOT1", ""
    SLOT2 = 78, "SLOT2", ""
    TOKEN = 79, "Token", ""
    SLOT_ONE = 80, "ONEFILL", ""
    SLOTS_FILLED = 81, "FILLED", ""
    RESTRING = 82, "RESTRING", ""
    CUSTOM = 83, "CUSTOM", ""
    PROTECTED = 84, "PROTECTED", ""
    NORANDOM = 85, "NORANDOMSTATS", ""
    THROW = 86, "THROW", ""
    HOT = 87, "HOT", ""
    PURGE = 88, "DON'T USE", ""
    ICE = 89, "MELTING", ""
    DUPLICATE = 90, "DUPLICATE", ""
    MATURE = 91, "MATUREPLANT", ""
    CARDCASE = 92, "CARDCASE", ""
    NOPICKUP = 93, "MOB_NOPICKUP", ""
    NOSTEAL = 94, "NOSTEAL", ""


class ContainerFlag(GameFlag):
    """dbat/consts/itemdata.hpp"""

    CLOSEABLE = 0, "CLOSEABLE", "Container can be closed"
    PICKPROOF = 1, "PICKPROOF", "Container is pickproof"
    CLOSED = 2, "CLOSED", "Container is closed"
    LOCKED = 3, "LOCKED", "Container is locked"

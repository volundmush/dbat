"""Generated from dbat/consts/itemdata.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.flag_set import flag_family, flag_traits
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
    "body_part",
    "color_liquid",
    "container_bits",
    "container_flag",
    "drink_aff",
    "drinknames",
    "drinks",
    "equipment_types",
    "extra_bits",
    "extra_flag",
    "item_types",
    "material_names",
    "wear_bits",
    "wear_flag",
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


class body_part(flag_family):
    unused0 = 0
    finger_r = 1
    finger_l = 2
    neck_1 = 3
    neck_2 = 4
    body = 5
    head = 6
    legs = 7
    feet = 8
    hands = 9
    arms = 10
    unused1 = 11
    about = 12
    waist = 13
    wrist_r = 14
    wrist_l = 15
    wield1 = 16
    wield2 = 17
    backpack = 18
    ear_r = 19
    ear_l = 20
    sh = 21
    eye = 22
    count_ = 23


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


class wear_flag(flag_family):
    take = 0
    finger = 1
    neck = 2
    body = 3
    head = 4
    legs = 5
    feet = 6
    hands = 7
    arms = 8
    shield = 9
    about = 10
    waist = 11
    wrist = 12
    wield = 13
    hold = 14
    pack = 15
    ear = 16
    sh = 17
    eye = 18
    count_ = 19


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


class extra_flag(flag_family):
    glow = 0
    hum = 1
    norent = 2
    nodonate = 3
    noinvis = 4
    invisible = 5
    magic = 6
    nodrop = 7
    bless = 8
    anti_good = 9
    anti_evil = 10
    anti_neutral = 11
    anti_wizard = 12
    anti_cleric = 13
    anti_rogue = 14
    anti_fighter = 15
    nosell = 16
    anti_druid = 17
    two_handed = 18
    anti_bard = 19
    anti_ranger = 20
    anti_paladin = 21
    anti_human = 22
    anti_icer = 23
    anti_saiyan = 24
    anti_konatsu = 25
    unique_save = 26
    broken = 27
    unbreakable = 28
    anti_monk = 29
    anti_barbarian = 30
    anti_sorcerer = 31
    double_ = 32
    only_wizard = 33
    only_cleric = 34
    only_rogue = 35
    only_fighter = 36
    only_druid = 37
    only_bard = 38
    only_ranger = 39
    only_paladin = 40
    only_human = 41
    only_icer = 42
    only_saiyan = 43
    only_konatsu = 44
    only_monk = 45
    only_barbarian = 46
    only_sorcerer = 47
    anti_arcane_archer = 48
    anti_arcane_trickster = 49
    anti_archmage = 50
    anti_assassin = 51
    anti_blackguard = 52
    anti_dragon_disciple = 53
    anti_duelist = 54
    anti_dwarven_defender = 55
    anti_eldritch_knight = 56
    anti_hierophant = 57
    anti_horizon_walker = 58
    anti_loremaster = 59
    anti_mystic_theurge = 60
    anti_shadowdancer = 61
    anti_thaumaturgist = 62
    bscouter = 63
    mscouter = 64
    ascouter = 65
    uscouter = 66
    weaplvl1 = 67
    weaplvl2 = 68
    weaplvl3 = 69
    weaplvl4 = 70
    weaplvl5 = 71
    cboard = 72
    forged = 73
    sheath = 74
    only_jinto = 75
    buried = 76
    slot1 = 77
    slot2 = 78
    token = 79
    slot_one = 80
    slots_filled = 81
    restring = 82
    custom = 83
    protected_ = 84
    norandom = 85
    throw_ = 86
    hot = 87
    purge = 88
    ice = 89
    duplicate = 90
    mature = 91
    cardcase = 92
    nopickup = 93
    nosteal = 94
    count_ = 95


container_bits: Final = name_table(
    (
        "CLOSEABLE",
        "PICKPROOF",
        "CLOSED",
        "LOCKED",
    )
)


class container_flag(flag_family):
    closeable = 0
    pickproof = 1
    closed = 2
    locked = 3
    count_ = 4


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
flag_traits(body_part, equipment_types)
flag_traits(wear_flag, wear_bits)
flag_traits(extra_flag, extra_bits)
flag_traits(container_flag, container_bits)

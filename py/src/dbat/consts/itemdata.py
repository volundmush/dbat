"""The C++'s dbat/consts/itemdata.hpp: the flag families are dbat.flags.GameFlag classes (PORT_HISTORY.md §8.5)."""

from __future__ import annotations

from typing import Final

from dbat.flags import GameFlag
from dbat.game_enum import GameEnum

__all__ = [
    "NUM_OBJ_VAL_POSITIONS",
    "VAL_ALL_HEALTH",
    "VAL_ALL_MATERIAL",
    "VAL_ALL_MAXHEALTH",
    "VAL_ARMOR_APPLYAC",
    "VAL_ARMOR_CHECK",
    "VAL_ARMOR_MAXDEXMOD",
    "VAL_ARMOR_SKILL",
    "VAL_ARMOR_SPELLFAIL",
    "VAL_BOARD_ERASE",
    "VAL_BOARD_READ",
    "VAL_BOARD_WRITE",
    "VAL_CONTAINER_CAPACITY",
    "VAL_CONTAINER_CORPSE",
    "VAL_CONTAINER_FLAGS",
    "VAL_CONTAINER_KEY",
    "VAL_CONTAINER_OWNER",
    "VAL_CONTROL_ENGINE",
    "VAL_CONTROL_FUEL",
    "VAL_CONTROL_FUEL_TICKS",
    "VAL_CONTROL_VEHICLE",
    "VAL_CORPSE_HEAD",
    "VAL_CORPSE_LARM",
    "VAL_CORPSE_LLEG",
    "VAL_CORPSE_RARM",
    "VAL_CORPSE_RLEG",
    "VAL_DOOR_DCHIDE",
    "VAL_DOOR_DCLOCK",
    "VAL_DRINKCON_CAPACITY",
    "VAL_DRINKCON_HOWFULL",
    "VAL_DRINKCON_LIQUID",
    "VAL_DRINKCON_POISON",
    "VAL_FISHPOLE_BAIT",
    "VAL_FOOD_EXPBONUS",
    "VAL_FOOD_FOODVAL",
    "VAL_FOOD_MAXFOODVAL",
    "VAL_FOOD_POISON",
    "VAL_FOOD_PSBONUS",
    "VAL_GROWTH",
    "VAL_HATCH_DEST",
    "VAL_HATCH_FLAGS",
    "VAL_HATCH_KEY",
    "VAL_HATCH_OUTSIDE",
    "VAL_HATCH_SPOT",
    "VAL_KEY_KEYCODE",
    "VAL_LIGHT_HOURS",
    "VAL_LIGHT_TIME",
    "VAL_MATGOAL",
    "VAL_MATURITY",
    "VAL_MAXMATURE",
    "VAL_MONEY_SIZE",
    "VAL_NOTE_HEALTH",
    "VAL_NOTE_LANGUAGE",
    "VAL_NOTE_MAXHEALTH",
    "VAL_OTHER_GRADE",
    "VAL_OTHER_INK",
    "VAL_PORTAL_APPEAR",
    "VAL_PORTAL_DEST",
    "VAL_PORTAL_FLAGS",
    "VAL_PORTAL_HEALTH",
    "VAL_PORTAL_KEY",
    "VAL_PORTAL_MAXHEALTH",
    "VAL_POTION_LEVEL",
    "VAL_POTION_SPELL1",
    "VAL_POTION_SPELL2",
    "VAL_POTION_SPELL3",
    "VAL_SCROLL_LEVEL",
    "VAL_SCROLL_SPELL1",
    "VAL_SCROLL_SPELL2",
    "VAL_SCROLL_SPELL3",
    "VAL_SOILQ",
    "VAL_STAFF_CHARGES",
    "VAL_STAFF_LEVEL",
    "VAL_STAFF_MAXCHARGES",
    "VAL_STAFF_SPELL",
    "VAL_TRAP_HITPOINTS",
    "VAL_TRAP_SPELL",
    "VAL_VEHICLE_APPEAR",
    "VAL_VEHICLE_FLAGS",
    "VAL_VEHICLE_KEY",
    "VAL_VEHICLE_ROOM",
    "VAL_WAND_CHARGES",
    "VAL_WAND_LEVEL",
    "VAL_WAND_MAXCHARGES",
    "VAL_WAND_SPELL",
    "VAL_WATERLEVEL",
    "VAL_WEAPON_CRITRANGE",
    "VAL_WEAPON_CRITTYPE",
    "VAL_WEAPON_DAMDICE",
    "VAL_WEAPON_DAMSIZE",
    "VAL_WEAPON_DAMTYPE",
    "VAL_WEAPON_SKILL",
    "VAL_WINDOW_FLAGS",
    "VAL_WINDOW_KEY",
    "VAL_WINDOW_UNUSED1",
    "VAL_WINDOW_UNUSED4",
    "VAL_WORN_LEVEL",
    "BodyPart",
    "ContainerFlag",
    "ExtraFlag",
    "ItemType",
    "WearFlag",
    "WearSlot",
]


NUM_OBJ_VAL_POSITIONS: Final = 16
VAL_ALL_HEALTH: Final = 4
VAL_ALL_MAXHEALTH: Final = 5
VAL_ALL_MATERIAL: Final = 7
VAL_LIGHT_TIME: Final = 0
VAL_LIGHT_HOURS: Final = 2
VAL_SCROLL_LEVEL: Final = 0
VAL_SCROLL_SPELL1: Final = 1
VAL_SCROLL_SPELL2: Final = 2
VAL_SCROLL_SPELL3: Final = 3
VAL_WAND_LEVEL: Final = 0
VAL_WAND_MAXCHARGES: Final = 1
VAL_WAND_CHARGES: Final = 2
VAL_WAND_SPELL: Final = 3
VAL_STAFF_LEVEL: Final = 0
VAL_STAFF_MAXCHARGES: Final = 1
VAL_STAFF_CHARGES: Final = 2
VAL_STAFF_SPELL: Final = 3
VAL_WEAPON_SKILL: Final = 0
VAL_WEAPON_DAMDICE: Final = 1
VAL_WEAPON_DAMSIZE: Final = 2
VAL_WEAPON_DAMTYPE: Final = 3
VAL_ARMOR_APPLYAC: Final = 0
VAL_ARMOR_SKILL: Final = 1
VAL_ARMOR_MAXDEXMOD: Final = 2
VAL_ARMOR_CHECK: Final = 3
VAL_ARMOR_SPELLFAIL: Final = 6
VAL_POTION_LEVEL: Final = 0
VAL_POTION_SPELL1: Final = 1
VAL_POTION_SPELL2: Final = 2
VAL_POTION_SPELL3: Final = 3
VAL_TRAP_SPELL: Final = 0
VAL_TRAP_HITPOINTS: Final = 1
VAL_CONTAINER_CAPACITY: Final = 0
VAL_CONTAINER_FLAGS: Final = 1
VAL_CONTAINER_KEY: Final = 2
VAL_CONTAINER_CORPSE: Final = 3
VAL_CONTAINER_OWNER: Final = 8
VAL_NOTE_LANGUAGE: Final = 0
VAL_NOTE_HEALTH: Final = 4
VAL_NOTE_MAXHEALTH: Final = 5
VAL_DRINKCON_CAPACITY: Final = 0
VAL_DRINKCON_HOWFULL: Final = 1
VAL_DRINKCON_LIQUID: Final = 2
VAL_DRINKCON_POISON: Final = 3
VAL_KEY_KEYCODE: Final = 2
VAL_FOOD_FOODVAL: Final = 0
VAL_FOOD_MAXFOODVAL: Final = 1
VAL_FOOD_PSBONUS: Final = 2
VAL_FOOD_POISON: Final = 3
VAL_FOOD_EXPBONUS: Final = 6
VAL_MONEY_SIZE: Final = 0
VAL_VEHICLE_ROOM: Final = 0
VAL_VEHICLE_APPEAR: Final = 3
VAL_HATCH_DEST: Final = 0
VAL_HATCH_FLAGS: Final = 1
VAL_WINDOW_UNUSED1: Final = 0
VAL_WINDOW_UNUSED4: Final = 3
VAL_PORTAL_DEST: Final = 0
VAL_PORTAL_APPEAR: Final = 3
VAL_PORTAL_HEALTH: Final = 4
VAL_PORTAL_MAXHEALTH: Final = 5
VAL_BOARD_READ: Final = 0
VAL_BOARD_WRITE: Final = 1
VAL_BOARD_ERASE: Final = 2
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
VAL_WEAPON_CRITTYPE: Final = 6
VAL_WEAPON_CRITRANGE: Final = 8
VAL_WORN_LEVEL: Final = 0
VAL_OTHER_GRADE: Final = 0
VAL_OTHER_INK: Final = 6
VAL_VEHICLE_FLAGS: Final = 1
VAL_VEHICLE_KEY: Final = 2
VAL_HATCH_KEY: Final = 2
VAL_HATCH_OUTSIDE: Final = 3
VAL_HATCH_SPOT: Final = 6
VAL_WINDOW_FLAGS: Final = 1
VAL_WINDOW_KEY: Final = 2
VAL_CONTROL_VEHICLE: Final = 0
VAL_CONTROL_ENGINE: Final = 1
VAL_CONTROL_FUEL: Final = 2
VAL_CONTROL_FUEL_TICKS: Final = 3
VAL_PORTAL_FLAGS: Final = 1
VAL_PORTAL_KEY: Final = 2
VAL_FISHPOLE_BAIT: Final = 0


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


class ItemType(GameEnum):
    """What an object is, which says what its values mean. A member is `NAME = id, label`."""

    UNDEFINED = 0, "UNDEFINED"
    LIGHT = 1, "LIGHT"
    SCROLL = 2, "SCROLL"
    WAND = 3, "WAND"
    STAFF = 4, "STAFF"
    WEAPON = 5, "WEAPON"
    FIRE_WEAPON = 6, "FIRE WEAPON"
    CAMPFIRE = 7, "CAMPFIRE"
    TREASURE = 8, "TREASURE"
    ARMOR = 9, "ARMOR"
    SENSU = 10, "SENSU"
    WORN = 11, "WORN"
    OTHER = 12, "OTHER"
    TRASH = 13, "TRASH"
    TRAP = 14, "TRAP"
    CONTAINER = 15, "CONTAINER"
    NOTE = 16, "NOTE"
    DRINK_CONTAINER = 17, "LIQCONTAINER"
    KEY = 18, "KEY"
    FOOD = 19, "FOOD"
    MONEY = 20, "MONEY"
    PEN = 21, "PEN"
    BOAT = 22, "BOAT"
    FOUNTAIN = 23, "FOUNTAIN"
    VEHICLE = 24, "VEHICLE"
    HATCH = 25, "HATCH"
    WINDOW = 26, "WINDOW"
    CONTROL = 27, "CONTROL"
    PORTAL = 28, "PORTAL"
    SPELLBOOK = 29, "SPELLBOOK"
    BOARD = 30, "BOARD"
    CHAIR = 31, "CHAIR"
    BED = 32, "BED"
    YUM = 33, "YUM"
    PLANT = 34, "PLANT"
    FISHING_POLE = 35, "FISHINGPOLE"
    FISH_BAIT = 36, "FISHBAIT"


class WearSlot(GameEnum):
    """Where a thing is worn. A member is `NAME = id, label, shown`: shown is the column
    before it in a list of equipment."""

    shown: str

    def __init__(self, id: int, label: str, shown: str) -> None:
        self.shown = shown

    LIGHT = 0, "Used as light", "@c<@CUsed Somewhere     @c>@n "
    FINGER_RIGHT = 1, "Worn on right finger", "@c<@CWorn On Finger     @c>@n "
    FINGER_LEFT = 2, "Worn on left finger", "@c<@CWorn On Finger     @c>@n "
    NECK_1 = 3, "First worn around Neck", "@c<@CWorn Around Neck   @c>@n "
    NECK_2 = 4, "Second worn around Neck", "@c<@CWorn Around Neck   @c>@n "
    BODY = 5, "Worn on body", "@c<@CWorn On Body       @c>@n "
    HEAD = 6, "Worn on head", "@c<@CWorn On Head       @c>@n "
    LEGS = 7, "Worn on legs", "@c<@CWorn On Legs       @c>@n "
    FEET = 8, "Worn on feet", "@c<@CWorn On Feet       @c>@n "
    HANDS = 9, "Worn on hands", "@c<@CWorn On Hands      @c>@n "
    ARMS = 10, "Worn on arms", "@c<@CWorn On Arms       @c>@n "
    SHIELD = 11, "Worn as shield", "@c<@CWorn Somewhere     @c>@n "
    ABOUT = 12, "Worn about body", "@c<@CWorn About Body    @c>@n "
    WAIST = 13, "Worn around waist", "@c<@CWorn About Waist   @c>@n "
    WRIST_RIGHT = 14, "Worn around right wrist", "@c<@CWorn Around Wrist  @c>@n "
    WRIST_LEFT = 15, "Worn around left wrist", "@c<@CWorn Around Wrist  @c>@n "
    WIELD = 16, "Wielded", "@c<@CWielded            @c>@n "
    OFFHAND = 17, "Held", "@c<@COffhand            @c>@n "
    BACKPACK = 18, "Worn on back", "@c<@CWorn On Back       @c>@n "
    EAR_RIGHT = 19, "Worn in ear", "@c<@CWorn In Ear        @c>@n "
    EAR_LEFT = 20, "Worn in ear", "@c<@CWorn In Ear        @c>@n "
    SHOULDERS = 21, "Worn on shoulders", "@c<@CWorn On Shoulders  @c>@n "
    EYE = 22, "Worn on eye", "@c<@CWorn On Eye        @c>@n "

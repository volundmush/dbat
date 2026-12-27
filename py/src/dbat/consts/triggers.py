"""The C++'s dbat/consts/triggers.hpp: the flag families are dbat.flags.GameFlag classes (PORT_HISTORY.md §8.5)."""

from __future__ import annotations

from enum import Enum, auto
from typing import Final

from dbat.flags import GameFlag
from dbat.game_enum import GameEnum
from dbat.vnum import mob_vnum

__all__ = [
    "DG_CASTER_PROXY",
    "DG_SPELL_LEVEL",
    "MAX_SCRIPT_DEPTH",
    "MOB_ID_BASE",
    "MOB_ID_MAX",
    "OBJ_ID_BASE",
    "OBJ_ID_MAX",
    "ROOM_ID_BASE",
    "SCRIPT_ERROR_CODE",
    "TRIG_NEW",
    "TRIG_RESTART",
    "UID_CHAR",
    "Consume",
    "MobTrig",
    "ObjTrig",
    "OcmdWhere",
    "ScriptType",
    "WldTrig",
]


class Consume(Enum):
    """How an object is consumed, for its consume triggers."""

    EAT = auto()
    DRINK = auto()
    QUAFF = auto()


TRIG_NEW: Final = 0
TRIG_RESTART: Final = 1
ROOM_ID_BASE: Final = 1050000
OBJ_ID_BASE: Final = 1300000
MOB_ID_BASE: Final = 1073741824
OBJ_ID_MAX: Final = 1073741823
MOB_ID_MAX: Final = 2147483647
DG_CASTER_PROXY: Final = mob_vnum(1)
DG_SPELL_LEVEL: Final = 25
MAX_SCRIPT_DEPTH: Final = 10
SCRIPT_ERROR_CODE: Final = -9999999


UID_CHAR: Final = 35  # '#': a UID is written as a place is (#R300), Python's own (the C++'s was '}')


class MobTrig(GameFlag):
    """dbat/consts/triggers.hpp"""

    GLOBAL = 0, "Global", ""
    RANDOM = 1, "Random", "checked randomly"
    COMMAND = 2, "Command", "character types a command"
    SPEECH = 3, "Speech", "a char says a word/phrase"
    ACT = 4, "Act", "word or phrase sent to act"
    DEATH = 5, "Death", "character dies"
    GREET = 6, "Greet", "something enters room seen"
    GREET_ALL = 7, "Greet-All", "anything enters room"
    ENTRY = 8, "Entry", "the mob enters a room"
    RECEIVE = 9, "Receive", "character is given obj"
    FIGHT = 10, "Fight", "each pulse while fighting"
    HITPRCNT = 11, "HitPrcnt", "fighting and below some hp"
    BRIBE = 12, "Bribe", "coins are given to mob"
    LOAD = 13, "Load", "the mob is loaded"
    MEMORY = 14, "Memory", "mob see's someone remembered"
    CAST = 15, "Cast", "mob targetted by spell"
    LEAVE = 16, "Leave", "someone leaves room seen"
    DOOR = 17, "Door", "door manipulated in room"
    TIME = 19, "Time", "trigger based on game hour"


class ObjTrig(GameFlag):
    """dbat/consts/triggers.hpp"""

    GLOBAL = 0, "Global", ""
    RANDOM = 1, "Random", "checked randomly"
    COMMAND = 2, "Command", "character types a command"
    TIMER = 5, "Timer", "item's timer expires"
    GET = 6, "Get", "item is picked up"
    DROP = 7, "Drop", "character trys to drop obj"
    GIVE = 8, "Give", "character trys to give obj"
    WEAR = 9, "Wear", "character trys to wear obj"
    REMOVE = 11, "Remove", "character trys to remove obj"
    LOAD = 13, "Load", "the object is loaded"
    CAST = 15, "Cast", "object targetted by spell"
    LEAVE = 16, "Leave", "someone leaves room seen"
    CONSUME = 18, "Consume", "char tries to eat/drink obj"
    TIME = 19, "Time", "trigger based on game hour"


class WldTrig(GameFlag):
    """dbat/consts/triggers.hpp"""

    GLOBAL = 0, "Global", ""
    RANDOM = 1, "Random", "checked randomly"
    COMMAND = 2, "Command", "character types a command"
    SPEECH = 3, "Speech", "a char says word/phrase"
    RESET = 5, "Zone Reset", "zone has been reset"
    ENTER = 6, "Enter", "character enters room"
    DROP = 7, "Drop", "something dropped in room"
    CAST = 15, "Cast", "spell cast in room"
    LEAVE = 16, "Leave", "character leaves the room"
    DOOR = 17, "Door", "door manipulated in room"
    TIME = 19, "Time", "trigger based on game hour"


class OcmdWhere(GameFlag):
    """dbat/consts/triggers.hpp"""

    EQUIP = 0, "EQUIP", "obj must be in char's equip"
    INVEN = 1, "INVEN", "obj must be in char's inven"
    ROOM = 2, "ROOM", "obj must be in char's room"


class ScriptType(GameEnum):
    """What a trigger is for."""

    MOB = 0, "mob"
    OBJECT = 1, "obj"
    ROOM = 2, "room"

"""Generated from dbat/consts/triggers.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.c_enum import c_enum
from dbat.flag_set import flag_family, flag_traits
from dbat.name_table import name_table
from dbat.vnum import mob_vnum

__all__ = [
    "DG_CASTER_PROXY",
    "DG_SPELL_LEVEL",
    "LEGACY_MOB_ID_BASE",
    "MAX_SCRIPT_DEPTH",
    "MOB_ID_BASE",
    "MOB_ID_MAX",
    "MOB_TRIGGER",
    "OBJ_ID_BASE",
    "OBJ_ID_MAX",
    "OBJ_TRIGGER",
    "PLAYER_ID_MAX",
    "ROOM_ID_BASE",
    "SCRIPT_ERROR_CODE",
    "TRIG_NEW",
    "TRIG_RESTART",
    "UID_CHAR",
    "WLD_TRIGGER",
    "consume_cmd",
    "dg_gods",
    "mob_trig",
    "obj_trig",
    "ocmd_bits",
    "ocmd_where",
    "otrig_types",
    "trig_types",
    "wld_trig",
    "wtrig_types",
]

MOB_TRIGGER: Final = 0
OBJ_TRIGGER: Final = 1
WLD_TRIGGER: Final = 2
trig_types: Final = name_table(
    (
        "Global",
        "Random",
        "Command",
        "Speech",
        "Act",
        "Death",
        "Greet",
        "Greet-All",
        "Entry",
        "Receive",
        "Fight",
        "HitPrcnt",
        "Bribe",
        "Load",
        "Memory",
        "Cast",
        "Leave",
        "Door",
        "UNUSED",
        "Time",
    )
)


class mob_trig(flag_family):
    global_ = 0
    random = 1
    command = 2
    speech = 3
    act = 4
    death = 5
    greet = 6
    greet_all = 7
    entry = 8
    receive = 9
    fight = 10
    hitprcnt = 11
    bribe = 12
    load = 13
    memory = 14
    cast = 15
    leave = 16
    door = 17
    time = 19
    count_ = 20


otrig_types: Final = name_table(
    (
        "Global",
        "Random",
        "Command",
        "UNUSED",
        "UNUSED",
        "Timer",
        "Get",
        "Drop",
        "Give",
        "Wear",
        "UNUSED",
        "Remove",
        "UNUSED",
        "Load",
        "UNUSED",
        "Cast",
        "Leave",
        "UNUSED",
        "Consume",
        "Time",
    )
)


class obj_trig(flag_family):
    global_ = 0
    random = 1
    command = 2
    timer = 5
    get = 6
    drop = 7
    give = 8
    wear = 9
    remove = 11
    load = 13
    cast = 15
    leave = 16
    consume = 18
    time = 19
    count_ = 20


wtrig_types: Final = name_table(
    (
        "Global",
        "Random",
        "Command",
        "Speech",
        "UNUSED",
        "Zone Reset",
        "Enter",
        "Drop",
        "UNUSED",
        "UNUSED",
        "UNUSED",
        "UNUSED",
        "UNUSED",
        "UNUSED",
        "UNUSED",
        "Cast",
        "Leave",
        "Door",
        "UNUSED",
        "Time",
    )
)


class wld_trig(flag_family):
    global_ = 0
    random = 1
    command = 2
    speech = 3
    reset = 5
    enter = 6
    drop = 7
    cast = 15
    leave = 16
    door = 17
    time = 19
    count_ = 20


ocmd_bits: Final = name_table(
    (
        "EQUIP",
        "INVEN",
        "ROOM",
    )
)


class ocmd_where(flag_family):
    equip = 0
    inven = 1
    room = 2
    count_ = 3


class consume_cmd(c_enum):
    eat = 1
    drink = 2
    quaff = 3


TRIG_NEW: Final = 0
TRIG_RESTART: Final = 1
PLAYER_ID_MAX: Final = 50000
ROOM_ID_BASE: Final = 1050000
OBJ_ID_BASE: Final = 1300000
MOB_ID_BASE: Final = 1073741824
OBJ_ID_MAX: Final = 1073741823
MOB_ID_MAX: Final = 2147483647
LEGACY_MOB_ID_BASE: Final = 50000
DG_CASTER_PROXY: Final = mob_vnum(1)
DG_SPELL_LEVEL: Final = 25
MAX_SCRIPT_DEPTH: Final = 10
SCRIPT_ERROR_CODE: Final = -9999999


class dg_gods(c_enum):
    refuse = 0
    allow = 1


UID_CHAR: Final = 125
flag_traits(mob_trig, trig_types)
flag_traits(obj_trig, otrig_types)
flag_traits(wld_trig, wtrig_types)
flag_traits(ocmd_where, ocmd_bits)

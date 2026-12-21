"""Script fields (PORT_HISTORY.md §8.9): Character, Object and Room each have their table, entity.script_field() reads
it, and every field that is a path names a field the entity has."""

from __future__ import annotations

import dbat.dg.fields  # noqa: F401  # pyright: ignore[reportUnusedImport] - fills the tables
from dbat.consts import ScriptType
from dbat.dg.fields import FieldReader
from dbat.entities import Character, Object, Room
from dbat.entities.field_paths import get_path
from dbat.entities.game_world import game_world_create
from dbat.vnum import room_vnum

CHAR = """
aaaaa affect alias align bank canbeseen carry cha clan class con dead death dex drag drunk eq exp fighting
flying follower global gold has_item heshe himher hisher hitp hunger id int inventory is_killer is_pc is_thief
level mana master maxhitp maxmana maxmove move name next_in_room plr pos prac pref race room rpp sex size
skill skillset str thirst tnl varexists vnum weight wis zenni
"""
OBJ = """
affects carried_by contents cost cost_per_day count extra has_in health id is_inroom is_pc itemflag level name
next_in_list room setaffects setextra shortdesc size timer type val0 val1 val2 val3 val4 val5 val6 val7 vnum
weight worn_by
"""
ROOM = """
contents fishing gravity id name people planet roomflag sector vnum weather zonename zonenumber north east south west
up down northwest northeast southwest southeast inside outside
"""


def test_the_tables() -> None:
    assert sorted(Character.SCRIPT_FIELDS.names()) == sorted(CHAR.split())
    assert sorted(Object.SCRIPT_FIELDS.names()) == sorted(OBJ.split())
    assert sorted(Room.SCRIPT_FIELDS.names()) == sorted(ROOM.split())


def test_paths_resolve() -> None:
    g = game_world_create()
    for entity in (Character(g), Object(g), Room(g)):
        paths = type(entity).SCRIPT_FIELDS.paths()
        assert paths
        for name, path in paths.items():
            assert isinstance(get_path(entity, path), (str, int)), (type(entity).__name__, name, path)


def test_read_through_the_method() -> None:
    g = game_world_create()
    obj = Object(g)
    obj.weight, obj.timer, obj.name = 12, 3, "a sword"
    reader = FieldReader(obj, None, ScriptType.OBJECT)
    assert obj.script_field("WEIGHT", "", reader) == "12"  # names without regard to case
    assert obj.script_field("timer", "", reader) == "3"
    assert obj.script_field("name", "", reader) == "a sword"
    assert obj.script_field("weight", "5", reader) == "17"  # an argument changes it
    room = Room(g)
    room.number, room.gravity = room_vnum(300), 10  # (room 0 is the void, whose fields are the globals)
    assert room.script_field("gravity", "", FieldReader(room, None, ScriptType.ROOM)) == "10"

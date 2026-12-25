"""Script fields (PORT_HISTORY.md §8.9): Character, Object and Room each have their table, entity.script_field() reads
it, and every field that is a path names a field the entity has."""

from __future__ import annotations

import dbat.dg.fields  # noqa: F401  # pyright: ignore[reportUnusedImport] - fills the tables
from dbat.consts import AdminLevel, Direction, ScriptType, Sector
from dbat.dg.fields import FieldReader
from dbat.entities import Character, Object, Room
from dbat.entities.areas import Area, Coordinates, Shape
from dbat.entities.field_paths import get_path
from dbat.entities.game_world import game_world_create
from dbat.vnum import room_vnum, zone_vnum

CHAR = """
aaaaa affect alias align bank canbeseen carry cha clan class con dead death dex drag drunk eq exp fighting
flying follower global gold has_item heshe himher hisher hitp hunger id int inventory is_killer is_pc is_thief
level mana master maxhitp maxmana maxmove move name next_in_room place plr pos prac pref race room rpp sex size
skill skillset str thirst tnl varexists vnum weight wis zenni
"""
OBJ = """
affects carried_by contents cost cost_per_day count extra has_in health id is_inroom is_pc itemflag level name
next_in_list place room setaffects setextra shortdesc size timer type val0 val1 val2 val3 val4 val5 val6 val7 vnum
weight worn_by
"""
ROOM = """
contents fishing gravity id name people place planet roomflag sector vnum weather zonename zonenumber north east south
west up down northwest northeast southwest southeast inside outside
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


def test_place_is_where_it_is_as_a_place_is_written() -> None:
    """place: a room's "#R300", or a tile's "#A2:0:1:0", for someone, something (or whoever has it), or a room; what
    the migration compares with a room made into a tile (dbat/migrate/rewrite.py)"""
    from dbat.harness import th

    g = th.th_boot_at(0)
    try:
        ch = th.th_player(g, "Placed", AdminLevel.MORTAL)
        sword = g.read_object(next(iter(g.object_prototypes.vnums())))
        assert sword is not None
        ch.inventory.add(sword)
        ch.put_at(g.at(300))
        room = g.at(300).room
        assert room is not None
        assert room.script_field("place", "", FieldReader(room, None, ScriptType.ROOM)) == "#R300"
        assert ch.script_field("place", "", FieldReader(ch, None, ScriptType.MOB)) == "#R300"
        assert sword.script_field("place", "", FieldReader(sword, None, ScriptType.OBJECT)) == "#R300"
        field = Shape(reach={Direction.NORTH: 1}, sector=Sector.FIELD, name="A field", description="Grass.\r\n")
        g.areas[2] = Area(
            g, number=2, name="Test", zone_number=zone_vnum(3), shapes=[field], destination=Coordinates(0, 0, 0)
        )
        tile = g.find_location("#A2:0:1:0")
        assert tile is not None
        ch.put_at(tile)
        assert ch.script_field("place", "", FieldReader(ch, None, ScriptType.MOB)) == "#A2:0:1:0"
        assert sword.script_field("place", "", FieldReader(sword, None, ScriptType.OBJECT)) == "#A2:0:1:0"
    finally:
        th.th_shutdown(g)

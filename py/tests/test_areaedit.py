"""areaedit and arealist (olc/areaedit.py): making and editing an Area, its Shapes and its overrides, saving it, and
what happens to someone on a tile an edit takes away."""

from __future__ import annotations

import os
from collections.abc import Iterator

import pytest

from dbat.commands.table import commands_table
from dbat.consts import AdminLevel, ConnectionState, Direction, ExitFlag, RoomFlag, Sector
from dbat.entities import Character
from dbat.entities.areas import Area, Coordinates, Shape, ShapeKind, TileOverride
from dbat.entities.game_world import game_world_create
from dbat.harness import th
from dbat.storage.world import load_areas
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.vnum import obj_vnum, zone_vnum

C = Coordinates
N, E, S, W = Direction.NORTH, Direction.EAST, Direction.SOUTH, Direction.WEST


@pytest.fixture
def g() -> Iterator[GameWorld]:
    world = th.th_boot_at(1_800_000_000)
    yield world
    th.th_shutdown(world)


def _builder(g: GameWorld, name: str = "Mason", level: AdminLevel = AdminLevel.IMPLEMENTOR) -> Character:
    ch = th.th_player(g, name, level)
    ch.leave()
    ch.put_at(g.at(300))
    th.th_take_output(ch)
    return ch


def _typed(ch: Character, *lines: str) -> str:
    th.th_take_output(ch)
    for line in lines:
        th.th_type(ch, line)
    return th.th_output(ch)


def _field(g: GameWorld) -> Area:
    """Area 5 of zone 4: a 3 by 3 field, and an override at (5, 0, 0), its destination."""
    area = Area(g, number=5, name="Field", zone_number=zone_vnum(4), destination=C(5, 0, 0))
    area.shapes = [Shape(reach={N: 1, E: 1, S: 1, W: 1}, sector=Sector.FIELD, name="A field")]
    area.overrides[C(5, 0, 0)] = TileOverride(name="A lone rock")
    g.areas[5] = area
    g.next_area = 6
    return area


def test_a_new_area_made_and_saved(g: GameWorld) -> None:
    ch = _builder(g)
    first = g.next_area
    _typed(ch, "areaedit new 4")
    assert nn(ch.desc).state == ConnectionState.AREAEDIT and first not in g.areas  # not in the world until saved
    _typed(ch, "1", "Meadow", "3", "Grass", "5", "2", "6", "1", "0", "7", "1:1:0")
    _typed(ch, "s", "a", "1", "2", "0:0:0", "3", "2 3 2 2 0 0", "4", "3", "6", "A meadow", "q", "q")
    _typed(ch, "o", "n", "1:0:0", "2", "A well", "4", "o", "7", "0", "5", "20")
    _typed(ch, "7", "east", "1", "300", "4", "5", "gate", "6", "12", "7", "2", "0", "q", "q", "q")
    out = _typed(ch, "q", "y")
    assert f"Area {first} saved to disk." in out and nn(ch.desc).state == ConnectionState.PLAYING
    area = g.areas[first]
    assert (area.name, area.tile_name, area.sector, area.zone_number) == ("Meadow", "Grass", Sector.FIELD, zone_vnum(4))
    assert area.flags == RoomFlag.DARK and area.destination == C(1, 1, 0) and g.next_area == first + 1
    (shape,) = area.shapes
    assert shape.kind is ShapeKind.ROUND and shape.reach == {N: 2, E: 3, S: 2, W: 2}
    assert (shape.priority, shape.name, shape.sector) == (3, "A meadow", Sector.FIELD)
    well = area.overrides[C(1, 0, 0)]
    assert (well.name, well.flags, well.gravity) == ("A well", RoomFlag.NOTRACK, 20)
    gate = nn(well.exits[E])
    assert gate.to_room == g.at(300) and gate.keyword == "gate" and gate.key == obj_vnum(12)
    assert gate.exit_info == ExitFlag.ISDOOR | ExitFlag.SECRET
    assert g.tile_at(first, C(1, 0, 0)).name == "A well" and g.tile_at(first, C(-2, 0, 0)).name == "A meadow"
    th.th_world_files(g)
    assert os.path.exists(f"world/areas/{first}.json")
    again = th.th_store(game_world_create())
    load_areas(again)
    assert again.next_area == first + 1 and again.areas[first].overrides[C(1, 0, 0)].name == "A well"


def test_quitting_without_changes_saves_nothing(g: GameWorld) -> None:
    _field(g)
    ch = _builder(g)
    out = _typed(ch, "areaedit 5", "q")
    assert "save" not in out and nn(ch.desc).state == ConnectionState.PLAYING
    assert not os.path.exists("world/areas/5.json")
    _typed(ch, "areaedit 5", "1", "Pasture", "q", "n")
    assert g.areas[5].name == "Field" and not os.path.exists("world/areas/5.json")


def test_a_tile_taken_from_under_someone(g: GameWorld) -> None:
    area = _field(g)
    walker = _builder(g, "Walker", AdminLevel.MORTAL)
    walker.put_at(g.tile_at(5, C(1, 1, 0)))
    thing = nn(g.read_object(obj_vnum(nn(next(iter(g.object_prototypes.vnums())).value))))
    thing.put_at(g.tile_at(5, C(-1, 0, 0)))
    ch = _builder(g)
    _typed(ch, "areaedit 5", "s", "d", "1", "q", "q", "y")
    assert area.shapes == [] and walker.location == g.tile_at(5, C(5, 0, 0))
    assert thing.location == g.tile_at(5, C(5, 0, 0))
    assert "The world shifts around you!" in th.th_output(walker) and "A lone rock" in th.th_output(walker)
    assert set(area.tiles) == {C(5, 0, 0)}


def test_an_override_here_and_areaedit_alone(g: GameWorld) -> None:
    area = _field(g)
    ch = _builder(g)
    assert "Usage: areaedit" in _typed(ch, "areaedit")
    ch.leave()
    ch.put_at(g.tile_at(5, C(-1, 1, 0)))
    _typed(ch, "areaedit", "o", "n", "here", "1", "12", "q", "q", "q", "y")
    assert area.overrides[C(-1, 1, 0)].sector is Sector.DESERT
    assert ch.location.sector_type is Sector.DESERT
    _typed(ch, "areaedit 5", "o", "d", "1", "q", "q", "y")  # the first, in coordinate order
    assert C(-1, 1, 0) not in area.overrides and ch.location.sector_type is Sector.FIELD


def test_an_override_blocks_and_works_exits_out_again(g: GameWorld) -> None:
    _field(g)
    ch = _builder(g)
    _typed(ch, "areaedit 5", "o", "n", "0:0:0", "7", "north", "2", "q", "q", "q", "q", "y")
    assert g.tile_at(5, C(0, 0, 0)).exit(N) is None
    _typed(ch, "areaedit 5", "o", "n", "0:0:0", "7", "north", "3", "q", "q", "q", "q", "y")
    assert nn(g.tile_at(5, C(0, 0, 0)).exit(N)).to_room == g.tile_at(5, C(0, 1, 0))


def test_who_may_edit(g: GameWorld) -> None:
    _field(g)
    ch = _builder(g, "Novice", AdminLevel.BUILDER)
    ch.olc_zone = zone_vnum(3)
    refused = "You do not have permission to edit zone 4.  Try zone 3.\r\n"
    assert _typed(ch, "areaedit 5") == refused and _typed(ch, "areaedit new 4") == refused
    assert nn(ch.desc).state == ConnectionState.PLAYING
    assert "There is no Area of that number." in _typed(_builder(g), "areaedit 99")
    assert _typed(_builder(g, "Plain", AdminLevel.MORTAL), "areaedit 5") == "Huh!?!\r\n"


def test_one_builder_at_a_time(g: GameWorld) -> None:
    _field(g)
    first, second = _builder(g), _builder(g, "Other")
    _typed(first, "areaedit 5")
    assert "currently being edited" in _typed(second, "areaedit 5")
    _typed(first, "q")


def test_arealist(g: GameWorld) -> None:
    _field(g)
    ch = _builder(g)
    g.tile_at(5, C(0, 0, 0)).place  # noqa: B018 (one tile in play)
    out = _typed(ch, "arealist")
    assert "Field" in out and "    5     4" in th.th_mask_script_context(out).replace("@g", "").replace("@n", "")
    assert "No Areas found." in _typed(ch, "arealist 3")


def test_are_is_still_arena() -> None:
    table = commands_table()
    found = table.find(None, "are")
    assert found is not None and found.entry.name == "arena"
    found = table.find(None, "areae")
    assert found is not None and found.entry.name == "areaedit"

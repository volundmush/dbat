"""The game in a tile of an Area (PYTHON_PORT.md, "Places"): going there, walking about, looking, doing things, and
what staff are shown. tests/test_area_play.py holds the same place built of rooms beside it."""

from __future__ import annotations

import re
from collections.abc import Iterator

import pytest

from dbat.consts import AdminLevel, Direction, ExitFlag, PrefFlag, RoomFlag, Sector
from dbat.dg import events
from dbat.entities import Character
from dbat.entities.areas import Area, Coordinates, Shape, TileOverride
from dbat.entities.flags import set_flag
from dbat.entities.room import Exit
from dbat.harness import th
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.vnum import obj_vnum, zone_vnum

C = Coordinates
N, E, S, W = Direction.NORTH, Direction.EAST, Direction.SOUTH, Direction.WEST


@pytest.fixture(scope="module")
def booted() -> Iterator[GameWorld]:
    g = th.th_boot_at(1_800_000_000)
    field = Shape(
        reach={N: 1, E: 1, S: 1, W: 1}, sector=Sector.FIELD, name="A grassy field", description="Grass waves.\r\n"
    )
    area = Area(g, number=2, name="Test", zone_number=zone_vnum(3), shapes=[field], flags=RoomFlag.PEACEFUL)
    door = Exit(keyword="gate", exit_info=ExitFlag.ISDOOR, to_room=g.at(300))
    area.overrides[C(1, 0, 0)] = TileOverride(name="By a gate", exits={E: door})
    g.areas[2] = area
    yield g
    th.th_shutdown(g)


@pytest.fixture
def imm(booted: GameWorld) -> Iterator[Character]:
    ch = th.th_player(booted, "Walker", AdminLevel.IMPLEMENTOR)
    ch.leave()
    ch.put_at(booted.tile_at(2, C(0, 0, 0)))
    yield ch
    ch.leave()
    ch.extract()
    booted.sweep_tiles()


def _plain(text: str) -> str:
    """Without colour codes."""
    return re.sub(r"@.", "", text)


def _typed(ch: Character, line: str) -> str:
    th.th_take_output(ch)
    th.th_type(ch, line)
    return th.th_output(ch)


def test_goto_a_tile_and_its_areas_destination(imm: Character) -> None:
    g = imm.world
    imm.leave()
    imm.put_at(g.at(300))
    assert "A grassy field" in _typed(imm, "goto #A2:-1:1:0")
    assert imm.location == g.tile_at(2, C(-1, 1, 0))
    _typed(imm, "goto #A2")
    assert imm.location == g.tile_at(2, C(0, 0, 0))
    assert "No room exists with that number." in _typed(imm, "goto #A2:5:5:0")
    assert imm.location == g.tile_at(2, C(0, 0, 0))


def test_walking_from_tile_to_tile_and_through_the_gate(imm: Character) -> None:
    g = imm.world
    assert "A grassy field" in _typed(imm, "north")
    assert imm.location == g.tile_at(2, C(0, 1, 0))
    _typed(imm, "southeast")
    assert imm.location == g.tile_at(2, C(1, 0, 0))
    assert "By a gate" in _typed(imm, "look")
    _typed(imm, "close gate")
    assert ExitFlag.CLOSED in nn(imm.location.exit(E)).exit_info
    assert imm.location == g.tile_at(2, C(1, 0, 0)) and "closed" in _typed(imm, "east")
    _typed(imm, "open gate")
    _typed(imm, "east")
    assert imm.location == g.at(300)


def test_the_edge(imm: Character) -> None:
    _typed(imm, "west")
    assert imm.location == imm.world.tile_at(2, C(-1, 0, 0))
    assert "you cannot go that way" in _typed(imm, "west")
    assert imm.location == imm.world.tile_at(2, C(-1, 0, 0))


def test_dropping_and_getting(imm: Character) -> None:
    g = imm.world
    obj = nn(g.read_object(obj_vnum(nn(next(iter(g.object_prototypes.vnums())).value))))
    imm.inventory.add(obj)
    _typed(imm, f"drop {obj.name.split()[0]}")
    assert obj.location == imm.location and list(imm.location.contents) == [obj]
    g.sweep_tiles()
    assert imm.location.place is g.areas[2].tiles[C(0, 0, 0)]  # kept: something lies there
    _typed(imm, f"get {obj.name.split()[0]}")
    assert obj.carried_by is imm
    obj.extract()


def test_staff_are_shown_the_tiles_place(imm: Character) -> None:
    set_flag(imm, PrefFlag.ROOMFLAGS)
    assert "Place: [#A2:0:0:0]" in _plain(_typed(imm, "look"))
    shown = _plain(_typed(imm, "stat room"))
    assert "Place: [#A2:0:0:0]" in shown and "A grassy field" in shown
    assert "Exit east" in shown and "#A2:1:0:0" in shown


def test_building_rooms_isnt_done_from_a_tile(imm: Character) -> None:
    assert "only tunnel from a room" in _typed(imm, "tunnel north 399")
    assert imm.location.exit(N) is not None and nn(imm.location.exit(N)).to_room == imm.world.tile_at(2, C(0, 1, 0))


def test_a_tile_has_no_room_triggers(imm: Character) -> None:
    assert events.enter(imm.location, imm, None)
    assert "only be attached to rooms" in _typed(imm, "attach wtr 1 .")


def test_an_empty_tile_is_forgotten(imm: Character) -> None:
    g = imm.world
    _typed(imm, "north")
    g.sweep_tiles()
    assert C(0, 0, 0) not in g.areas[2].tiles and C(0, 1, 0) in g.areas[2].tiles

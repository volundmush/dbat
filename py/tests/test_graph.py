"""The search for the first step of the shortest way (systems/graph.py find_first_step, for track and hunting mobs):
through rooms and tiles alike, into an Area and out again, past no closed door and through no NOTRACK place; it
keeps where it has been itself, so no room's flags change (the C++ marked rooms BFS_MARK, and OLC saved the marks)."""

from __future__ import annotations

from collections.abc import Iterator
from itertools import pairwise

import pytest

from dbat.consts import RUNTIME_ROOM_FLAGS, Direction, ExitFlag, RoomFlag, SearchResult, Sector
from dbat.entities import Room
from dbat.entities.areas import Area, Coordinates, Shape, TileOverride
from dbat.entities.location import Location
from dbat.entities.room import Exit
from dbat.harness import th
from dbat.storage import world_json
from dbat.structs import GameWorld
from dbat.systems.graph import find_first_step
from dbat.util.asserts import nn
from dbat.vnum import room_vnum, zone_vnum

C = Coordinates
E, W = Direction.EAST, Direction.WEST
# rooms 90000-90002 west to east; 90002 leads east onto Area 2's tile 0:0, a row of five tiles to 4:0, which leads east
# to room 90010
_ROW, _BEYOND = (90000, 90001, 90002), 90010


def _room(g: GameWorld, n: int) -> Room:
    room = Room(g)
    room.number, room.name, room.sector_type, room.zone = room_vnum(n), f"Room {n}", Sector.FIELD, g.zone(zone_vnum(4))
    g.put_room(room)
    return nn(g.room(room.number))  # (the world's own: put_room copies it)


def _join(a: Room, way: Direction, to: Location, back: Direction | None = None) -> None:
    a.set_exit(way, Exit(to_room=to))
    there = to.room
    if back is not None and there is not None:
        there.set_exit(back, Exit(to_room=a.world.at(a.number.value)))


@pytest.fixture
def world() -> Iterator[GameWorld]:
    g = th.th_boot_at(1_800_000_000)
    rooms = [_room(g, n) for n in (*_ROW, _BEYOND)]
    for a, b in pairwise(rooms[:3]):
        _join(a, E, g.at(b.number.value), W)
    area = Area(g, number=2, name="A road", zone_number=zone_vnum(4),
                shapes=[Shape(reach={E: 4}, sector=Sector.CITY, name="On the road")])  # fmt: skip
    area.overrides[C(0, 0, 0)] = TileOverride(exits={W: Exit(to_room=g.at(_ROW[-1]))})
    area.overrides[C(4, 0, 0)] = TileOverride(exits={E: Exit(to_room=g.at(_BEYOND))})
    g.areas[2] = area
    _join(rooms[2], E, g.tile_at(2, C(0, 0, 0)))
    _join(rooms[3], W, g.tile_at(2, C(4, 0, 0)))
    yield g
    th.th_shutdown(g)


def _flags(g: GameWorld) -> dict[int, RoomFlag]:
    return {n.value: room.room_flags for n, room in g.rooms.visit()}


def test_a_search_changes_no_rooms_flags(world: GameWorld) -> None:
    g = world
    before = _flags(g)
    assert find_first_step(g.at(_ROW[0]), g.at(_BEYOND)) is E
    assert find_first_step(g.at(_BEYOND), g.at(_ROW[0])) is W
    assert _flags(g) == before
    assert not any(f & RUNTIME_ROOM_FLAGS for f in before.values())


def test_from_a_room_to_a_tile_and_back(world: GameWorld) -> None:
    g = world
    assert find_first_step(g.at(_ROW[0]), g.tile_at(2, C(3, 0, 0))) is E
    assert find_first_step(g.tile_at(2, C(1, 0, 0)), g.at(_ROW[0])) is W
    assert find_first_step(g.tile_at(2, C(1, 0, 0)), g.tile_at(2, C(3, 0, 0))) is E


def test_across_an_area_without_putting_its_tiles_in_play(world: GameWorld) -> None:
    g = world
    assert find_first_step(g.at(_ROW[0]), g.at(_BEYOND)) is E
    assert g.areas[2].tiles == {}


def test_already_there_and_nowhere(world: GameWorld) -> None:
    g = world
    assert find_first_step(g.tile_at(2, C(2, 0, 0)), g.tile_at(2, C(2, 0, 0))) is SearchResult.ALREADY_THERE
    assert find_first_step(g.at(_ROW[0]), g.tile_at(2, C(9, 0, 0))) is SearchResult.ERROR


def test_not_through_a_notrack_tile(world: GameWorld) -> None:
    g = world
    g.areas[2].overrides[C(2, 0, 0)] = TileOverride(flags=RoomFlag.NOTRACK)
    assert find_first_step(g.at(_ROW[0]), g.at(_BEYOND)) is SearchResult.NO_PATH
    assert find_first_step(g.at(_ROW[0]), g.tile_at(2, C(1, 0, 0))) is E


def test_not_through_a_tile_a_script_made_notrack(world: GameWorld) -> None:
    g = world
    tile = nn(g.tile_at(2, C(2, 0, 0)).place)
    tile.room_flags |= RoomFlag.NOTRACK
    assert find_first_step(g.at(_ROW[0]), g.at(_BEYOND)) is SearchResult.NO_PATH


def test_not_past_a_closed_door_unless_the_settings_say(world: GameWorld) -> None:
    g = world
    door = nn(nn(g.room(room_vnum(_ROW[1]))).exit(E))
    door.exit_info = ExitFlag.ISDOOR | ExitFlag.CLOSED
    g.config_info.play.track_through_doors = False
    assert find_first_step(g.at(_ROW[0]), g.at(_BEYOND)) is SearchResult.NO_PATH
    g.config_info.play.track_through_doors = True
    assert find_first_step(g.at(_ROW[0]), g.at(_BEYOND)) is E


def test_a_rooms_file_drops_the_search_mark(world: GameWorld) -> None:
    g = world
    f = world_json.RoomFile(number=_ROW[0], name="Marked", description="", sector="field", flags=["dark", "bfs_mark"])
    again = Room(g)
    world_json.fill_room(g, again, f)
    assert again.room_flags == RoomFlag.DARK

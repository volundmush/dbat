"""Areas as data (entities/areas.py): what tile is at a coordinate and what it's like, its ways out, and the files."""

from __future__ import annotations

from pathlib import Path

import pytest

from dbat.consts import Direction, ExitFlag, RoomFlag, Sector
from dbat.entities.areas import Area, Coordinates, Shape, ShapeKind, TileOverride
from dbat.entities.game_world import game_world_create
from dbat.entities.room import Exit
from dbat.harness import th
from dbat.load_error import LoadError
from dbat.storage import world_json
from dbat.storage.world import delete_area_file, load_areas, new_area, save_area, save_zone
from dbat.structs import ExtraDescription, GameWorld
from dbat.vnum import obj_vnum, vnum_range, zone_vnum

C = Coordinates
N, E, S, W, U, D = Direction.NORTH, Direction.EAST, Direction.SOUTH, Direction.WEST, Direction.UP, Direction.DOWN


def _area(**kw: object) -> Area:
    return Area(game_world_create(), number=1, name="Test", **kw)  # pyright: ignore[reportArgumentType]


def _box(centre: Coordinates, reach: int, **kw: object) -> Shape:
    return Shape(centre=centre, reach={d: reach for d in (N, E, S, W)}, **kw)  # pyright: ignore[reportArgumentType]


def test_no_default_sector_means_tiles_only_in_shapes_and_overrides() -> None:
    a = _area(shapes=[_box(C(0, 0, 0), 1, sector=Sector.FIELD)])
    a.overrides[C(5, 5, 0)] = TileOverride(name="A lone rock")
    assert a.has_tile(C(1, 1, 0)) and not a.has_tile(C(2, 0, 0)) and not a.has_tile(C(0, 0, 1))
    assert a.has_tile(C(5, 5, 0)) and a.look(C(3, 3, 0)) is None
    lone = a.look(C(5, 5, 0))
    assert lone is not None and lone.name == "A lone rock" and lone.sector is Sector.INSIDE


def test_a_default_sector_has_no_edge() -> None:
    a = _area(sector=Sector.SPACE, tile_name="Space", description="Stars.\r\n")
    far = a.look(C(-9999, 12345, 7))
    assert far is not None and (far.sector, far.name, far.description) == (Sector.SPACE, "Space", "Stars.\r\n")


def test_the_highest_priority_wins_and_the_later_between_equals() -> None:
    low = _box(C(0, 0, 0), 5, sector=Sector.FIELD, name="Field")
    high = _box(C(0, 0, 0), 1, sector=Sector.WATER, name="Pond", priority=2)
    late = _box(C(3, 0, 0), 1, sector=Sector.FOREST, name="Wood")
    a = _area(shapes=[high, low, late])
    assert [nn_look(a, C(x, 0, 0)).name for x in (0, 2, 3, 5)] == ["Pond", "Wood", "Wood", "Field"]
    a.shapes = [late, low, high]  # low is now later than late
    assert nn_look(a, C(3, 0, 0)).name == "Field"


def nn_look(a: Area, at: Coordinates):
    look = a.look(at)
    assert look is not None
    return look


def test_an_override_takes_what_it_doesnt_set_from_the_shape_under_it() -> None:
    hill = _box(C(0, 0, 0), 2, sector=Sector.HILLS, name="Hills", description="Rolling.\r\n", gravity=10,
                flags=RoomFlag.PEACEFUL)  # fmt: skip
    a = _area(shapes=[hill], tile_name="Nothing", description="Nothing.\r\n")
    a.overrides[C(1, 0, 0)] = TileOverride(name="A cairn", extra_descriptions=[ExtraDescription("cairn", "Stones.")])
    t = nn_look(a, C(1, 0, 0))
    assert (t.sector, t.name, t.description, t.gravity, t.flags) == (Sector.HILLS, "A cairn", "Rolling.\r\n", 10,
                                                                    RoomFlag.PEACEFUL)  # fmt: skip
    assert [x.keyword for x in t.extra_descriptions] == ["cairn"]
    plain = _box(C(9, 9, 0), 0, sector=Sector.FIELD)  # no name or description: the Area's
    a.shapes.append(plain)
    assert (nn_look(a, C(9, 9, 0)).name, nn_look(a, C(9, 9, 0)).description) == ("Nothing", "Nothing.\r\n")


def test_a_round_is_rounded() -> None:
    a = _area(shapes=[Shape(kind=ShapeKind.ROUND, reach={N: 3, E: 3, S: 3, W: 3}, sector=Sector.FIELD)])
    assert a.has_tile(C(3, 0, 0)) and a.has_tile(C(2, 2, 0)) and not a.has_tile(C(3, 3, 0))
    assert not a.has_tile(C(0, 0, 1))  # no reach up


def test_ways_out_are_worked_out() -> None:
    a = _area(shapes=[Shape(centre=C(0, 0, 0), reach={N: 1, E: 1, S: 1, W: 1, U: 1}, sector=Sector.FIELD)])
    ways = a.ways(C(0, 0, 0))
    assert set(ways) == set(Direction) - {D, Direction.INSIDE, Direction.OUTSIDE}
    assert ways[Direction.NORTHEAST] == C(1, 1, 0) and ways[U] == C(0, 0, 1)
    corner = a.ways(C(1, 1, 0))
    assert set(corner) == {S, W, Direction.SOUTHWEST, U}


def test_an_override_redirects_blocks_and_adds_in() -> None:
    g = game_world_create()
    a = Area(g, number=1, shapes=[_box(C(0, 0, 0), 1, sector=Sector.FIELD)])
    gate = Exit(keyword="gate", exit_info=ExitFlag.ISDOOR, key=obj_vnum(12), to_room=g.at(300))
    a.overrides[C(0, 0, 0)] = TileOverride(exits={N: None, E: gate, Direction.INSIDE: Exit(to_room=g.at(301))})
    ways = a.ways(C(0, 0, 0))
    assert N not in ways and ways[E] is gate and isinstance(ways[Direction.INSIDE], Exit) and ways[S] == C(0, -1, 0)


def _full(g: GameWorld) -> Area:
    a = Area(g, number=7, name="Full", zone_number=zone_vnum(3), description="Grass.\r\n", tile_name="Meadow",
             sector=Sector.FIELD, flags=RoomFlag.PEACEFUL, destination=C(1, 2, 0))  # fmt: skip
    a.shapes = [
        Shape(
            kind=ShapeKind.ROUND,
            centre=C(4, -2, 0),
            reach={N: 2, E: 3, U: 1},
            priority=1,
            sector=Sector.FOREST,
            name="Wood",
            description="Trees.\r\n",
            flags=RoomFlag(0),
            gravity=5,
        ),
        _box(C(0, 0, 0), 1, sector=Sector.HILLS),
    ]
    door = Exit(general_description="A gate.\r\n", keyword="gate", exit_info=ExitFlag.ISDOOR | ExitFlag.PICKPROOF,
                key=obj_vnum(12), to_room=g.at(300))  # fmt: skip
    a.overrides[C(0, 0, 0)] = TileOverride(name="Gatehouse", exits={N: None, E: door})
    a.overrides[C(-1, 5, 2)] = TileOverride(
        sector=Sector.CITY,
        description="Walls.\r\n",
        flags=RoomFlag.INDOORS,
        gravity=0,
        extra_descriptions=[ExtraDescription("wall", "Stone.\r\n")],
    )
    return a


def test_the_file_reads_back_the_same() -> None:
    g = game_world_create()
    a = _full(g)
    text = world_json.area_dumps(a)
    back = world_json.area_loads(game_world_create(), "7.json", text)
    assert world_json.area_dumps(back) == text
    assert back.overrides[C(0, 0, 0)].exits[N] is None
    gate = back.overrides[C(0, 0, 0)].exits[E]
    assert gate is not None and gate.to_room.vnum is not None and gate.to_room.vnum.value == 300
    assert '"sector": "field"' in text and '"at": [\n        -1,\n        5,\n        2\n      ]' in text


@pytest.mark.parametrize(
    ("old", "new", "problem"),
    [
        ('"forest"', '"woods"', "there is no sector 'woods'"),
        ('"name": "Gatehouse"', '"name": 5', "Input should be a valid string"),
        ('"format": 1', '"format": 2', "format"),
    ],
)
def test_a_bad_file_says_what_is_wrong(old: str, new: str, problem: str) -> None:
    text = world_json.area_dumps(_full(game_world_create())).replace(old, new)
    with pytest.raises(LoadError) as e:
        world_json.area_loads(game_world_create(), "7.json", text)
    assert problem in e.value.text()


def test_areas_are_saved_loaded_and_numbered_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    g = th.th_store(game_world_create())
    load_areas(g)  # none yet
    assert g.areas == {} and g.next_area == 1
    zone = g.zones.emplace(zone_vnum(3))
    zone.number, zone.numbers = zone_vnum(3), vnum_range(300, 399)
    assert save_zone(g, zone)  # (an Area's zone must be there)
    first, second = new_area(g, zone), new_area(g, zone)
    assert (first.number, second.number, g.next_area) == (1, 2, 3)
    second.name = "Second"
    assert save_area(g, second)
    assert delete_area_file(g, 2)  # deleted: its number isn't used again
    again = th.th_store(game_world_create())
    load_areas(again)
    assert list(again.areas) == [1] and again.next_area == 3
    assert new_area(again, zone).number == 3

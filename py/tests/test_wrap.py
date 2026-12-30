"""Layouts that wrap (the regions plan's W1): an Area's, or a Structure's or Vehicle's prototype's. A step off one edge
comes in at the other; a place beyond the edge is the tile it wraps to; a Shape near the seam reaches across it; the
radar draws across it and the bearing takes the shorter way round. Kept in the files and the database, edited in
areaedit and the panel."""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any, cast

import pytest

from dbat.consts import AdminLevel, Direction, Sector
from dbat.entities import Character
from dbat.entities.areas import Area, Coordinates, Shape, TileOverride
from dbat.entities.game_world import game_world_create
from dbat.entities.location import GridKind, GridRef, Location
from dbat.harness import th
from dbat.load_error import LoadError
from dbat.net import admin_schema
from dbat.storage import world_json
from dbat.storage.structures import make_structure
from dbat.storage.world import save_area, save_prototype
from dbat.storage.world_store import WorldKind
from dbat.structs import GameWorld
from dbat.systems import graph, maputils
from dbat.systems.graph import SearchResult
from dbat.util.asserts import nn

C = Coordinates
N, E, S, W = Direction.NORTH, Direction.EAST, Direction.SOUTH, Direction.WEST
REF = GridRef(GridKind.AREA, 2)
# an ocean 40 by 40 that wraps both ways, an island Round on its corner, a rock on the far corner
OCEAN: dict[str, Any] = {
    "format": 1,
    "number": 2,
    "name": "Ocean",
    "zone": 3,
    "wrap": [40, 40],
    "shapes": [
        {"centre": [20, 20, 0], "reach": {"north": 19, "east": 19, "south": 20, "west": 20}, "sector": "shallows",
         "name": "Open ocean"},
        {"kind": "round", "reach": {"north": 2, "east": 2, "south": 2, "west": 2}, "priority": 1, "sector": "field",
         "name": "An island", "display": "@GI"},
    ],
    "overrides": [{"at": [39, 39, 0], "name": "A rock", "display": "@yQ"}],
}  # fmt: skip


@pytest.fixture
def world() -> Iterator[GameWorld]:
    g = th.th_boot_at(1_800_000_000)
    world_json.area_loads(g, "2.json", json.dumps(OCEAN))
    yield g
    th.th_shutdown(g)


def _staff(g: GameWorld, where: Location) -> Character:
    ch = th.th_player(g, "Sailor", AdminLevel.IMPLEMENTOR)
    ch.leave()
    ch.put_at(where)
    return ch


def _grid(**kw: object) -> Area:
    """A 4 by 3 field that wraps both ways."""
    reach = {N: 1, E: 2, S: 1, W: 1}
    return Area(game_world_create(), number=1, wrap=(4, 3), shapes=[Shape(centre=C(1, 1, 0), reach=reach,
                sector=Sector.FIELD)], **kw)  # fmt: skip  # pyright: ignore[reportArgumentType]


def test_a_step_off_each_edge_comes_in_at_the_other() -> None:
    a = _grid()
    assert a.way(C(3, 1, 0), E) == C(0, 1, 0) and a.way(C(0, 1, 0), W) == C(3, 1, 0)
    assert a.way(C(1, 2, 0), N) == C(1, 0, 0) and a.way(C(1, 0, 0), S) == C(1, 2, 0)
    assert a.way(C(0, 0, 0), Direction.SOUTHWEST) == C(3, 2, 0)  # (off a corner, diagonally)
    assert a.way(C(3, 2, 0), Direction.NORTHEAST) == C(0, 0, 0)
    assert a.way(C(1, 1, 0), Direction.UP) is None  # (it doesn't wrap up and down)
    assert set(a.ways(C(0, 0, 0))) == set(Direction) - {Direction.UP, Direction.DOWN, Direction.INSIDE,
                                                        Direction.OUTSIDE}  # fmt: skip


def test_a_place_beyond_the_edge_is_the_tile_it_wraps_to() -> None:
    a = _grid()
    a.overrides[C(1, 1, 0)] = TileOverride(name="A well")
    assert a.normal(C(5, -2, 0)) == C(1, 1, 0) and a.normal(C(1, 1, 7)) == C(1, 1, 7)
    assert nn(a.look(C(9, 4, 0))).name == "A well" and a.override(C(-3, -2, 0)) is a.overrides[C(1, 1, 0)]
    assert a.has_tile(C(-100, 100, 0))
    one_way = _grid()
    one_way.wrap = (4, 0)  # east to west only
    assert one_way.way(C(3, 1, 0), E) == C(0, 1, 0) and one_way.way(C(1, 2, 0), N) is None


def test_a_round_near_the_seam_reaches_across_it(world: GameWorld) -> None:
    ocean = world.areas[2]
    for at in (C(0, 0, 0), C(2, 0, 0), C(38, 0, 0), C(0, 38, 0), C(39, 39, 0), C(1, 39, 0)):
        assert nn(ocean.look(at)).name in ("An island", "A rock"), at
    assert nn(ocean.look(C(38, 0, 0))).name == "An island" and nn(ocean.look(C(37, 0, 0))).name == "Open ocean"
    assert nn(ocean.look(C(38, 38, 0))).name == "Open ocean"  # (beyond the Round's curve)


def test_the_world_has_one_place_for_a_tile_however_its_named(world: GameWorld) -> None:
    g = world
    assert g.tile_at(2, C(41, 3, 0)) == g.tile_at(2, C(1, 3, 0)) == g.grid_tile(REF, C(-39, -37, 0))
    assert nn(g.tile_at(2, C(41, 3, 0)).at) == C(1, 3, 0)
    ocean = g.areas[2]
    assert ocean.tile(C(81, 3, 0)) is ocean.tile(C(1, 3, 0)) and list(ocean.tiles) == [C(1, 3, 0)]


def test_walking_and_goto_go_round(world: GameWorld) -> None:
    g = world
    ch = _staff(g, g.tile_at(2, C(39, 20, 0)))
    th.th_type(ch, "east")
    assert ch.location == g.tile_at(2, C(0, 20, 0))
    th.th_type(ch, "goto #A2:41:3:0")
    assert nn(ch.location.at) == C(1, 3, 0)
    th.th_type(ch, "south")
    th.th_type(ch, "south")
    th.th_type(ch, "south")
    th.th_type(ch, "south")
    assert nn(ch.location.at) == C(1, 39, 0)


def test_tracking_takes_the_shorter_way_round(world: GameWorld) -> None:
    g = world
    start, target = g.tile_at(2, C(1, 20, 0)), g.tile_at(2, C(38, 20, 0))
    assert graph.find_first_step(start, target) is W
    assert graph._bearing(start, target) is W  # pyright: ignore[reportPrivateUsage]
    assert graph._bearing(target, start) is E  # pyright: ignore[reportPrivateUsage]
    assert graph._bearing(g.tile_at(2, C(1, 2, 0)), g.tile_at(2, C(1, 35, 0))) is S  # pyright: ignore[reportPrivateUsage]
    assert graph.find_first_step(start, g.tile_at(2, C(41, 20, 0))) is SearchResult.ALREADY_THERE


def test_the_radar_draws_across_the_seam(world: GameWorld) -> None:
    g = world
    ch = _staff(g, g.tile_at(2, C(0, 0, 0)))
    th.th_take_output(ch)
    maputils.printmap(ch.location, ch, 0, None)
    rows = [line for line in th.th_output(ch).split("\n") if line and not line.startswith("_")]
    cells = [row[-25:] for row in rows]
    assert "?" not in "".join(cells)  # (no edge)
    assert cells[12][12] == "X" and cells[12][11] == "I" and cells[11][12] == "I"  # (the island across the seam)
    assert cells[13][11] == "Q"  # (the rock at 39:39, one south and one west)


def test_a_structure_of_a_wrapping_prototype_wraps(world: GameWorld) -> None:
    g = world
    proto = {
        "format": 1,
        "number": 1,
        "name": "A round tower",
        "wrap": [4, 0],
        "shapes": [{"centre": [1, 0, 0], "reach": {"east": 2, "west": 1}, "sector": "inside", "name": "A ring"}],
    }
    world_json.prototype_loads(g, GridKind.STRUCTURE, "1.json", json.dumps(proto))
    tower = make_structure(g, GridKind.STRUCTURE, 1, g.at(300))
    assert not isinstance(tower, str)
    assert tower.way(C(3, 0, 0), E) == C(0, 0, 0) and tower.way(C(0, 0, 0), N) is None
    assert g.grid_tile(tower.ref, C(5, 0, 0)) == g.grid_tile(tower.ref, C(1, 0, 0))
    assert tower.tile(C(7, 0, 0)) is tower.tile(C(3, 0, 0))


def test_the_files_and_the_database_keep_the_wrap(world: GameWorld) -> None:
    g = world
    ocean = g.areas[2]
    assert ocean.wrap == (40, 40)
    text = world_json.area_dumps(ocean)
    assert '"wrap": [\n    40,\n    40\n  ]' in text
    del g.areas[2]
    assert world_json.area_dumps(world_json.area_loads(g, "2.json", text)) == text
    plain = dict(OCEAN, wrap=[0, 0], number=3)
    assert '"wrap"' not in world_json.area_dumps(world_json.area_loads(g, "3.json", json.dumps(plain)))
    g.next_area = 4
    assert save_area(g, g.areas[2])
    stored = {a.number: a for a in cast("list[world_json.AreaFile]", g.world_store.all("areas"))}
    assert stored[2].wrap == (40, 40)
    proto = {"format": 1, "number": 1, "name": "A ring", "wrap": [6, 0]}
    stores: list[tuple[GridKind, WorldKind]] = [(GridKind.STRUCTURE, "structure_prototypes"),
                                                (GridKind.VEHICLE, "vehicle_prototypes")]  # fmt: skip
    for kind, store in stores:
        assert save_prototype(g, world_json.prototype_loads(g, kind, "1.json", json.dumps(proto)))
        assert cast("world_json.StructurePrototypeFile", g.world_store.all(store)[0]).wrap == (6, 0), kind


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        ({"overrides": [{"at": [40, 0, 0], "name": "Off the edge"}]}, "the tile at 40:0:0 lies beyond where it wraps"),
        ({"destination": [-1, 0, 0]}, "its destination at -1:0:0 lies beyond where it wraps"),
        ({"wrap": [-4, 0]}, "greater than or equal to 0"),
    ],
)
def test_a_file_with_a_tile_beyond_its_wrap_is_refused(world: GameWorld, change: dict[str, Any], problem: str) -> None:
    with pytest.raises(LoadError) as e:
        world_json.area_loads(game_world_create(), "2.json", json.dumps(OCEAN | change))
    assert problem in e.value.text()


def test_areaedit_sets_the_wrap_and_refuses_tiles_beyond_it(world: GameWorld) -> None:
    g = world
    ch = _staff(g, g.at(300))
    for line in ("areaedit 2", "8", "20 20"):
        th.th_type(ch, line)
    assert "39:39:0 lies beyond that" in th.th_output(ch)
    for line in ("8", "50 0", "o", "n", "55:3:0", "q", "q", "q", "y"):
        th.th_type(ch, line)
    ocean = g.areas[2]
    assert ocean.wrap == (50, 0) and C(5, 3, 0) in ocean.overrides  # (taken back within it)
    th.th_type(ch, "areaedit 2")
    assert "8) Wrap        : 50 east to west, no wrap north to south" in th.th_output(ch)
    for kind in ("areas", "structure_prototypes", "vehicle_prototypes"):
        form = admin_schema.schema(g, kind)
        assert form["properties"]["wrap"]["title"] == "Wrap (width, height)", kind


def test_a_live_area_given_a_wrap_moves_whoever_is_beyond_it(world: GameWorld) -> None:
    g = world
    unwrapped = dict(OCEAN, wrap=[0, 0], number=4, destination=[5, 5, 0], overrides=[])
    world_json.area_loads(g, "4.json", json.dumps(unwrapped))
    ch = _staff(g, g.tile_at(4, C(-2, 0, 0)))  # (the Round's west end, before it wraps)
    assert ch.location.exists()
    edited = world_json.area_from_document(g, world_json.area_document(g.areas[4]))
    edited.wrap = (40, 40)
    from dbat.entities.areas import put_area

    put_area(g, edited)
    assert nn(ch.location.at) == C(5, 5, 0)

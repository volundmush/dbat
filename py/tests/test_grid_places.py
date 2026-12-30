"""Grids of every kind (PYTHON_PORT.md, "Places"): a Structure's and a Vehicle's places, "#S5:0:1:0" and "#V7:0:1:0",
read and written wherever an Area's are, each kind numbered on its own; and a Tile of a Grid that isn't an Area,
taking what it's like from a Layout it shares."""

from __future__ import annotations

import json
from dataclasses import dataclass, field

import pytest

from dbat.consts import Direction, Sector
from dbat.entities import Character, Room, Zone
from dbat.entities.areas import Coordinates, Layout, Shape, Tile, TileLook, TileOverride, tile_of
from dbat.entities.character import PlayerSpecials
from dbat.entities.game_world import game_world_create
from dbat.entities.location import GridKind, GridRef, read_tile
from dbat.entities.room import Exit
from dbat.legacy.pfile import PFILE_TAGS, PfileWriter, loads, reset
from dbat.legacy.text import TextReader
from dbat.storage import world_json
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.vnum import room_vnum, vnum_range, zone_vnum

C = Coordinates
N, E, S, W = Direction.NORTH, Direction.EAST, Direction.SOUTH, Direction.WEST
STRUCTURE_5 = GridRef(GridKind.STRUCTURE, 5)
VEHICLE_7 = GridRef(GridKind.VEHICLE, 7)


def _world() -> GameWorld:
    g = game_world_create()
    zone = g.zones.emplace(zone_vnum(3))
    zone.number, zone.numbers = zone_vnum(3), vnum_range(300, 399)
    room = Room(g)
    room.number, room.zone, room.name = room_vnum(300), zone, "Room 300"
    g.put_room(room)
    return g


# ---- written and read ----


@pytest.mark.parametrize(
    ("word", "ref", "at"),
    [
        ("#S5:0:1:0", STRUCTURE_5, (0, 1, 0)),
        ("#s5:0:1:0", STRUCTURE_5, (0, 1, 0)),
        ("#V7:-2:0:3", VEHICLE_7, (-2, 0, 3)),
        ("#V7", VEHICLE_7, None),
        ("#A2:1:1:0", GridRef(GridKind.AREA, 2), (1, 1, 0)),
    ],
)
def test_each_kind_of_grids_place_is_read(word: str, ref: GridRef, at: tuple[int, int, int] | None) -> None:
    assert read_tile(word) == (ref, at)


@pytest.mark.parametrize("word", ["#B5:0:0:0", "#S", "#S5:0:0", "#SV5:0:0:0", "#R5:0:0:0"])
def test_what_names_no_grid(word: str) -> None:
    assert read_tile(word) is None


def test_a_structures_and_a_vehicles_places_are_written_and_read_back() -> None:
    g = _world()
    house, ship = g.grid_tile(STRUCTURE_5, C(0, 1, 0)), g.grid_tile(VEHICLE_7, C(-2, 0, 3))
    assert (str(house), str(ship)) == ("#S5:0:1:0", "#V7:-2:0:3")
    assert repr(ship) == "Location(grid=#V7, at=Coordinates(x=-2, y=0, z=3))"
    assert g.place_named("#S5:0:1:0") == house and g.place_named("#v7:-2:0:3") == ship
    assert house.area is None and ship.area is None and house.vnum is None  # (.area is only an Area's number)
    assert house and house.shown == "#S5:0:1:0"


def test_each_kind_is_numbered_on_its_own() -> None:
    g = _world()
    places = {
        g.tile_at(5, C(0, 0, 0)),
        g.grid_tile(STRUCTURE_5, C(0, 0, 0)),
        g.grid_tile(GridRef(GridKind.VEHICLE, 5), C(0, 0, 0)),
    }
    assert len(places) == 3
    assert g.tile_at(5, C(0, 0, 0)) == g.grid_tile(GridRef(GridKind.AREA, 5), C(0, 0, 0))


def test_until_there_are_structures_and_vehicles_their_places_are_named_but_not_there() -> None:
    g = _world()
    assert g.grid(STRUCTURE_5) is None and g.grid(VEHICLE_7) is None
    assert not nn(g.place_named("#S5:0:0:0")).exists() and g.place_named("#S5:0:0:0") is not None  # (files keep them)
    assert g.place_named("#S5") is None  # no destination without the Structure
    assert g.find_location("#S5:0:0:0") is None and g.find_location("#V7") is None
    assert g.grid_tile(STRUCTURE_5, C(0, 0, 0)).place is None


# ---- in the files ----


def test_a_players_places_in_a_structure_and_a_vehicle() -> None:
    g = _world()
    ch = Character(g)
    ch.player_specials = PlayerSpecials()
    reset(ch)
    text = "Home: #S5:0:0:0\nRoom: #V7:0:1:0\nDroo: 300\n"
    loads(ch, TextReader("test", text))
    assert (ch.hometown, ch.load_room) == (g.grid_tile(STRUCTURE_5, C(0, 0, 0)), g.grid_tile(VEHICLE_7, C(0, 1, 0)))
    w = PfileWriter(g, ch, [], [])
    for t in PFILE_TAGS:
        if t.tag.strip() in ("Home", "Room", "Droo") and t.write is not None:
            t.write(w, t.tag)
    assert sorted("".join(w.out).split("\n")) == sorted(text.split("\n"))


def test_an_exit_to_a_vehicles_tile_in_a_zone_file() -> None:
    g = _world()
    room = nn(g.room(room_vnum(300)))
    room.set_exit(W, Exit(to_room=g.grid_tile(VEHICLE_7, C(0, 0, 0))))
    text = world_json.dumps(nn(g.zone(zone_vnum(3))))
    assert '"to": "#V7:0:0:0"' in text
    again = game_world_create()
    world_json.loads(again, "3.json", text)
    assert nn(nn(again.room(room_vnum(300))).exit(W)).to_room == again.grid_tile(VEHICLE_7, C(0, 0, 0))
    assert json.loads(world_json.dumps(nn(again.zone(zone_vnum(3))))) == json.loads(text)


# ---- a Tile of another kind of Grid ----


@dataclass(slots=True, eq=False)
class _Structure:
    """What P3's Structure will be, as far as a Tile asks: a Grid whose Layout is someone else's."""

    world: GameWorld
    layout: Layout
    number: int = 5
    tiles: dict[Coordinates, Tile] = field(default_factory=lambda: {})
    changed_exits: dict[tuple[Coordinates, Direction], Exit | None] = field(default_factory=lambda: {})

    @property
    def ref(self) -> GridRef:
        return GridRef(GridKind.STRUCTURE, self.number)

    @property
    def zone(self) -> Zone | None:
        return None

    @property
    def destination(self) -> Coordinates:
        return self.layout.destination

    @property
    def wrap(self) -> tuple[int, int]:
        return self.layout.wrap

    def normal(self, at: Coordinates) -> Coordinates:
        return self.layout.normal(at)

    def has_tile(self, at: Coordinates) -> bool:
        return self.layout.has_tile(at)

    def look(self, at: Coordinates) -> TileLook | None:
        return self.layout.look(at)

    def way(self, at: Coordinates, way: Direction) -> Exit | Coordinates | None:
        return self.layout.way(at, way)

    def tile(self, at: Coordinates) -> Tile | None:
        return tile_of(self, at)

    def override(self, at: Coordinates) -> TileOverride | None:
        return self.layout.override(at)

    def note_contents_changed(self) -> None:
        pass


def test_a_tile_of_a_grid_that_isnt_an_area() -> None:
    g = _world()
    hall = Shape(reach={E: 1}, sector=Sector.INSIDE, name="A hall")
    layout = Layout(g, name="A small house", shapes=[hall])
    layout.overrides[C(1, 0, 0)] = TileOverride(name="A kitchen")
    house, other = _Structure(g, layout), _Structure(g, layout, number=6)
    t = nn(house.tile(C(0, 0, 0)))
    assert t.grid is house and t.location == g.grid_tile(STRUCTURE_5, C(0, 0, 0)) and t.name == "A hall"
    assert nn(house.tile(C(1, 0, 0))).name == "A kitchen" and house.tile(C(2, 0, 0)) is None
    assert nn(t.exit(E)).to_room == g.grid_tile(STRUCTURE_5, C(1, 0, 0)) and t.exit(W) is None
    assert nn(other.tile(C(0, 0, 0))) is not t  # the Layout shared, the tiles each Grid's own
    layout.overrides[C(0, 0, 0)] = TileOverride(name="A hall, repainted")
    assert t.name == "A hall, repainted" and nn(other.tile(C(0, 0, 0))).name == "A hall, repainted"

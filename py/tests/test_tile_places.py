"""Locations in Areas (PYTHON_PORT.md, "Places"): a tile's place read and written, the Tile in play and forgotten, and
tiles' places in the files."""

from __future__ import annotations

import json

import pytest

from dbat.consts import Direction, ExitFlag, RoomFlag, Sector
from dbat.entities import Character, Object, Room
from dbat.entities.areas import Area, Coordinates, Shape, Tile, TileOverride
from dbat.entities.character import PlayerSpecials
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.game_world import game_world_create
from dbat.entities.location import NOWHERE, GridKind, GridRef, Location
from dbat.entities.room import Exit
from dbat.legacy.pfile import PFILE_TAGS, PfileWriter, loads, reset
from dbat.legacy.text import TextReader
from dbat.load_error import LoadError
from dbat.net.resume import place_to_return_to
from dbat.storage import world_json
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.vnum import room_vnum, vnum_range, zone_vnum

C = Coordinates
N, E, S, W = Direction.NORTH, Direction.EAST, Direction.SOUTH, Direction.WEST


def _world() -> GameWorld:
    """Room 300, and Area 2: a 3 by 3 field around (0, 0, 0) whose middle is a well with a door east, to room 300,
    and no way south; its destination is (1, 1, 0)."""
    g = game_world_create()
    zone = g.zones.emplace(zone_vnum(3))
    zone.number, zone.numbers = zone_vnum(3), vnum_range(300, 399)
    room = Room(g)
    room.number, room.zone, room.name = room_vnum(300), zone, "Room 300"
    g.put_room(room)
    field = Shape(reach={N: 1, E: 1, S: 1, W: 1}, sector=Sector.FIELD, name="A field", description="Grass.\r\n")
    area = Area(g, number=2, name="Test", zone_number=zone_vnum(3), shapes=[field], destination=C(1, 1, 0))
    door = Exit(keyword="door", exit_info=ExitFlag.ISDOOR, to_room=g.at(300))
    area.overrides[C(0, 0, 0)] = TileOverride(name="A well", exits={E: door, S: None})
    g.areas[2] = area
    return g


def _area(g: GameWorld) -> Area:
    return g.areas[2]


def _tile(g: GameWorld, at: Coordinates) -> Tile:
    t = g.tile_at(2, at).place
    assert isinstance(t, Tile)
    return t


# ---- written and read ----


def test_a_tiles_place_is_written_and_read_back() -> None:
    g = _world()
    where = g.tile_at(2, C(-1, 1, 0))
    assert str(where) == "#A2:-1:1:0" and repr(where) == "Location(grid=#A2, at=Coordinates(x=-1, y=1, z=0))"
    assert g.find_location("#A2:-1:1:0") == where and g.find_location("#a2:-1:1:0") == where
    assert g.find_location("#A2") == g.tile_at(2, C(1, 1, 0))  # its destination
    assert where and where != g.at(300) and where != g.tile_at(2, C(-1, 1, 1))
    assert len({where, g.tile_at(2, C(-1, 1, 0)), g.at(300), NOWHERE}) == 3
    assert where.vnum is None and where.room is None


@pytest.mark.parametrize(
    "word", ["#A9", "#A9:0:0:0", "#A2:5:5:0", "#A2:0:0:1", "#A2:1:1", "#A2:1:1:0:0", "#A2:x:1:0", "#A", "#B2:0:0:0"]
)
def test_what_names_no_tile(word: str) -> None:
    assert _world().find_location(word) is None


def test_files_read_a_place_that_isnt_there_yet() -> None:
    g = _world()
    assert g.place_named("#A9:1:2:3") == g.tile_at(9, C(1, 2, 3)) and not g.tile_at(9, C(1, 2, 3)).exists()
    assert g.place_named("#A9") is None  # no Area 9, so no destination
    assert g.place_named("#R301") == g.at(301) and g.place_named("bob") is None


# ---- the Tile ----


def test_a_tile_is_made_when_asked_for_and_kept_while_it_matters() -> None:
    g = _world()
    where = g.tile_at(2, C(1, 0, 0))
    assert where.exists() and _area(g).tiles == {}  # asking whether there is one makes none
    t = _tile(g, C(1, 0, 0))
    assert where.place is t and _area(g).tiles == {C(1, 0, 0): t} and t.location == where
    assert g.tile_at(2, C(5, 5, 0)).place is None and g.tile_at(9, C(0, 0, 0)).place is None
    g.sweep_tiles()
    assert _area(g).tiles == {}  # nothing there: forgotten
    for change in ("light", "dmg", "geffect", "flags", "sector", "gravity"):
        t = _tile(g, C(1, 0, 0))
        match change:
            case "flags":
                set_flag(t, RoomFlag.DARK)
            case "sector":
                t.sector_type = Sector.DESERT
            case "gravity":
                t.gravity = 20
            case _:
                setattr(t, change, 1)
        g.sweep_tiles()
        assert where.place is t, change  # kept, with its change
        _area(g).tiles.clear()


def test_a_tile_is_as_its_area_says_unless_changed() -> None:
    g = _world()
    t, well = _tile(g, C(1, 0, 0)), g.tile_at(2, C(0, 0, 0))
    assert (t.name, t.description, t.sector_type, t.zone) == (
        "A field",
        "Grass.\r\n",
        Sector.FIELD,
        g.zone(zone_vnum(3)),
    )
    assert (well.name, well.description, well.sector_type) == ("A well", "Grass.\r\n", Sector.FIELD)
    t.sector_type, t.gravity = Sector.DESERT, 20
    set_flag(t, RoomFlag.DARK)
    assert (t.sector_type, t.gravity, has_flag(t, RoomFlag.DARK)) == (Sector.DESERT, 20, True)
    assert g.tile_at(2, C(1, 0, 0)).is_dark()
    t.light = 1
    assert not g.tile_at(2, C(1, 0, 0)).is_dark()


def test_a_tiles_exits() -> None:
    g = _world()
    well, corner = g.tile_at(2, C(0, 0, 0)), g.tile_at(2, C(1, 1, 0))
    north = nn(well.exit(N))
    assert north.to_room == g.tile_at(2, C(0, 1, 0)) and well.exit(N) is north  # worked out once
    door = nn(well.exit(E))
    assert door.to_room == g.at(300) and door is _area(g).overrides[C(0, 0, 0)].exits[E]
    assert well.exit(S) is None and corner.exit(N) is None and corner.exit(E) is None
    assert nn(corner.exit(Direction.SOUTHWEST)).to_room == well


def test_people_and_things_in_a_tile() -> None:
    g = _world()
    ch, obj = Character(g, id=2), Object(g, id=1)
    g.characters.add(ch.id, ch)
    g.objects.add(obj.id, obj)
    where = g.tile_at(2, C(-1, 0, 0))
    ch.put_at(where)
    obj.put_at(where)
    assert ch.location == where and obj.location == where
    assert list(where.people) == [ch] and list(where.contents) == [obj] and where.player_count() == 0
    g.sweep_tiles()
    assert C(-1, 0, 0) in _area(g).tiles
    ch.leave()
    obj.leave()
    assert not ch.location and not obj.location and list(where.people) == []
    g.sweep_tiles()
    assert _area(g).tiles == {}


# ---- in the files ----


def _loaded(g: GameWorld, text: str) -> Character:
    ch = Character(g)
    ch.player_specials = PlayerSpecials()
    reset(ch)
    loads(ch, TextReader("test", text))
    return ch


def _written(ch: Character) -> str:
    w = PfileWriter(ch.world, ch, [], [])
    for t in PFILE_TAGS:
        if t.tag.strip() in ("Home", "Room", "Droo", "Rad1", "Rad2", "Rad3") and t.write is not None:
            t.write(w, t.tag)
    return "".join(w.out)


def test_a_players_places_in_tiles() -> None:
    g = _world()
    text = "Home: #A2:0:0:0\nRoom: #A2:1:-1:0\nDroo: 300\nRad2: #A2:-1:1:0\n"
    ch = _loaded(g, text)
    assert (ch.hometown, ch.load_room, ch.droom) == (g.tile_at(2, C(0, 0, 0)), g.tile_at(2, C(1, -1, 0)), g.at(300))
    assert ch.buoy(2) == g.tile_at(2, C(-1, 1, 0))
    assert sorted(_written(ch).split("\n")) == sorted(text.split("\n"))
    assert _loaded(g, "Room: #A2\n").load_room == g.tile_at(2, C(1, 1, 0))  # (str() never writes it so)
    assert _loaded(g, "Home: #nonsense\n").hometown is NOWHERE


def test_an_exit_to_a_tile_in_a_zone_file() -> None:
    g = _world()
    room = nn(g.room(room_vnum(300)))
    room.set_exit(W, Exit(to_room=g.tile_at(2, C(1, 0, 0)), failroom=g.tile_at(2, C(0, 0, 0))))
    text = world_json.dumps(nn(g.zone(zone_vnum(3))))
    assert '"to": "#A2:1:0:0"' in text and '"fail_room": "#A2:0:0:0"' in text
    again = game_world_create()
    world_json.loads(again, "3.json", text)
    west = nn(nn(again.room(room_vnum(300))).exit(W))
    assert west.to_room == again.tile_at(2, C(1, 0, 0)) and west.failroom == again.tile_at(2, C(0, 0, 0))
    assert world_json.dumps(nn(again.zone(zone_vnum(3)))) == text
    raw = json.loads(text)
    raw["rooms"][0]["exits"]["west"]["to"] = "#R301"
    with pytest.raises(LoadError, match="isn't a tile's place"):
        world_json.loads(game_world_create(), "3.json", json.dumps(raw))


def test_an_area_files_exit_to_another_tile() -> None:
    g = _world()
    _area(g).overrides[C(1, 1, 0)] = TileOverride(exits={Direction.UP: Exit(to_room=g.tile_at(3, C(0, 0, 0)))})
    text = world_json.area_dumps(_area(g))
    back = world_json.area_loads(game_world_create(), "2.json", text)
    assert nn(back.overrides[C(1, 1, 0)].exits[Direction.UP]).to_room.area == 3
    assert world_json.area_dumps(back) == text


def test_a_player_in_a_tile_comes_back_there() -> None:
    g = _world()
    ch = Character(g, id=2)
    g.characters.add(ch.id, ch)
    ch.put_at(g.tile_at(2, C(0, 1, 0)))
    assert place_to_return_to(ch) == g.tile_at(2, C(0, 1, 0))
    assert g.place_named(str(place_to_return_to(ch))) == ch.location


def test_a_location_made_by_hand_is_the_same_place() -> None:
    g = _world()
    assert Location(g, None, GridRef(GridKind.AREA, 2), C(0, 0, 0)) == g.tile_at(2, C(0, 0, 0))
    assert hash(Location(g, None, GridRef(GridKind.AREA, 2), C(0, 0, 0))) == hash(g.tile_at(2, C(0, 0, 0)))

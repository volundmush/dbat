"""The radar among a Grid's tiles (systems/maputils.py, the space Area's S0): one character a tile, north up; you X, an
unknown ship #, a buoy B, then the tile's own mark (its override's, else its Shape's), else now and then a star, the
same one each time and as often as the old radar's random ones; ? where there's no tile. A room leading out to a tile
draws the radar around that tile; a zone flagged SPACE_MAP shows the radar in look. A Shape's or override's mark is
kept in the files and the database, and edited in areaedit and the panel."""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Iterator
from typing import Any, cast

import pytest

from dbat.consts import AdminLevel, Direction, Sector, ZoneFlag
from dbat.entities import Character
from dbat.entities.areas import Area, Coordinates, Shape, ShapeKind, TileOverride, is_map_mark
from dbat.entities.location import GridKind, GridRef, Location
from dbat.entities.room import Exit
from dbat.harness import th
from dbat.load_error import LoadError
from dbat.net import admin_rules, admin_schema
from dbat.storage import world_json
from dbat.storage.world import save_area
from dbat.structs import GameWorld
from dbat.systems import maputils
from dbat.util.asserts import nn
from dbat.vnum import room_vnum, zone_vnum

C = Coordinates
REF = GridRef(GridKind.AREA, 2)
# a box of space 21 tiles across, a planet's Round at its middle marked E, one tile of it marked Q
SPACE: dict[str, Any] = {
    "format": 1,
    "number": 2,
    "name": "Space",
    "zone": 3,
    "shapes": [
        {"reach": {"north": 10, "east": 10, "south": 10, "west": 10}, "sector": "space", "name": "Deep space"},
        {"kind": "round", "reach": {"north": 2, "east": 2, "south": 2, "west": 2}, "priority": 1, "sector": "space",
         "name": "Near Earth", "display": "@GE"},
    ],
    "overrides": [{"at": [1, 0, 0], "name": "A rock", "display": "@yQ"}],
}  # fmt: skip


@pytest.fixture
def world() -> Iterator[GameWorld]:
    g = th.th_boot_at(1_800_000_000)
    world_json.area_loads(g, "2.json", json.dumps(SPACE))
    yield g
    th.th_shutdown(g)


def _staff(g: GameWorld, where: Location) -> Character:
    ch = th.th_player(g, "Watcher", AdminLevel.IMPLEMENTOR)
    ch.leave()
    ch.put_at(where)
    return ch


def _rows(ch: Character, type_: int = 0) -> list[str]:
    """The radar's rows as ch sees them (no colour): each the key's or compass's line, then a character a tile."""
    th.th_take_output(ch)
    maputils.printmap(ch.location, ch, type_, None)
    rows = [line for line in th.th_output(ch).split("\n") if line and not line.startswith("_")]
    assert len(rows) == 2 * (12 if type_ == 0 else 4) + 1
    return rows


def _cells(row: str, sight: int) -> str:
    """A row's tiles, west to east."""
    return row[-(2 * sight + 1) :]


def test_a_tile_is_one_character_its_marks_in_order(world: GameWorld) -> None:
    g = world
    ch = _staff(g, g.grid_tile(REF, C(0, 0, 0)))
    rows = _rows(ch)
    middle = _cells(rows[12], 12)
    assert middle[12] == "X"  # (where ch is: its Shape's E is under it)
    assert middle[13] == "Q"  # (the override's mark, over its Shape's)
    assert middle[14] == "E" and middle[11] == "E"
    assert _cells(rows[10], 12)[12] == "E"  # (two north: the Round reaches it)
    assert _cells(rows[9], 12)[12] in (" ", ".")  # (three north: plain space)
    assert _cells(rows[0], 12) == "?" * 25  # (12 north: past the box, no tile)
    assert middle[:2] == "??"
    assert rows[1].startswith("E: Earth          | ")  # (the key, a character a mark)
    area = nn(g.areas[2])
    assert maputils._tile_mark(g, area, g.grid_tile(REF, C(2, 0, 0)), False, [], None) == "@GE"  # pyright: ignore[reportPrivateUsage]


def test_a_buoy_then_a_ship_over_a_tiles_mark(world: GameWorld) -> None:
    g = world
    ch = _staff(g, g.grid_tile(REF, C(0, 0, 0)))
    ch.set_buoy(1, g.grid_tile(REF, C(2, 0, 0)))
    ch.set_buoy(2, g.grid_tile(REF, C(5, 0, 0)))
    middle = _cells(_rows(ch)[12], 12)
    assert middle[14] == "B" and middle[17] == "B"


def test_the_stars_are_the_same_each_time_and_draw_nothing_from_the_rng(world: GameWorld) -> None:
    g = world
    ch = _staff(g, g.grid_tile(REF, C(0, 0, 0)))
    seed = g.rng_seed
    first, second = _rows(ch), _rows(ch)
    assert first == second
    assert g.rng_seed == seed
    assert _rows(ch, 1) == _rows(ch, 1)


def test_stars_are_as_many_as_the_old_radars_and_of_its_shades() -> None:
    marks = Counter(maputils._star(REF, C(x, y, 0)) for x in range(200) for y in range(200))  # pyright: ignore[reportPrivateUsage]
    stars = sum(n for m, n in marks.items() if m.endswith("."))
    assert abs(stars / 40_000 - 79 / 1600) < 0.004  # (4.9%)
    shades = Counter({m[:2]: n for m, n in marks.items() if m.endswith(".")})
    assert abs(shades["@w"] / stars - 0.5) < 0.05
    assert abs(shades["@Y"] / stars - 0.3) < 0.05
    assert abs(shades["@R"] / stars - 0.1) < 0.04 and abs(shades["@B"] / stars - 0.1) < 0.04
    assert set(marks) == {"@w ", "@w.", "@Y.", "@R.", "@B."}
    assert maputils._star(REF, C(3, 4, 0)) == maputils._star(REF, C(3, 4, 0))  # pyright: ignore[reportPrivateUsage]


def test_a_room_leading_out_to_a_tile_draws_around_it(world: GameWorld) -> None:
    g = world
    room = nn(g.room(room_vnum(300)))
    room.exits[Direction.UP] = Exit(to_room=g.grid_tile(REF, C(1, 0, 0)))
    ch = _staff(g, g.at(300))
    rows = _rows(ch, 1)
    middle = _cells(rows[4], 4)
    assert middle[4] == "X" and middle[3] == "E"  # (the rock, where up leads, at its middle)
    assert "| U |" in rows[3]  # (the compass is the room's: up)


def test_look_shows_the_radar_in_a_space_map_zone(world: GameWorld) -> None:
    g = world
    ch = _staff(g, g.grid_tile(REF, C(0, 0, 0)))
    zone = nn(g.zone(zone_vnum(3)))
    nn(g.areas[2]).shapes[0].sector = Sector.FIELD  # (not space: only the flag shows it)
    nn(g.areas[2]).shapes[1].sector = Sector.FIELD
    th.th_take_output(ch)
    th.th_type(ch, "look")
    assert "[Radar]" not in re.sub(r"@.", "", th.th_output(ch))
    zone.zone_flags |= ZoneFlag.SPACE_MAP
    th.th_type(ch, "look")
    assert "[Radar]" in re.sub(r"@.", "", th.th_output(ch))


def test_a_map_mark_is_one_character_with_its_colour(world: GameWorld) -> None:
    assert [is_map_mark(m) for m in ("@GE", "E", "@@", "@b@1*@n", "@6 @n")] == [True] * 5
    assert [is_map_mark(m) for m in ("EE", "", "@G", "a\n")] == [False] * 4
    raw = json.loads(json.dumps(SPACE))
    raw["number"], raw["shapes"][1]["display"] = 5, "EE"
    with pytest.raises(LoadError):
        world_json.area_loads(world, "5.json", json.dumps(raw))
    raw["overrides"][0]["display"] = ""
    problems = admin_rules.area_problems(world, world_json.AreaFile.model_validate(raw))
    assert problems == {
        "shapes.1.display: one character, with its colour (@GE)",
        "overrides.0.display: one character, with its colour (@GE)",
    }
    assert admin_rules.area_problems(world, world_json.AreaFile.model_validate(SPACE)) == set()


def test_the_files_and_the_database_keep_the_marks(world: GameWorld) -> None:
    g = world
    area = g.areas[2]
    assert area.shapes[1].display == "@GE" and area.overrides[C(1, 0, 0)].display == "@yQ"
    assert nn(area.look(C(1, 0, 0))).display == "@yQ" and nn(area.look(C(0, 1, 0))).display == "@GE"
    assert nn(area.look(C(5, 5, 0))).display is None
    text = world_json.area_dumps(area)
    del g.areas[2]
    assert world_json.area_dumps(world_json.area_loads(g, "2.json", text)) == text
    g.next_area = 3
    assert save_area(g, g.areas[2])
    stored = cast("world_json.AreaFile", g.world_store.all("areas")[0])
    assert [s.display for s in stored.shapes] == [None, "@GE"] and stored.overrides[0].display == "@yQ"
    for kind in ("areas", "structure_prototypes", "vehicle_prototypes"):
        definitions = admin_schema.schema(g, kind)["definitions"]
        assert definitions["ShapeFile"]["properties"]["display"]["title"] == "Map mark", kind
        assert definitions["OverrideFile"]["properties"]["display"]["title"] == "Map mark", kind


def test_areaedit_sets_a_shapes_and_an_overrides_mark(world: GameWorld) -> None:
    g = world
    ch = _staff(g, g.at(300))
    for line in ("areaedit 2", "s", "1", "m", "EE"):
        th.th_type(ch, line)
    assert "A map mark is one character, with its colour (@GE)." in th.th_output(ch)
    for line in ("m", "@CF", "q", "q", "o", "n", "4:0:0", "9", "@m&", "q", "q", "q", "y"):
        th.th_type(ch, line)
    area = g.areas[2]
    assert area.shapes[0].display == "@CF" and area.overrides[C(4, 0, 0)].display == "@m&"
    for line in ("areaedit 2", "o", "n", "4:0:0", "9", "", "q", "q", "q", "y"):
        th.th_type(ch, line)
    assert g.areas[2].overrides[C(4, 0, 0)].display is None


def test_a_shapes_mark_is_its_tiles_own_unless_an_override_says(world: GameWorld) -> None:
    g = world
    area = Area(g, number=7, name="Marks", zone_number=zone_vnum(3))
    area.shapes = [Shape(ShapeKind.BOX, reach={Direction.EAST: 2}, sector=Sector.SPACE, display="@b*")]
    area.overrides[C(1, 0, 0)] = TileOverride(name="Plain")
    area.overrides[C(2, 0, 0)] = TileOverride(display="@DS")
    assert [nn(area.look(C(x, 0, 0))).display for x in range(3)] == ["@b*", "@b*", "@DS"]

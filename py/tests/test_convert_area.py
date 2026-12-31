"""dbat.convert_area: the Area made exactly from a region's rooms, laid out by their exits (PYTHON_PORT.md, "Places").

The tests' world gets a small sea of its own, rooms of zone 4 six wide and four high, each with exits to its eight
neighbours: in the north-west corner the first, 90000, numbered along each row from the west, the rows from the north.
In it an island two by two, and a rock. Where it wraps, the exits off each edge lead in at the other."""

from __future__ import annotations

import dataclasses
from collections.abc import Iterator
from pathlib import Path

import pytest

from dbat import convert_area as module
from dbat.consts import Direction, ExitFlag, PlaceSpecial, RoomFlag, Sector
from dbat.convert_area import (
    ConvertFailed,
    Region,
    boxes,
    check,
    convert_area,
    disagreements,
    main,
    make_area,
    place,
)
from dbat.convert_space import read_back
from dbat.entities import Room
from dbat.entities.areas import Area, Coordinates, ShapeKind, TileOverride
from dbat.entities.resets import LoadMob
from dbat.entities.room import Exit
from dbat.harness import th
from dbat.storage.world import save_zone
from dbat.structs import ExtraDescription, GameWorld
from dbat.systems.spec_procs import auction, dump, pet_shops
from dbat.util.asserts import nn
from dbat.vnum import mob_vnum, room_vnum, trig_vnum, zone_vnum

C = Coordinates
W, H = 6, 4
FLAT = (Direction.NORTH, Direction.EAST, Direction.SOUTH, Direction.WEST,
        Direction.NORTHEAST, Direction.NORTHWEST, Direction.SOUTHEAST, Direction.SOUTHWEST)  # fmt: skip
ISLAND = {C(2, 1), C(3, 1), C(2, 2), C(3, 2)}
ROCK = C(5, 0)


def _number(at: Coordinates) -> room_vnum:
    return room_vnum(90000 + (H - 1 - at.y) * W + at.x)


def _build(g: GameWorld, wrap: bool) -> None:
    zone = nn(g.zone(zone_vnum(4)))
    cells = [C(x, y) for y in range(H) for x in range(W)]
    for at in cells:
        room = Room(g)
        room.number, room.zone = _number(at), zone
        room.name, room.description, room.sector_type = "The Sea", "Waves.\r\n", Sector.WATER
        if at in ISLAND:
            room.name, room.description, room.sector_type = "An Island", "Sand.\r\n", Sector.FIELD
        elif at == ROCK:
            room.name = "A Rock"
        g.put_room(room)
    for at in cells:
        for way in FLAT:
            there = nn(at.step(way))
            if wrap:
                there = C(there.x % W, there.y % H)
            elif not (0 <= there.x < W and 0 <= there.y < H):
                continue
            nn(g.room(_number(at))).set_exit(way, Exit(to_room=g.at(_number(there))))


def _region(**changes: object) -> Region:
    region = Region("The Sea", frozenset(_number(C(x, y)) for y in range(H) for x in range(W)), room_vnum(90000),
                    C(0, H - 1), (W, H))  # fmt: skip
    return dataclasses.replace(region, **changes)  # pyright: ignore[reportArgumentType]


@pytest.fixture
def world() -> Iterator[GameWorld]:
    g = th.th_boot_at(1_800_000_000)
    _build(g, wrap=True)
    yield g
    th.th_shutdown(g)


def _made(g: GameWorld, region: Region) -> tuple[Area, dict[Coordinates, room_vnum]]:
    rooms = place(g, region)
    assert disagreements(g, region, rooms) == []
    area = read_back(g, make_area(g, region, rooms, 7, zone_vnum(4)))
    assert check(area, g, region, rooms) == []
    return area, rooms


def test_a_wrapping_sea_is_one_area_each_tile_its_room(world: GameWorld) -> None:
    g = world
    area, rooms = _made(g, _region())
    assert rooms == {C(x, y): _number(C(x, y)) for y in range(H) for x in range(W)}
    assert area.wrap == (W, H) and area.destination == C(0, 3) and area.old_rooms == rooms
    assert (area.tile_name, area.description) == ("The Sea", "Waves.\r\n")
    assert all(s.kind is ShapeKind.BOX for s in area.shapes)
    assert list(area.overrides) == [ROCK]  # (the island is a Box; the rock too small for one)
    assert nn(area.look(C(2, 2))).name == "An Island" and nn(area.look(ROCK)).name == "A Rock"
    assert area.way(C(0, 3), Direction.WEST) == C(5, 3)  # (off one edge, in at the other)
    assert area.way(C(0, 3), Direction.NORTHWEST) == C(5, 0)
    assert area.way(C(5, 0), Direction.SOUTHEAST) == C(0, 3)


def test_an_exit_that_disagrees_stops_it_unless_fixed_to_the_grid(world: GameWorld) -> None:
    g = world
    stray = _number(C(1, 3))
    nn(g.room(stray)).set_exit(Direction.NORTHEAST, Exit(to_room=g.at(_number(C(3, 3)))))  # (not next door)
    rooms = place(g, _region())
    assert disagreements(g, _region(), rooms) == [
        f"room {stray}'s exit northeast leads to room {_number(C(3, 3))}, at 3:3:0, not next door (2:0:0)"
    ]
    fixed = _region(to_grid=frozenset({(stray, Direction.NORTHEAST)}))
    area, _ = _made(g, fixed)
    assert area.way(C(1, 3), Direction.NORTHEAST) == C(2, 0)  # (as the grid has it)
    fine = _region(to_grid=frozenset({(stray, Direction.EAST)}))
    assert disagreements(g, fine, place(g, fine)) == [
        f"room {stray}'s exit east leads next door already: nothing to fix",
        f"room {stray}'s exit northeast leads to room {_number(C(3, 3))}, at 3:3:0, not next door (2:0:0)",
    ]


def test_an_irregular_region_with_a_hole() -> None:
    g = th.th_boot_at(1_800_000_000)
    try:
        _build(g, wrap=False)
        hole = C(2, 1)
        region = _region(rooms=_region().rooms - {_number(hole)}, wrap=(0, 0))
        area, rooms = _made(g, region)
        assert hole not in rooms and not area.has_tile(hole) and not area.has_tile(C(-1, 3))
        area.overrides[hole] = TileOverride(sector=Sector.FIELD)
        assert check(area, g, region, rooms) == ["2:1:0, where no room was, is a tile"]
        del area.overrides[hole]
        assert area.wrap == (0, 0) and area.way(C(0, 3), Direction.WEST) is None
        out = area.way(C(1, 1), Direction.EAST)  # (to the hole's room, still a room)
        assert isinstance(out, Exit) and out.to_room.vnum == _number(hole)
    finally:
        th.th_shutdown(g)


def test_a_door_resets_triggers_extras_and_a_way_out_go_on_overrides(world: GameWorld) -> None:
    g = world
    here, there = C(0, 1), C(1, 1)
    door = nn(nn(g.room(_number(here))).exit(Direction.EAST))
    door.exit_info, door.keyword = ExitFlag.ISDOOR, "gate"
    room = nn(g.room(_number(C(4, 3))))
    room.resets = [LoadMob(mob=mob_vnum(300), limit=1, room_limit=1)]
    room.proto_script = [trig_vnum(300)]
    room.ex_description = [ExtraDescription("gull", "It cries.\r\n")]
    room.set_exit(Direction.DOWN, Exit(to_room=g.at(300)))
    area, _ = _made(g, _region())
    out = area.way(here, Direction.EAST)
    assert isinstance(out, Exit) and out.keyword == "gate" and ExitFlag.ISDOOR in out.exit_info
    assert out.to_room.area == 7 and out.to_room.at == there
    o = area.overrides[C(4, 3)]
    assert o.resets == room.resets and o.triggers == [trig_vnum(300)]
    assert [x.keyword for x in o.extra_descriptions or []] == ["gull"]
    down = area.way(C(4, 3), Direction.DOWN)
    assert isinstance(down, Exit) and down.to_room.vnum == room_vnum(300)


def test_a_tile_not_as_its_room_is_found(world: GameWorld) -> None:
    g = world
    region = _region()
    rooms = place(g, region)
    area = read_back(g, make_area(g, region, rooms, 7, zone_vnum(4)))
    nn(g.room(_number(C(2, 2)))).name = "A Beach"
    del nn(g.room(_number(C(0, 0)))).exits[Direction.NORTH]
    assert check(area, g, region, rooms) == [
        "0:0:0 (room 90018): its exits differ",
        "2:2:0 (room 90008): its name differs",
    ]


def test_what_cant_be_made(world: GameWorld, monkeypatch: pytest.MonkeyPatch) -> None:
    g = world
    with pytest.raises(ConvertFailed, match="1 room can't be placed: 300"):
        place(g, _region(rooms=_region().rooms | {room_vnum(300)}))
    with pytest.raises(ConvertFailed, match="there is no room 99999"):
        place(g, _region(rooms=_region().rooms | {room_vnum(99999)}))
    with pytest.raises(ConvertFailed, match="beyond the wrap"):
        place(g, _region(at=C(6, 0)))
    region = _region()
    rooms = place(g, region)
    nn(g.room(_number(C(1, 1)))).func = object()
    with pytest.raises(ConvertFailed, match="room 90013's special procedure needs a room"):
        make_area(g, region, rooms, 7, None)
    nn(g.room(_number(C(1, 1)))).func = None
    monkeypatch.setattr(module, "MOST_SHAPES", 1)
    with pytest.raises(ConvertFailed, match="it would take 2 Boxes, more than 1"):
        make_area(g, region, rooms, 7, None)


def test_a_rooms_special_procedure_goes_on_its_tiles_override(world: GameWorld) -> None:
    g = world
    region = _region()
    rooms = place(g, region)
    auctions, pit = _number(C(1, 1)), _number(C(4, 2))
    nn(g.room(auctions)).func = auction
    nn(g.room(pit)).room_flags |= RoomFlag.DEATH
    nn(g.room(pit)).func = dump
    g.config_info.play.dts_are_dumps = True  # (the pit's dump is its flag's, which its tile has too)
    area = read_back(g, make_area(g, region, rooms, 7, None))
    assert check(area, g, region, rooms) == []
    assert area.overrides[C(1, 1)].special is PlaceSpecial.AUCTION
    assert area.overrides[C(4, 2)].special is None
    area.overrides[C(1, 1)].special = PlaceSpecial.DUMP
    assert check(area, g, region, rooms) == [f"1:1:0 (room {auctions.value}): its special procedure differs"]
    nn(g.room(auctions)).func = pet_shops
    with pytest.raises(ConvertFailed, match=f"room {auctions.value}'s special procedure needs a room"):
        make_area(g, region, rooms, 7, None)


def test_boxes_the_largest_first() -> None:
    a: module.Body = (Sector.FIELD, "a", "", module.RoomFlag(0), 0)
    b: module.Body = (Sector.FIELD, "b", "", module.RoomFlag(0), 0)
    cells: dict[Coordinates, module.Body] = {C(x, y): a for x in range(5) for y in range(3)}
    cells[C(4, 2)] = b  # (a corner of b: too small for a Box)
    cells |= {C(x, y): a for x in range(3) for y in (3, 4)}  # (two rows of three on top)
    made = boxes(cells)
    assert made[0] == (a, C(0, 0), C(2, 4))  # 3 by 5, the largest
    covered = {C(x, y) for _, sw, ne in made for x in range(sw.x, ne.x + 1) for y in range(sw.y, ne.y + 1)}
    assert C(4, 2) not in covered and len(covered) == sum(1 for c in covered if cells[c] == a)
    assert all((ne.x - sw.x + 1) * (ne.y - sw.y + 1) >= module.SMALLEST_BOX for _, sw, ne in made)


@pytest.fixture
def data(world: GameWorld) -> Path:
    assert save_zone(world, world.zone(zone_vnum(4)))
    return Path.cwd()


def test_alone_it_only_reports(data: Path, capsys: pytest.CaptureFixture[str]) -> None:
    report = convert_area(data, _region())
    assert (report.zone, report.tiles, report.shapes, report.overrides) == (4, 24, 2, 1)
    assert (report.exits_in, report.exits_out, report.resets, report.triggers) == (0, 0, 0, 0)
    assert not (data / "world/areas").exists()  # (nothing written)
    args = [str(data), "90000", "90023", "90000", "0", "3", "--wrap", "6", "4", "--name", "The Sea"]
    assert main(args) == 0
    assert "The Sea, in zone 4, would be 24 tiles" in capsys.readouterr().out
    assert main([str(data), "90000", "90023", "90000", "0", "3"]) == 1  # (without the wrap, its exits disagree)
    assert "disagree with the layout" in capsys.readouterr().err


def test_nothing_is_made_without_a_database(tmp_path: Path) -> None:
    with pytest.raises(ConvertFailed, match="the database has no world"):
        convert_area(tmp_path, _region())

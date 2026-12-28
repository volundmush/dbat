"""dbat.convert_space: a TEST Area made from the rooms a map places on a grid, beside them (PYTHON_PORT.md, "Places").

The tests' world gets a small space of its own: 4 by 3 rooms of zone 4, numbered out of order, most of them alike; one a
nebula, one with something to look at, one with a way in to room 300, two neighbours with no way between them, and two
with a door between them."""

from __future__ import annotations

import contextlib
from collections.abc import Iterator
from pathlib import Path

import pytest

from dbat.consts import BootMode, Direction, ExitFlag, RoomFlag, Sector
from dbat.convert_space import NAME, ConvertFailed, check, convert_space, read_map
from dbat.dg.program import lex
from dbat.entities import Room
from dbat.entities.areas import STEPS, Coordinates
from dbat.entities.game_world import game_world_create
from dbat.entities.resets import AttachTrigger, LoadMob
from dbat.entities.room import Exit
from dbat.harness import th
from dbat.storage import files
from dbat.storage.world import boot_index, load_areas, load_zones, save_triggers, save_zone
from dbat.structs import ExtraDescription, GameWorld
from dbat.util.asserts import nn
from dbat.vnum import mob_vnum, room_vnum, zone_vnum

C = Coordinates
_ROWS, _COLS = 3, 4
_NUMBERS = [
    90107,
    90100,
    90111,
    90104,
    90102,
    90109,
    90101,
    90110,
    90103,
    90105,
    90108,
    90106,
]  # row by row, from the top
_SIZE = (_ROWS, _COLS)


def _map() -> dict[Coordinates, room_vnum]:
    return {C(i % _COLS, _ROWS - 1 - i // _COLS, 0): room_vnum(n) for i, n in enumerate(_NUMBERS)}


def _build(g: GameWorld) -> None:
    """The space, as rooms of zone 4, saved; and its map."""
    zone = nn(g.zone(zone_vnum(4)))
    rooms = _map()
    for n in rooms.values():
        room = Room(g)
        room.number, room.name, room.description = n, "Depths of Space", "It is dark.\r\n"
        room.sector_type, room.room_flags, room.zone = Sector.SPACE, RoomFlag.SPACE, zone
        g.put_room(room)
    for at, n in rooms.items():
        for way in STEPS:
            there = nn(at.step(way))
            if there in rooms:
                nn(g.room(n)).set_exit(way, Exit(to_room=g.at(rooms[there])))
    nebula = nn(g.room(rooms[C(1, 1, 0)]))
    nebula.name, nebula.room_flags = "A purple nebula", RoomFlag.SPACE | RoomFlag.NEBULA
    nn(g.room(rooms[C(2, 1, 0)])).ex_description = [ExtraDescription("comet", "It glows.\r\n")]
    nn(g.room(rooms[C(3, 0, 0)])).set_exit(Direction.INSIDE, Exit(to_room=g.at(300)))
    del nn(g.room(rooms[C(0, 2, 0)])).exits[Direction.EAST]
    del nn(g.room(rooms[C(1, 2, 0)])).exits[Direction.WEST]
    door = nn(nn(g.room(rooms[C(2, 2, 0)])).exit(Direction.EAST))
    door.exit_info, door.keyword = ExitFlag.ISDOOR, "hatch"
    assert save_zone(g, zone)
    files.replace(
        "surface.map", "".join(" ".join(map(str, _NUMBERS[r * _COLS : (r + 1) * _COLS])) + "\n" for r in range(_ROWS))
    )


@pytest.fixture
def data() -> Iterator[Path]:
    """A booted fixture world's data folder, with the space in it; the game itself is left alone."""
    g = th.th_boot_at(1_800_000_000)
    _build(g)
    yield Path.cwd()
    th.th_shutdown(g)


def _reload(data: Path) -> GameWorld:
    with contextlib.chdir(data):
        g = th.th_store(game_world_create())
        boot_index(g, BootMode.TRG)
        load_zones(g)
        load_areas(g)
    return g


def test_the_map_is_read_with_north_up() -> None:
    rooms = read_map(" ".join(map(str, _NUMBERS)), *_SIZE)
    assert rooms[C(0, 2, 0)] == room_vnum(90107) and rooms[C(3, 2, 0)] == room_vnum(90104)  # the top row
    assert rooms[C(0, 0, 0)] == room_vnum(90103) and len(rooms) == 12
    with pytest.raises(ConvertFailed, match="isn't 3 rows of 4 room numbers"):
        read_map("1 2 3", *_SIZE)
    with pytest.raises(ConvertFailed, match="isn't 3 rows"):
        read_map(" ".join(["x", *map(str, _NUMBERS[1:])]), *_SIZE)
    with pytest.raises(ConvertFailed, match=r"room 90107 is on the map twice, at 0:2:0 and 1:2:0"):
        read_map(" ".join(map(str, [90107, *_NUMBERS[:-1]])), *_SIZE)


def test_the_area_is_made_beside_the_rooms_and_each_tile_is_its_room(data: Path) -> None:
    report = convert_space(data, size=_SIZE)
    assert (report.tiles, report.overrides, report.exits_out, report.zone, report.triggers) == (12, 6, 1, 4, 0)
    g = _reload(data)
    area = g.areas[report.number]
    assert area.name == NAME and area.zone_number == zone_vnum(4) and area.sector is None
    assert (area.tile_name, area.description, area.flags) == ("Depths of Space", "It is dark.\r\n", RoomFlag.SPACE)
    assert area.old_rooms == _map()
    assert check(area, g, _map()) == []
    assert all(g.room(room_vnum(n)) is not None for n in _NUMBERS)  # the rooms are as they were
    # what differs, and only that
    assert sorted(area.overrides) == sorted([C(1, 1, 0), C(2, 1, 0), C(3, 0, 0), C(0, 2, 0), C(1, 2, 0), C(2, 2, 0)])
    nebula = area.overrides[C(1, 1, 0)]
    assert (nebula.name, nebula.flags, nebula.description, nebula.sector) == (
        "A purple nebula",
        RoomFlag.SPACE | RoomFlag.NEBULA,
        None,
        None,
    )
    assert [(x.keyword, x.description) for x in nn(area.overrides[C(2, 1, 0)].extra_descriptions)] == [
        ("comet", "It glows.\r\n")
    ]
    assert str(nn(area.overrides[C(3, 0, 0)].exits[Direction.INSIDE]).to_room) == "#R300"
    assert area.overrides[C(0, 2, 0)].exits == {Direction.EAST: None}
    assert area.overrides[C(1, 2, 0)].exits == {Direction.WEST: None}
    hatch = nn(area.overrides[C(2, 2, 0)].exits[Direction.EAST])
    assert (hatch.keyword, hatch.exit_info, str(hatch.to_room)) == ("hatch", ExitFlag.ISDOOR, "#A:3:2:0")  # (its own)
    assert str(nn(nn(area.tile(C(2, 2, 0))).exit(Direction.EAST)).to_room) == f"#A{area.number}:3:2:0"


def test_a_rooms_triggers_go_to_its_tile_and_a_second_run_is_refused(data: Path) -> None:
    g = _reload(data)
    trigger = next(t for t, _ in g.trigger_prototypes.visit())
    load = LoadMob(mob=mob_vnum(300), limit=1, room_limit=1, then=[AttachTrigger(trigger)])
    room = nn(g.room(room_vnum(90100)))
    room.resets = [load, AttachTrigger(trigger)]
    room.proto_script = [trigger]
    proto = nn(g.trigger_prototypes.find(trigger))
    proto.program = lex("if %self.vnum% == 90100\n  wecho here\nend\nif %self.vnum% == 300\nend", "")
    with contextlib.chdir(data):
        assert save_zone(g, g.zone(zone_vnum(4)))
        assert save_triggers(nn(g.zone_holding(trigger.value)))
    report = convert_space(data, size=_SIZE)
    assert (report.triggers, report.own_numbers) == (1, 1)  # (300 isn't a space room)
    made = _reload(data).areas[report.number]
    assert check(made, g, _map()) == []
    at = next(at for at, n in _map().items() if n == room_vnum(90100))
    assert made.overrides[at].resets == [load, AttachTrigger(trigger)] and made.overrides[at].triggers == [trigger]
    room.proto_script = []
    assert check(made, g, _map()) == [f"{at} (room 90100): its triggers differ"]
    with pytest.raises(ConvertFailed, match=r"there is a Space \(test\) Area already"):
        convert_space(data, size=_SIZE)


def test_a_tile_not_as_its_room_is_found(data: Path) -> None:
    report = convert_space(data, size=_SIZE)
    g = _reload(data)
    area = g.areas[report.number]
    area.overrides[C(1, 1, 0)].name = "A green nebula"
    del area.old_rooms[C(0, 0, 0)]
    area.overrides[C(0, 2, 0)].exits.clear()
    wrong = check(area, g, _map())
    assert wrong == [
        "0:0:0 (room 90103): its old room number is None",
        "0:2:0 (room 90107): its exits differ",
        "1:1:0 (room 90109): its name differs",
    ]


def test_nothing_is_made_from_what_cant_be(data: Path, tmp_path: Path) -> None:
    with pytest.raises(ConvertFailed, match="the database has no world"):
        convert_space(tmp_path, size=_SIZE)
    files.replace(str(data / "surface.map"), " ".join(["90199", *map(str, _NUMBERS[1:])]))
    with pytest.raises(ConvertFailed, match="the map has room 90199 at 0:2:0, and there is no such room"):
        convert_space(data, size=_SIZE)
    files.replace(str(data / "surface.map"), " ".join(map(str, _NUMBERS)))
    with pytest.raises(ConvertFailed, match="there is no zone 77"):
        convert_space(data, zone=77, size=_SIZE)
    assert not (data / "world/areas").exists()

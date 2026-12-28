"""dbat.convert_space: the Area made from the rooms a map places on a grid (PYTHON_PORT.md, "Places").

The tests' world gets a small space of its own, 14 by 9 rooms of zone 4: a planet (High Orbit, its Near and Not Far
rings, a way down to room 300; beside it, a tile no mob may enter), a star (its edge and centre), a nebula that is a
Round already, a stray asteroid, a tile no mob may enter, one with something to look at, one with a reset, two
neighbours with a door between them and two with no way between them."""

from __future__ import annotations

import contextlib
from collections.abc import Iterator
from pathlib import Path

import pytest

from dbat.consts import BootMode, Direction, ExitFlag, RoomFlag, Sector
from dbat.convert_space import (
    DISPLAY_FLAGS,
    NAME,
    ConvertFailed,
    check,
    convert_space,
    fit,
    make_area,
    old_mark,
    read_back,
    read_map,
    reshaped,
)
from dbat.dg.program import lex
from dbat.entities import Room
from dbat.entities.areas import STEPS, Coordinates, ShapeKind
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
_ROWS, _COLS = 9, 14
_SIZE = (_ROWS, _COLS)
PLAIN = "@WDepths of Space"
EARTH, SOL, NEBULA = C(3, 3), C(10, 6), C(12, 1)
ASTEROID, NOMOB, COMET, RESET, TIP = C(7, 0), C(13, 8), C(7, 5), C(7, 8), C(3, 0)


def _number(at: Coordinates) -> room_vnum:
    return room_vnum(90000 + at.y * _COLS + at.x)


def _map() -> dict[Coordinates, room_vnum]:
    return {C(x, y): _number(C(x, y)) for y in range(_ROWS) for x in range(_COLS)}


def _ring(centre: Coordinates, at: Coordinates) -> int:
    return max(abs(at.x - centre.x), abs(at.y - centre.y))


def _corner(centre: Coordinates, at: Coordinates) -> bool:
    return abs(at.x - centre.x) == abs(at.y - centre.y) == 2


def _dress(room: Room, at: Coordinates) -> None:
    """The room at as the map has it."""
    if _ring(EARTH, at) <= 2:
        ring = _ring(EARTH, at)
        room.name = ("@cHigh @gEarth @yOrbit@n", "@WSpace Near @gEarth@n", "@WSpace Not Far From @gEarth@n")[ring]
        if not _corner(EARTH, at):  # (as the corners weren't)
            room.room_flags |= RoomFlag.EORBIT
    elif _ring(SOL, at) <= 2 and not _corner(SOL, at):
        room.name = "@WCenter of the @CSol @yStar@n" if at == SOL else "@WEdge of the @CSol @yStar@n"
        room.room_flags |= RoomFlag.STAR
    elif abs(at.x - NEBULA.x) + abs(at.y - NEBULA.y) <= 1:
        room.name, room.description = "@WMass of a @mPurple @WNebula@n", "It glows purple.\r\n"
        room.room_flags |= RoomFlag.NEBULA
    elif at == ASTEROID:
        room.name = "@yA Stray Asteroid@n"
        room.room_flags |= RoomFlag.ASTERO


def _build(g: GameWorld) -> None:
    """The space, as rooms of zone 4, saved; and its map."""
    zone = nn(g.zone(zone_vnum(4)))
    rooms = _map()
    for at, n in rooms.items():
        room = Room(g)
        room.number, room.name, room.description = n, PLAIN, "It is dark.\r\n"
        room.sector_type, room.room_flags, room.zone = Sector.SPACE, RoomFlag.SPACE, zone
        _dress(room, at)
        g.put_room(room)
    for at, n in rooms.items():
        for way in STEPS:
            there = nn(at.step(way))
            if there in rooms:
                nn(g.room(n)).set_exit(way, Exit(to_room=g.at(rooms[there])))
    nn(g.room(rooms[EARTH])).set_exit(Direction.DOWN, Exit(to_room=g.at(300)))
    nn(g.room(rooms[NOMOB])).room_flags |= RoomFlag.NOMOB
    nn(g.room(rooms[TIP])).room_flags |= RoomFlag.NOMOB  # (the planet's Round takes it: reshaped)
    nn(g.room(rooms[COMET])).ex_description = [ExtraDescription("comet", "It glows.\r\n")]
    nn(g.room(rooms[RESET])).resets = [LoadMob(mob=mob_vnum(300), limit=1, room_limit=1)]
    del nn(g.room(rooms[C(0, 8)])).exits[Direction.EAST]
    del nn(g.room(rooms[C(1, 8)])).exits[Direction.WEST]
    door = nn(nn(g.room(rooms[C(2, 8)])).exit(Direction.EAST))
    door.exit_info, door.keyword = ExitFlag.ISDOOR, "hatch"
    assert save_zone(g, zone)
    lines = (" ".join(str(rooms[C(x, y)].value) for x in range(_COLS)) for y in reversed(range(_ROWS)))
    files.replace("surface.map", "".join(f"{line}\n" for line in lines))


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
    numbers = [90107, 90100, 90111, 90104, 90102, 90109, 90101, 90110, 90103, 90105, 90108, 90106]
    rooms = read_map(" ".join(map(str, numbers)), 3, 4)
    assert rooms[C(0, 2, 0)] == room_vnum(90107) and rooms[C(3, 2, 0)] == room_vnum(90104)  # the top row
    assert rooms[C(0, 0, 0)] == room_vnum(90103) and len(rooms) == 12
    with pytest.raises(ConvertFailed, match="isn't 3 rows of 4 room numbers"):
        read_map("1 2 3", 3, 4)
    with pytest.raises(ConvertFailed, match="isn't 3 rows"):
        read_map(" ".join(["x", *map(str, numbers[1:])]), 3, 4)
    with pytest.raises(ConvertFailed, match=r"room 90107 is on the map twice, at 0:2:0 and 1:2:0"):
        read_map(" ".join(map(str, [90107, *numbers[:-1]])), 3, 4)


def test_the_old_radars_marks_and_the_flags_it_read() -> None:
    """In the old radar's order: Earth's orbit before a nebula, Zenith and the Blasted Asteroid by their numbers."""
    assert old_mark(RoomFlag.EORBIT | RoomFlag.NEBULA, 1) == "@GE"
    assert old_mark(RoomFlag.NEBULA | RoomFlag.STATION, 1) == "@m&"
    assert old_mark(RoomFlag.SPACE, 50772) == "@cZ" and old_mark(RoomFlag.ASTERO, 38028) == "@yQ"
    assert old_mark(RoomFlag.STAR, 1) == "@6 @n" and old_mark(RoomFlag.WORMHO, 1) == "@b@1*@n"
    assert old_mark(RoomFlag.SPACE | RoomFlag.NOMOB, 1) is None
    assert RoomFlag.NEBULA not in DISPLAY_FLAGS and RoomFlag.STAR in DISPLAY_FLAGS


def test_rounds_are_fitted_to_a_group_and_what_it_surrounds() -> None:
    """A planet's outer ring holds its inner one; the same reach every way; within the map; as many as cover 5 more
    tiles each."""
    square = {C(x, y) for x in range(1, 6) for y in range(1, 6)}
    ring = square - {C(x, y) for x in range(2, 5) for y in range(2, 5)}
    assert fit(ring, C(13, 8)) == [(C(3, 3), 3)]  # (the square and its four tips)
    assert fit(ring, C(5, 5)) == [(C(3, 3), 2)]  # (within the map: the rest are overrides)
    star = square - {C(1, 1), C(1, 5), C(5, 1), C(5, 5)}
    assert fit(star, C(13, 8)) == [(C(3, 3), 2)]  # (not stretched, though an ellipse is nearer)
    assert fit({C(x, 0) for x in range(12)}, C(13, 8)) == []  # (a Round covers no more than 3 of a line)
    assert fit({C(x, y) for x in range(9) for y in range(4)}, C(13, 8)) == [(C(4, 2), 2), (C(6, 2), 2)]


def test_the_area_has_shapes_and_each_tile_is_its_room_or_counted(data: Path) -> None:
    g = _reload(data)
    rooms = _map()
    area = make_area(g, rooms, 7, zone_vnum(4))
    again = read_back(g, area)
    assert check(again, g, rooms) == []
    assert (area.name, area.tile_name, area.flags) == (NAME, PLAIN, RoomFlag.SPACE)
    assert area.old_rooms == rooms
    box, *rounds = area.shapes
    assert box.kind is ShapeKind.BOX and box.reach == {Direction.EAST: 13, Direction.NORTH: 8}
    shown = [
        (s.name, s.centre, s.reach[Direction.EAST], s.reach[Direction.NORTH], s.display, s.priority) for s in rounds
    ]
    assert shown == [
        ("@WSpace Not Far From @gEarth@n", EARTH, 3, 3, "@GE", 1),
        ("@WEdge of the @CSol @yStar@n", SOL, 2, 2, "@6 @n", 2),
        ("@WSpace Near @gEarth@n", EARTH, 1, 1, "@GE", 3),
        ("@WMass of a @mPurple @WNebula@n", NEBULA, 1, 1, "@m&", 4),
    ]  # (the larger under the smaller)
    assert rounds[0].flags == RoomFlag.SPACE and rounds[3].flags == RoomFlag.SPACE | RoomFlag.NEBULA
    orbit = area.overrides[EARTH]
    assert (orbit.name, orbit.display, orbit.flags) == ("@cHigh @gEarth @yOrbit@n", None, None)  # (the Near Round's)
    assert str(nn(orbit.exits[Direction.DOWN]).to_room) == "#R300"
    centre = area.overrides[SOL]
    assert (centre.name, centre.display) == ("@WCenter of the @CSol @yStar@n", None)  # (the Round's star)
    stray = area.overrides[ASTEROID]
    assert (stray.name, stray.display, stray.flags) == ("@yA Stray Asteroid@n", "@y:", None)  # (ASTERO: its mark)
    assert area.overrides[NOMOB].flags == RoomFlag.SPACE | RoomFlag.NOMOB
    tip = area.overrides[TIP]  # (plain space the planet's Round takes: but no mob may enter, as before)
    assert (tip.name, tip.flags) == (None, RoomFlag.SPACE | RoomFlag.NOMOB)
    look = nn(again.look(TIP))
    assert (look.name, look.display) == ("@WSpace Not Far From @gEarth@n", "@GE")
    near = area.overrides[C(2, 2)]  # (a corner of the Near ring, its Round leaves out: as its room is)
    assert (near.name, near.display) == ("@WSpace Near @gEarth@n", None)
    assert nn(again.look(C(2, 2))).display == "@GE"  # (the Round's under it)
    assert area.overrides[RESET].resets == [LoadMob(mob=mob_vnum(300), limit=1, room_limit=1)]
    assert [(x.keyword, x.description) for x in nn(area.overrides[COMET].extra_descriptions)] == [
        ("comet", "It glows.\r\n")
    ]
    assert area.overrides[C(0, 8)].exits == {Direction.EAST: None}
    hatch = nn(area.overrides[C(2, 8)].exits[Direction.EAST])
    assert (hatch.keyword, hatch.exit_info, str(hatch.to_room)) == ("hatch", ExitFlag.ISDOOR, "#A:3:8:0")
    # the planet's Round takes four tiles of plain space, its tips; its corners, which weren't Earth's orbit, show it
    assert reshaped(again, g, rooms) == [
        "@WDepths of Space: 74 rooms; 70 tiles now, 70 of them as before",
        "@WSpace Not Far From @gEarth@n: 16 rooms; 20 tiles now, 16 of them as before",
        "4 tiles of a room's name marked where the old radar drew space",
    ]


def test_a_tile_not_as_its_room_is_found(data: Path) -> None:
    g = _reload(data)
    rooms = _map()
    area = read_back(g, make_area(g, rooms, 7, zone_vnum(4)))
    area.overrides[ASTEROID].description = "A rock."
    area.overrides[RESET].resets = []
    area.overrides[NOMOB].flags = RoomFlag.SPACE
    area.overrides[C(0, 8)].exits.clear()
    del area.old_rooms[C(0, 0)]
    area.shapes[4].display = "@YS"  # (the nebula's, a Shape giving its rooms' name)

    def at(where: Coordinates, what: str) -> str:
        return f"{where} (room {_number(where).value}): {what}"

    nebula = sorted(c for c in rooms if abs(c.x - NEBULA.x) + abs(c.y - NEBULA.y) <= 1)
    assert check(area, g, rooms) == [
        at(C(0, 0), "its old room number is None"),
        at(C(0, 8), "its exits differ"),
        at(ASTEROID, "its description differs"),
        at(RESET, "its resets differ"),
        *(at(c, "its mark differs") for c in nebula),
        at(NOMOB, "its flags differ"),
    ]


def test_a_rooms_triggers_go_to_its_tile(data: Path) -> None:
    g = _reload(data)
    trigger = next(t for t, _ in g.trigger_prototypes.visit())
    load = LoadMob(mob=mob_vnum(300), limit=1, room_limit=1, then=[AttachTrigger(trigger)])
    room = nn(g.room(room_vnum(90001)))
    room.resets = [load, AttachTrigger(trigger)]
    room.proto_script = [trigger]
    proto = nn(g.trigger_prototypes.find(trigger))
    proto.program = lex("if %self.vnum% == 90001\n  wecho here\nend\nif %self.vnum% == 300\nend", "")
    with contextlib.chdir(data):
        assert save_zone(g, g.zone(zone_vnum(4)))
        assert save_triggers(nn(g.zone_holding(trigger.value)))
    report = convert_space(data, size=_SIZE)
    assert (report.triggers, report.own_numbers, report.resets) == (1, 1, 3)  # (300 isn't a space room)
    rooms = _map()
    made = read_back(g, make_area(g, rooms, 7, zone_vnum(4)))
    assert check(made, g, rooms) == []
    tile = made.overrides[C(1, 0)]
    assert tile.resets == [load, AttachTrigger(trigger)] and tile.triggers == [trigger]
    room.proto_script = []
    assert check(made, g, rooms) == ["1:0:0 (room 90001): its triggers differ"]


def test_alone_it_only_reports(data: Path) -> None:
    report = convert_space(data, size=_SIZE)
    assert (report.zone, report.tiles, report.shapes, report.exits_out, report.resets) == (4, 126, 5, 1, 1)
    assert len(report.reshaped) == 3
    assert not (data / "world/areas").exists()  # (nothing written)
    assert all(_reload(data).room(n) is not None for n in _map().values())


def test_nothing_is_made_from_what_cant_be(data: Path, tmp_path: Path) -> None:
    with pytest.raises(ConvertFailed, match="the database has no world"):
        convert_space(tmp_path, size=_SIZE)
    words = files.read(str(data / "surface.map")).split()
    files.replace(str(data / "surface.map"), " ".join(["90199", *words[1:]]))
    with pytest.raises(ConvertFailed, match="the map has room 90199 at 0:8:0, and there is no such room"):
        convert_space(data, size=_SIZE)
    files.replace(str(data / "surface.map"), " ".join(words))
    with pytest.raises(ConvertFailed, match="there is no zone 77"):
        convert_space(data, zone=77, size=_SIZE)

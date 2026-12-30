"""dbat.migrate's space (dbat/migrate/space.py): the rooms the old map places made one Area, checked against its rooms,
and everything that named one naming its tile.

The tests' space is 6 by 5 rooms: a planet (its High Orbit, with a way down to room 300, in a ring of Space Near
it), a reset, and room 300's way up into it. Most of it is zone 4's; a column is a zone's that has mobs numbered in
it but nothing else (it goes: mobs belong to no zone), and one a zone's that has an Area in it (it stays)."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import cast

import pytest

from dbat.consts import AdminLevel, Direction, Sector
from dbat.database.engine import DATABASE_FILE
from dbat.entities import Room
from dbat.entities.areas import STEPS, Coordinates
from dbat.entities.resets import LoadMob
from dbat.entities.room import Exit
from dbat.harness import th
from dbat.migrate.rules import SpaceArea
from dbat.migrate.space import SpaceFailed, move_space
from dbat.storage import files
from dbat.storage.content_json import TriggerPrototypeFile
from dbat.storage.kept_json import SavedRoomDocument
from dbat.storage.world import save_zone
from dbat.storage.world_json import AreaFile, ZoneFile
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.vnum import mob_vnum, room_vnum, zone_vnum

C = Coordinates
WHEN = 1_800_000_000
_ROWS, _COLS = 5, 6
FIRST = 90000
RULE = SpaceArea(zone=4, first=FIRST, size=(_ROWS, _COLS))
EARTH = C(2, 2)
EMPTY, OWNING = 998, 997  # (the zones of the columns x=5 and x=4)


def _number(at: Coordinates) -> int:
    return FIRST + at.y * _COLS + at.x


def _build(g: GameWorld) -> None:
    zone = nn(g.zone(zone_vnum(4)))
    rooms = {C(x, y): _number(C(x, y)) for y in range(_ROWS) for x in range(_COLS)}
    for at, n in rooms.items():
        room = Room(g)
        room.number, room.name, room.description = room_vnum(n), "@WDepths of Space", "It is dark.\r\n"
        room.sector_type, room.zone = Sector.SPACE, zone
        ring = max(abs(at.x - EARTH.x), abs(at.y - EARTH.y))
        if ring <= 1:
            room.name = ("@cHigh @gEarth @yOrbit@n", "@WSpace Near @gEarth@n")[ring]
        g.put_room(room)
    for at, n in rooms.items():
        for way in STEPS:
            there = nn(at.step(way))
            if there in rooms:
                nn(g.room(room_vnum(n))).set_exit(way, Exit(to_room=g.at(rooms[there])))
    nn(g.room(room_vnum(_number(EARTH)))).set_exit(Direction.DOWN, Exit(to_room=g.at(300)))
    nn(g.room(room_vnum(300))).set_exit(Direction.UP, Exit(to_room=g.at(_number(C(5, 4)))))
    nn(g.room(room_vnum(FIRST))).resets = [LoadMob(mob=mob_vnum(300), limit=1, room_limit=1)]
    assert save_zone(g, zone)
    assert save_zone(g, nn(g.zone(zone_vnum(3))))  # (room 300's)
    lines = (" ".join(str(rooms[C(x, y)]) for x in range(_COLS)) for y in reversed(range(_ROWS)))
    files.replace("surface.map", "".join(f"{line}\n" for line in lines))


def _split(g: GameWorld) -> None:
    """The columns x=4 and x=5 put in zones of their own."""
    store = g.world_store
    four = cast("ZoneFile", store.get("zones", 4))
    for number, x, lowest in ((OWNING, 4, None), (EMPTY, 5, 300)):
        column = [r for r in four.rooms if r.number >= FIRST and (r.number - FIRST) % _COLS == x]
        four.rooms = [r for r in four.rooms if r not in column]
        fields = {"lowest": lowest, "highest": lowest + 99} if lowest is not None else {}
        store.save("zones", [ZoneFile.model_validate({"format": 1, "number": number, "name": f"Zone {number}",
                                                     "builders": "", "lifespan": 30, "reset_mode": 0,
                                                     "rooms": column, **fields})])  # fmt: skip
    store.save("zones", [four])
    store.save("areas", [AreaFile(format=1, number=50, name="Kept", zone=OWNING)])


@pytest.fixture
def migrating() -> Iterator[GameWorld]:
    """The world with the space in it, a player in it whose buoy is in it, and two scripts naming its rooms."""
    g = th.th_boot_at(WHEN)
    _build(g)
    th.th_player(g, "Spacer", AdminLevel.MORTAL)
    th.th_stop(g)
    store = g.world_store
    _split(g)
    spacer = nn(store.get("characters", "spacer"))
    setattr(spacer, "load_room", str(FIRST + 1))  # noqa: B010
    setattr(spacer, "buoy_1", str(FIRST + 2))  # noqa: B010
    store.save("characters", [spacer])
    first, second = cast("list[TriggerPrototypeFile]", store.all("triggers"))[:2]
    first.script = (
        f"set route {_number(C(0, 4))}\nwait 1\nogoto %route%\nif %self.room.vnum% >= {FIRST}\n  oecho Out.\nend"
    )
    second.script = f"mgoto %random.{FIRST + 10}%\neval dest %random.{FIRST}%\nmgoto %dest%\nset gold %random.{FIRST}%"
    store.save("triggers", [first, second])
    yield g
    th.th_shutdown(g)


def test_space_is_one_area_and_what_named_its_rooms_names_its_tiles(migrating: GameWorld) -> None:
    triggers = cast("list[TriggerPrototypeFile]", migrating.world_store.all("triggers"))[:2]
    done = move_space(Path.cwd(), Path(DATABASE_FILE), RULE)
    a = done.area
    assert (done.tiles, done.rooms_deleted, done.shapes) == (30, 30, 2)  # (the Box, and the planet's Round)
    assert done.exits_out == [f"tile 2:2:0 (room {_number(EARTH)}) down to #R300"]
    assert done.resets == [f"tile 0:0:0 (room {FIRST}): 1"]
    assert done.zones_deleted == [EMPTY] and done.zones_kept == [f"#{OWNING} Zone {OWNING}: an Area is in it"]
    assert f"room 300's exit up (to), room {_number(C(5, 4))}, is #A{a}:5:4:0" in done.rewritten.rewritten
    assert done.players_moved == [
        f"player spacer's load room, room {FIRST + 1}, is #A{a}:1:0:0",
        f"player spacer's buoy 1, room {FIRST + 2}, is #A{a}:2:0:0",
    ]
    where, gone = f"trigger {triggers[1].number} ({triggers[1].name}), line", f"can pick a room of space (from {FIRST})"
    assert done.random_rooms == [
        f"{where} 1: %random.{FIRST + 10}% {gone}, which is gone",
        f"{where} 2: %random.{FIRST}% {gone}, which is gone",
    ]  # (not gold's: no room)
    g = th.th_start_again(WHEN)
    area = g.areas[a]
    assert area.name == "Space" and area.zone_number == zone_vnum(4)
    assert g.room(room_vnum(FIRST)) is None and g.zone(zone_vnum(EMPTY)) is None
    assert g.zone(zone_vnum(OWNING)) is not None
    assert str(nn(nn(g.room(room_vnum(300))).exit(Direction.UP)).to_room) == f"#A{a}:5:4:0"
    assert nn(area.look(EARTH)).name == "@cHigh @gEarth @yOrbit@n"
    assert str(nn(area.overrides[EARTH].exits[Direction.DOWN]).to_room) == "#R300"
    assert area.overrides[C(0, 0)].resets == [LoadMob(mob=mob_vnum(300), limit=1, room_limit=1)]
    spacer = nn(th.th_existing_player(g, "Spacer"))
    assert str(spacer.load_room) == f"#A{a}:1:0:0"
    script = cast("TriggerPrototypeFile", g.world_store.get("triggers", triggers[0].number)).script
    assert script.split("\n") == [
        f"set route #A{a}:0:4:0",
        "wait 1",
        "ogoto %route%",
        "if %self.room.roomflag(SPACE)%",
        "  oecho Out.",
        "end",
    ]


def test_a_save_room_in_space_stops_it(migrating: GameWorld) -> None:
    migrating.world_store.save("saved_rooms", [SavedRoomDocument(room=FIRST + 3)])
    with pytest.raises(SpaceFailed, match=f"rooms {FIRST + 3} are Save Rooms in space"):
        move_space(Path.cwd(), Path(DATABASE_FILE), RULE)
    assert migrating.world_store.get("zones", EMPTY) is not None  # (nothing written)

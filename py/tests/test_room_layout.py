"""Rooms laid out by their exits (systems/room_layout.py): where each is put, the pieces, and how each exit agrees; and
the zone's layout through the admin panel (GET /admin/zones/N/layout)."""

from __future__ import annotations

from collections.abc import Iterator

import httpx
import pytest
from admin_serving import AdminSite, admin_site_fixture, bearer_for

from dbat.consts import Direction, Sector
from dbat.entities import Room
from dbat.entities.areas import Coordinates
from dbat.entities.room import Exit
from dbat.harness import th
from dbat.structs import GameWorld
from dbat.systems.room_layout import ExitFit, lay_out, study
from dbat.util.asserts import nn
from dbat.vnum import room_vnum, zone_vnum

_FIXTURES = (admin_site_fixture,)
C = Coordinates
D = Direction
F = ExitFit

# Six rooms of zone 4 and their exits: 90000 and 90001 side by side; 90002 north of 90001, which doesn't lead back
# (its south goes to 90000, which isn't south of it); 90004 above 90001; 90003 joined to them only by In; 90005 alone
_EXITS = {
    90000: {D.EAST: 90001, D.SOUTH: 300},
    90001: {D.NORTH: 90002, D.WEST: 90000, D.UP: 90004},
    90002: {D.SOUTH: 90000},
    90003: {D.NORTH: None, D.INSIDE: 90000},
    90004: {D.DOWN: 90001},
    90005: {},
}


def _build(g: GameWorld) -> list[Room]:
    zone = nn(g.zone(zone_vnum(4)))
    for n in _EXITS:
        room = Room(g)
        room.number, room.name, room.description, room.sector_type, room.zone = (
            room_vnum(n), f"Room {n}", "A room.\r\n", Sector.FIELD, zone)  # fmt: skip
        g.put_room(room)
    for n, exits in _EXITS.items():
        room = nn(g.room(room_vnum(n)))
        for way, to in exits.items():
            room.set_exit(way, Exit(to_room=g.at(to)) if to is not None else Exit())
    return [nn(g.room(room_vnum(n))) for n in _EXITS]


@pytest.fixture
def world() -> Iterator[GameWorld]:
    g = th.th_boot_at(1_800_000_000)
    yield g
    th.th_shutdown(g)


def test_rooms_go_where_their_exits_put_them(world: GameWorld) -> None:
    rooms = _build(world)
    first = lay_out(world, room_vnum(90000), {r.number for r in rooms})  # (as convert_property places them)
    at = {n.value: (c, first.piece[n]) for n, c in first.at.items()}
    assert at == {
        90000: (C(0, 0, 0), 0),
        90001: (C(1, 0, 0), 0),
        90002: (C(1, 1, 0), 0),
        90004: (C(1, 0, 1), 0),
        90003: (C(3, 0, 0), 1),  # (two east of the furthest east)
        90005: (C(5, 0, 0), 2),
    }
    laid = study(world, reversed(rooms))  # (from the lowest-numbered, whatever the order given)
    # The pieces packed in rows as wide as a square of them (4: 9 + 4 + 4 places, with a place between): the second
    # beside the first, at its top; the third in a row below, a place apart.
    assert {n.value: c for n, c in laid.layout.at.items() if first.piece[n]} == {90003: C(3, 1, 0), 90005: C(0, -2, 0)}
    assert all(laid.layout.at[n] == c for n, c in first.at.items() if not first.piece[n])
    assert [(e.room.value, e.way, e.to, e.fit, e.there) for e in laid.exits] == [
        (90000, D.EAST, "#R90001", F.FITS, None),
        (90000, D.SOUTH, "#R300", F.OUT, None),
        (90001, D.NORTH, "#R90002", F.ONE_WAY, None),
        (90001, D.WEST, "#R90000", F.FITS, None),
        (90001, D.UP, "#R90004", F.FITS, None),
        (90002, D.SOUTH, "#R90000", F.DISAGREES, room_vnum(90001)),
        (90003, D.NORTH, "nowhere", F.NOWHERE, None),
        (90003, D.INSIDE, "#R90000", F.UNPLACED, None),
        (90004, D.DOWN, "#R90001", F.FITS, None),
    ]
    assert (laid.count(F.FITS), laid.count(F.DISAGREES)) == (4, 1)
    assert study(world, []).exits == []


def test_a_place_taken_starts_a_piece(world: GameWorld) -> None:
    rooms = _build(world)
    nn(world.room(room_vnum(90005))).set_exit(D.SOUTH, Exit(to_room=world.at(90000)))
    rooms[0].set_exit(D.NORTH, Exit(to_room=world.at(90005)))
    rooms[0].set_exit(D.NORTHEAST, Exit(to_room=world.at(90003)))  # (where 90002 will be: 90003 comes first)
    laid = study(world, rooms)
    assert laid.layout.at[room_vnum(90003)] == C(1, 1, 0)
    assert laid.layout.at[room_vnum(90005)] == C(0, 1, 0)
    assert laid.layout.at[room_vnum(90002)] == C(3, 1, 0) and laid.layout.piece[room_vnum(90002)] == 1
    north = next(e for e in laid.exits if e.room.value == 90001 and e.way is D.NORTH)
    assert (north.fit, north.there) == (F.DISAGREES, room_vnum(90003))


def test_the_panel_lays_out_a_zone(admin_site: AdminSite) -> None:
    g = admin_site.served.g
    _build(g)
    laid = study(g, nn(g.zone(zone_vnum(4))).rooms())

    def client(c: httpx.Client) -> None:
        probe = bearer_for(c, "Probe")
        assert c.get("/admin/zones/4/layout").status_code == 401
        got = c.get("/admin/zones/4/layout", headers=probe).json()
        rooms = {r["number"]: r for r in got["rooms"]}
        assert len(rooms) == len(laid.layout.at)
        c2 = laid.layout.at[room_vnum(90002)]  # (zone 4 has other rooms: these are beyond them)
        assert rooms[90002] == {"number": 90002, "name": "Room 90002", "sector": "field", "at": [c2.x, c2.y, c2.z],
                                "piece": laid.layout.piece[room_vnum(90002)]}  # fmt: skip
        assert len(got["exits"]) == len(laid.exits)
        assert {"room": 90002, "way": "south", "to": "#R90000", "fit": "disagrees", "there": 90001} in got["exits"]
        assert c.get("/admin/zones/77/layout", headers=probe).json()["error"] == "no_such_zone"

    admin_site.run(client)

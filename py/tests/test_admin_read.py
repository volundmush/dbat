"""Reading in the admin panel (net/admin.py, net/admin_schema.py): the zones, rooms and Areas listed and searched, each
one's document, which is what its file holds, with an ETag; the forms' schemas; and the history of changes."""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from admin_serving import AdminSite, admin_site_fixture, bearer_for
from jsonschema import Draft7Validator

from dbat.consts import AdminLevel, ContextHelp
from dbat.harness import th
from dbat.net.admin import etag
from dbat.net.admin_schema import DOCUMENTS, schema
from dbat.storage import world_json
from dbat.storage.world_json import AreaFile, ZoneFile, area_document, room_document, zone_document
from dbat.structs import GameWorld, HelpEntry
from dbat.util.asserts import nn
from dbat.vnum import room_vnum, zone_vnum

_FIXTURES = (admin_site_fixture,)

# An Area of zone 4, with a Shape and an override of each sort of thing
AREA = {
    "format": 1,
    "number": 2,
    "name": "The Test Plains",
    "zone": 4,
    "tile_name": "A plain",
    "sector": "field",
    "flags": ["dark"],
    "destination": [1, 2, 0],
    "shapes": [
        {
            "kind": "round",
            "centre": [0, 1, 0],
            "reach": {"north": 3, "east": 2},
            "sector": "forest",
            "name": "Woods",
            "flags": ["nomob"],
            "gravity": 10,
        }
    ],
    "overrides": [
        {
            "at": [1, 1, 0],
            "name": "A rock",
            "description": "A big one.\n",
            "extra_descriptions": [{"keyword": "rock", "description": "Grey.\n"}],
            "exits": {"north": None, "east": {"to": 409, "door": True, "keyword": "gate"}},
        }
    ],
    "old_rooms": {"1:1:0": 410},
}


@pytest.fixture
def world() -> Iterator[GameWorld]:
    g = th.th_boot_at(1_800_000_000)
    world_json.area_loads(g, "areas/2.json", json.dumps(AREA))
    yield g
    th.th_shutdown(g)


def _problems(schema_: dict[str, Any], document: Any) -> list[str]:
    found: Iterator[Any] = Draft7Validator(schema_).iter_errors(document)  # pyright: ignore[reportUnknownMemberType]
    return [e.message for e in found]


def test_each_document_is_what_its_file_holds(world: GameWorld) -> None:
    g = world
    rooms = 0
    for zone in g.zones.all():
        held = ZoneFile.model_validate_json(world_json.dumps(zone))
        assert zone_document(zone).model_dump() == held.model_dump(exclude={"rooms"})
        for room, in_file in zip(zone.rooms(), held.rooms, strict=True):
            document = room_document(room)
            assert document.model_dump(exclude={"zone"}) == in_file.model_dump()
            assert document.zone == zone.number.value
            rooms += 1
    assert rooms == len(g.rooms)
    area = g.areas[2]
    assert area_document(area) == AreaFile.model_validate_json(world_json.area_dumps(area))
    assert area_document(area).model_dump(mode="json", exclude_defaults=True) == AREA


def test_the_schemas_are_valid_and_every_document_meets_them(world: GameWorld) -> None:
    g = world
    sector = ContextHelp.REDIT_SECTOR
    g.context_help_list[sector.id] = "@CChoose@n the room's sector.\r\n"
    g.context_help_list[ContextHelp.REDIT_FLAGS.id] = "*ROOMFLAGS\r\n"
    g.help_table = [HelpEntry(keywords="ROOMFLAGS", entry="The flags a room may have.\r\n")]
    made = {kind: schema(g, kind) for kind in DOCUMENTS}
    for kind, s in made.items():
        Draft7Validator.check_schema(s)
        assert s["$schema"] == "http://json-schema.org/draft-07/schema#" and "$defs" not in json.dumps(s), kind
    rooms = made["rooms"]
    assert rooms["properties"]["sector"]["description"] == "Choose the room's sector."
    assert rooms["properties"]["sector"]["title"] == "Sector type"
    assert rooms["properties"]["flags"]["description"] == "The flags a room may have."
    assert "forest" in rooms["properties"]["sector"]["enum"]
    assert rooms["properties"]["exits"]["properties"]["northwest"]["title"] == "Northwest"
    assert rooms["definitions"]["ExitFile"]["properties"]["keyword"]["title"] == "Door name"
    destination = made["areas"]["properties"]["destination"]["items"]
    assert destination == [{"type": "integer", "title": axis, "headerTemplate": axis} for axis in "xyz"]

    def meets(kind: str, document: Any) -> None:
        problems = _problems(made[kind], document)
        assert not problems, (kind, document.get("number"), problems)

    for zone in g.zones.all():
        meets("zones", zone_document(zone).model_dump(mode="json"))
        for room in zone.rooms():
            meets("rooms", room_document(room).model_dump(mode="json"))
    meets("areas", area_document(g.areas[2]).model_dump(mode="json"))
    # and a name the game doesn't have doesn't
    bad = room_document(nn(g.room(room_vnum(409)))).model_dump(mode="json") | {"sector": "no_such_sector"}
    assert _problems(rooms, bad)


# ---- over the web port ----


def is_refused(answer: httpx.Response, status: int, error: str) -> None:
    assert (answer.status_code, answer.json()["error"]) == (status, error), answer.text


def test_reading_through_the_panel(admin_site: AdminSite) -> None:
    g = admin_site.served.g
    world_json.area_loads(g, "areas/2.json", json.dumps(AREA))
    nn(g.zone(zone_vnum(3))).builders = "Someone"
    admin_site.accounts.set_superuser_level(nn(admin_site.accounts.find("Player")), AdminLevel.MORTAL)

    def client(c: httpx.Client) -> None:
        probe = bearer_for(c, "Probe")
        is_refused(c.get("/admin/zones", headers=bearer_for(c, "Player")), 403, "not_staff")
        assert c.get("/admin/rooms/409").status_code == 401

        zones = c.get("/admin/zones", headers=probe).json()
        assert [(z["number"], z["editable"]) for z in zones][:3] == [(0, False), (3, False), (4, True)]
        assert [z["number"] for z in zones][3:] == list(range(5, 29))  # the planets' and the zones on them
        four = next(z for z in zones if z["number"] == 4)
        assert (four["rooms"], four["areas"]) == (len(nn(g.zone(zone_vnum(4))).room_vnums), 1)
        by = {z["number"]: z for z in zones}
        assert (four["parent"], four["planet"], four["numbers"]) == (None, None, "400-99999")
        assert (by[5]["planet"], by[5]["numbers"], by[6]["parent"], by[28]["parent"]) == ("earth", "none", 5, 27)
        assert [z["number"] for z in c.get("/admin/zones", headers=probe, params={"q": "ELSEWHERE"}).json()] == [
            4,
            28,
        ]  # and its Zenith rooms

        rooms = c.get("/admin/rooms", headers=probe, params={"zone": 4}).json()
        assert [r["number"] for r in rooms] == [r.number.value for r in nn(g.zone(zone_vnum(4))).rooms()]
        assert all(r["editable"] for r in rooms)
        first = nn(g.room(room_vnum(409)))
        assert rooms[0]["exits"] == {way.name.lower(): str(e.to_room) for way, e in first.exits.items()}
        assert len(c.get("/admin/rooms", headers=probe, params={"limit": 5}).json()) == 5
        found = c.get("/admin/rooms", headers=probe, params={"q": first.name.upper()}).json()
        assert 409 in [r["number"] for r in found]
        is_refused(c.get("/admin/rooms", headers=probe, params={"zone": 99}), 404, "no_such_zone")

        answer = c.get("/admin/rooms/409", headers=probe)
        assert answer.json() == room_document(first).model_dump(mode="json")
        assert answer.headers["etag"] == etag(room_document(first))
        is_refused(c.get("/admin/rooms/99999", headers=probe), 404, "no_such_room")
        zone = c.get("/admin/zones/3", headers=probe)
        assert zone.json()["name"] == nn(g.zone(zone_vnum(3))).name and "rooms" not in zone.json()
        is_refused(c.get("/admin/zones/77", headers=probe), 404, "no_such_zone")

        assert c.get("/admin/areas", headers=probe, params={"zone": 3}).json() == []
        areas = c.get("/admin/areas", headers=probe).json()
        assert areas == [{"number": 2, "name": "The Test Plains", "zone": 4, "shapes": 1, "overrides": 1,
                          "editable": True}]  # fmt: skip
        area = c.get("/admin/areas/2", headers=probe)
        assert area.json() == area_document(g.areas[2]).model_dump(mode="json")
        is_refused(c.get("/admin/areas/3", headers=probe), 404, "no_such_area")

        for kind in DOCUMENTS:
            got = c.get(f"/admin/{kind}/schema", headers=probe)
            assert got.status_code == 200 and got.json()["$schema"].startswith("http://json-schema.org/draft-07")

        boss = bearer_for(c, "Boss")
        assert c.get("/admin/history", headers=probe).json() == []
        c.put("/admin/accounts/player/level", headers=boss, json={"level": 1})
        c.put("/admin/accounts/probe/level", headers=boss, json={"level": 3})
        history = c.get("/admin/history", headers=probe).json()
        assert [(h["key"], h["before"], h["after"]) for h in history] == [
            ("Probe", {"superuser_level": 2}, {"superuser_level": 3}),
            ("Player", {"superuser_level": 0}, {"superuser_level": 1}),
        ]
        assert history[0]["account"] == "Boss" and history[0]["action"] == "change"
        only = c.get("/admin/history", headers=probe, params={"kind": "account", "key": "Player", "limit": 5})
        assert [h["key"] for h in only.json()] == ["Player"]
        assert c.get("/admin/history", headers=probe, params={"kind": "room"}).json() == []
        assert c.get("/admin/history", headers=probe, params={"kind": "mob"}).json() == []
        is_refused(c.get("/admin/history", headers=probe, params={"kind": "dragon"}), 422, "malformed")

    admin_site.run(client)

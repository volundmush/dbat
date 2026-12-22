"""Landing as data (the migration's M4a): the old tables of where flyers and ships land, launch and warp made landing
sites and planets' settings as the world is imported (storage/landing.py), kept in the database and its files, gone
with a room deleted, and edited in the admin panel. (The game still lands by the old tables: M4b reads these.)"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any, cast

import httpx
import pytest
from admin_serving import AdminSite, admin_site_fixture, bearer_for
from pydantic import BaseModel

from dbat.consts import AdminLevel
from dbat.harness import th
from dbat.legacy.landing import FLYER_SITES, PADS, SHIP_SITES
from dbat.net import admin_kinds, admin_writes
from dbat.net.account_service import Refused
from dbat.net.accounts import Account
from dbat.storage.landing import landing_from_tables
from dbat.storage.world_files import read_world_files, write_world_files
from dbat.storage.world_json import LandingSiteFile, RoomFile, ZoneFile, zone_document
from dbat.storage.world_store import WorldKind
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.vnum import room_vnum, zone_vnum

_FIXTURES = (admin_site_fixture,)

BOSS = Account("Boss", superuser_level=AdminLevel.IMPLEMENTOR)
GOD = Account("Probe", slots=["Builder", "Empty", "Empty"], superuser_level=AdminLevel.GOD)
SITES = admin_kinds.kinds()["landing_site"]


def _zone(number: int, rooms: list[int], **given: object) -> ZoneFile:
    return ZoneFile.model_validate(
        {
            "format": 1,
            "number": number,
            "name": f"Zone {number}",
            "builders": "",
            "lifespan": 30,
            "reset_mode": 0,
            "rooms": [
                RoomFile.model_validate({"number": n, "name": "", "description": "", "sector": "field"}) for n in rooms
            ],
        }
        | given
    )


def test_the_import_makes_landing_sites_of_the_tables() -> None:
    earth = [room for _, room in (*FLYER_SITES["earth"], *SHIP_SITES["earth"], *PADS["earth"])]
    documents: dict[WorldKind, list[BaseModel]] = {
        "zones": [
            _zone(0, [50, 53]),
            _zone(5, [], planet="earth"),
            _zone(6, [r for r in earth if r != 1710], parent=5),  # (Decrepit Area's room isn't there)
            _zone(7, [], planet="vegeta"),
            _zone(8, [2226], parent=7),
            _zone(9, [14904], planet="kanassa"),  # (not where the tables put most of it: the rest aren't there)
        ]
    }
    made = landing_from_tables(documents)
    sites = cast("list[LandingSiteFile]", documents["landing_sites"])
    earths = [s for s in sites if cast("int", s.at) in earth]
    assert [s.number for s in sites] == list(range(1, len(sites) + 1))
    assert [(s.name, s.at, s.flyers, s.ships) for s in earths if s.name in ("Nexus City", "Satan City")] == [
        ("Nexus City", 300, True, True),
        ("Satan City", 13020, True, False),  # where flyers land
        ("Satan City", 1150, False, True),  # and ships (no longer 1150 + a random -16 to 28)
    ]
    assert [(s.name, s.pad) for s in earths if s.pad is not None][:2] == [("Pad 1", "1"), ("Pad 2", "2")]
    assert not any(s.at == 1710 for s in sites) and made.missing > 0
    assert made.elsewhere == 0  # (each is on its table's planet)
    zones = {z.number: z for z in cast("list[ZoneFile]", documents["zones"])}
    assert (zones[5].orbit, zones[5].warp_point, zones[5].launch_from, zones[5].dragon_balls) == (50, None, None, True)
    assert (zones[7].orbit, zones[9].orbit, zones[9].launch_from, zones[9].dragon_balls) == (53, None, 14904, None)
    assert made.planets == 2 and made.pads == sum(1 for s in sites if s.pad is not None)
    again = landing_from_tables(documents)  # (a world with sites is left as it is)
    assert not again and documents["landing_sites"] == sites


@pytest.fixture
def world() -> Iterator[GameWorld]:
    g = th.th_boot_at(1_800_000_000)
    yield g
    th.th_shutdown(g)


def _planet(g: GameWorld, key: str) -> Any:
    return next(z for z in g.zones.all() if z.planet == key)


def test_the_game_has_them(world: GameWorld, tmp_path: Path) -> None:
    g = world
    assert len(g.landing_sites) == 114  # (the fixture has every room the tables name, but 1600: Shadow Forest's)
    first = g.landing_sites[1]
    assert (first.name, first.at, first.flyers, first.ships, first.pad) == ("Nexus City", g.at(300), True, True, None)
    earth = _planet(g, "earth")
    assert (earth.orbit, earth.warp_point, earth.launch_from.vnum) == (g.at(50), g.at(40979), None)
    assert _planet(g, "kanassa").launch_from == g.at(14904)
    assert earth.scatters_dragon_balls() and not _planet(g, "arlia").scatters_dragon_balls()
    inside = next(z for z in g.zones.all() if z.parent == earth.number)
    assert inside.dragon_balls is None and inside.scatters_dragon_balls()  # (as Earth says)
    assert g.landing_sites[1].planet is None and g.at(3412).planet == "zenith"  # (the fixture's 300 is on none)

    write_world_files(g.world_store, tmp_path)  # the files, and back
    assert (tmp_path / "world/landing/1.json").exists()
    documents, _ = read_world_files(tmp_path)
    assert documents["landing_sites"] == g.world_store.all("landing_sites")
    assert next(z for z in documents["zones"] if cast("ZoneFile", z).planet == "earth") == next(
        z for z in g.world_store.all("zones") if cast("ZoneFile", z).planet == "earth"
    )


def test_a_room_deleted_takes_its_sites(world: GameWorld) -> None:
    g = world
    kanassa = _planet(g, "kanassa")
    at_aquis = [s.number for s in g.landing_sites.values() if s.at == g.at(14904)]
    assert at_aquis
    assert g.delete_room(room_vnum(14904))
    assert not any(s.at == g.at(14904) for s in g.landing_sites.values())
    assert kanassa.launch_from.vnum is None and kanassa.orbit == g.at(58)
    stored = {cast("LandingSiteFile", d).number for d in g.world_store.all("landing_sites")}
    assert not stored & set(at_aquis)
    assert g.save_all()  # (and the zones save, naming no room that's gone)
    assert nn(g.zone(zone_vnum(kanassa.number.value))).launch_from.vnum is None


def _refused(code: str, work: Any, *args: Any) -> str:
    with pytest.raises(Refused) as e:
        work(*args)
    assert e.value.code == code, e.value.text
    return e.value.text


def _site(**given: object) -> LandingSiteFile:
    return LandingSiteFile.model_validate({"format": 1, "number": 500, "name": "Somewhere", "at": 300} | given)


def test_the_panel_edits_them(world: GameWorld) -> None:
    g = world
    _refused("not_allowed", admin_kinds.create, g, GOD, SITES, _site())
    assert "no place 99999" in _refused("bad_document", admin_kinds.create, g, BOSS, SITES, _site(at=99999))
    _refused("bad_document", admin_kinds.create, g, BOSS, SITES, _site(flyers=False, ships=False))
    assert "has the code '1'" in _refused("bad_document", admin_kinds.create, g, BOSS, SITES, _site(at=411, pad="1"))
    made = nn(admin_kinds.create(g, BOSS, SITES, _site()))
    assert (made.kind, made.key, made.action) == ("landing_site", "landing:500", "create")
    assert g.landing_sites[500].at == g.at(300) and list(g.landing_sites)[-1] == 500
    changed = nn(admin_kinds.put(g, BOSS, SITES, 500, _site(name="Elsewhere", at=301), "*"))
    assert g.landing_sites[500].name == "Elsewhere"
    admin_writes.undo(g, BOSS, changed.id)
    assert g.landing_sites[500].name == "Somewhere"
    gone = nn(admin_kinds.delete(g, BOSS, SITES, 500, "*"))
    assert 500 not in g.landing_sites and not any(
        cast("LandingSiteFile", d).number == 500 for d in g.world_store.all("landing_sites")
    )
    admin_writes.undo(g, BOSS, gone.id)
    assert 500 in g.landing_sites

    # the zone form: a planet's places must be there, and only a planet has them
    earth = _planet(g, "earth")
    doc = zone_document(earth).model_copy(update={"orbit": 99999})
    assert "no place 99999" in _refused("bad_document", admin_writes.put_zone, g, BOSS, earth.number.value, doc, "*")
    inside = next(z for z in g.zones.all() if z.parent == earth.number)
    doc = zone_document(inside).model_copy(update={"orbit": 50})
    assert "only a planet" in _refused("bad_document", admin_writes.put_zone, g, BOSS, inside.number.value, doc, "*")


def test_the_routes(admin_site: AdminSite) -> None:
    def client(c: httpx.Client) -> None:
        boss = bearer_for(c, "Boss")
        listed = c.get("/admin/landing_sites", headers=boss, params={"q": "satan"}).json()
        assert [(r["name"], r["at"], r["flyers"], r["ships"]) for r in listed] == [
            ("Satan City", "#R13020", True, False),
            ("Satan City", "#R1150", False, True),
        ]
        assert c.get("/admin/landing_sites/1", headers=boss).json()["name"] == "Nexus City"
        props = c.get("/admin/landing_sites/schema", headers=boss).json()["properties"]
        assert props["number"]["readOnly"] and props["pad"]["title"] == "Landing pad's code"
        props = c.get("/admin/zones/schema", headers=boss).json()["properties"]
        assert props["orbit"]["title"] == "Orbit (a planet's)"

    admin_site.run(client)

"""Landing as data (the migration's M4): the old tables of where flyers and ships land, launch and warp made landing
sites and planets' settings as the world is imported (storage/landing.py), kept in the database and its files, gone
with a room deleted, edited in the admin panel, and what the game lands, launches, warps and scatters the Dragon Balls
by (systems/landing.py)."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any, cast

import httpx
import pytest
from admin_serving import AdminSite, admin_site_fixture, bearer_for
from pydantic import BaseModel

from dbat.consts import AdminLevel, ContainerFlag, Sector
from dbat.consts.itemdata import VAL_CONTROL_FUEL, VAL_CONTROL_VEHICLE
from dbat.entities.flags import set_flag
from dbat.harness import th
from dbat.harness.scene_kit import landing_rooms_on_planet, room_set_planet
from dbat.harness.scene_parts import focused
from dbat.legacy.landing import FLYER_SITES, ORBITS, PADS, SHIP_SITES
from dbat.net import admin_kinds, admin_writes
from dbat.net.account_service import Refused
from dbat.net.accounts import Account
from dbat.storage.landing import landing_from_tables
from dbat.storage.world_files import read_world_files, write_world_files
from dbat.storage.world_json import LandingSiteFile, RoomFile, ZoneFile, zone_document
from dbat.storage.world_store import WorldKind
from dbat.structs import GameWorld
from dbat.systems import landing
from dbat.systems.shenron import _scatters_to  # pyright: ignore[reportPrivateUsage]
from dbat.util.asserts import nn
from dbat.vnum import obj_vnum, room_vnum, zone_vnum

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


def _on_planets(g: GameWorld) -> None:
    """The fixture's landing rooms put on their planets, as the harness does when it moves someone to an orbit."""
    for orbit in ORBITS.values():
        landing_rooms_on_planet(g, room_vnum(orbit))


def _at(g: GameWorld, n: int, name: str = "Alpha") -> Any:
    ch = th.th_player(g, name, AdminLevel.MORTAL)
    ch.leave()
    ch.put_at(g.at(n))
    th.th_take_output(ch)
    return ch


def test_flyers_land_at_the_sites(world: GameWorld) -> None:
    g = world
    _on_planets(g)
    earth = _planet(g, "earth")
    assert landing.orbited(g.at(50)) is earth and landing.orbited(g.at(300)) is None
    flyers = landing.sites_on(earth, ships=False)
    assert [s.name for s in flyers][:2] == ["Nexus City", "South Ocean"] and flyers[-1].at == g.at(13020)
    assert [s.at for s in landing.sites_on(earth, ships=True) if s.name == "Satan City"] == [g.at(1150)]

    ch = _at(g, 50)
    th.th_type(ch, "land")
    shown = th.th_output(ch)
    assert (
        "Land where?" in shown
        and "[ Earth ]" in shown
        and "Satan City." in shown
        and "Nexus City, South Ocean" in shown
    )
    th.th_type(ch, "land kami's lookout")
    assert ch.location == g.at(1506)

    # a site added is landed at; one made ships-only isn't, by flyers
    room_set_planet(g, room_vnum(330), "earth")  # (a site is on the planet its place is on)
    nn(admin_kinds.create(g, BOSS, SITES, _site(number=200, name="Quiet Field", at=330)))
    ch = _at(g, 50)
    th.th_type(ch, "land quiet field")
    assert ch.location == g.at(330)
    nn(admin_kinds.put(g, BOSS, SITES, 200, _site(number=200, name="Quiet Field", at=330, flyers=False), "*"))
    ch = _at(g, 50)
    th.th_type(ch, "land quiet field")
    assert "made up place" in th.th_output(ch) and ch.location == g.at(300)  # (the first of Earth's)

    ch = _at(g, 300)
    th.th_type(ch, "land")
    assert "not even in the lower atmosphere" in th.th_output(ch)


def test_flying_off_a_planet(world: GameWorld) -> None:
    g = world
    _on_planets(g)
    kanassa = _planet(g, "kanassa")
    ch = _at(g, 15655)
    assert landing.planet_of(ch.location) is kanassa and kanassa.launch_from == g.at(14904)
    focused(ch)
    nn(ch.location.place).sector_type = Sector.FIELD
    th.th_type(ch, "fly space")
    assert "You can only fly off the planet from Aquis City." in th.th_output(ch)
    ch.leave()
    ch.put_at(g.at(14904))
    nn(ch.location.place).sector_type = Sector.FIELD
    th.th_take_output(ch)
    th.th_type(ch, "fly space")
    assert ch.location == g.at(58)


def test_ships_land_on_pads(world: GameWorld) -> None:
    g = world
    _on_planets(g)
    earth, zenith = _planet(g, "earth"), _planet(g, "zenith")
    assert nn(landing.pad_on(earth, "1")).at == g.at(409) and nn(landing.pad_on(earth, "4365")).at == g.at(18904)
    assert landing.pad_on(zenith, "1") is None and nn(landing.pad_on(zenith, "1983")).at == g.at(3508)
    assert landing.pad_on(earth, "1983") is not None and landing.pad_on(_planet(g, "arlia"), "1983") is None


def _ship(g: GameWorld, above: int) -> tuple[Any, Any]:
    """The fixture's ship (334), its hatch closed, above there, and a pilot seated at its controls (337) in 301."""
    ship = nn(g.read_object(obj_vnum(334)))
    set_flag(ship, ContainerFlag.CLOSED, True)
    ship.put_at(g.at(above))
    controls = nn(g.read_object(obj_vnum(337)))
    controls.value[VAL_CONTROL_VEHICLE] = 334
    controls.value[VAL_CONTROL_FUEL] = 100
    controls.put_at(g.at(301))
    pilot = _at(g, 301, "Pilot")
    th.th_type(pilot, "pilot ready")
    th.th_take_output(pilot)
    return ship, pilot


def _piloted(pilot: Any, line: str) -> str:
    pilot.wait = 0
    th.th_type(pilot, line)
    seen = th.th_output(pilot)
    th.th_take_output(pilot)
    return seen


def test_ships_land_and_launch(world: GameWorld) -> None:
    g = world
    _on_planets(g)
    ship, pilot = _ship(g, 50)
    assert "Landing sequence aborted, improper coordinates." in _piloted(pilot, "pilot land 9")
    assert ship.location == g.at(50)
    assert "The ship has landed." in _piloted(pilot, "pilot land 1") and ship.location == g.at(409)
    assert "The ship has reached low orbit." in _piloted(pilot, "pilot launch") and ship.location == g.at(50)
    assert "slams into the ground" in _piloted(pilot, "pilot land kami's lookout") and ship.location == g.at(1506)
    _piloted(pilot, "pilot launch")
    seen = _piloted(pilot, "pilot land atlantis")
    assert "made up place" in seen and ship.location == g.at(300)  # (the first of Earth's, for ships)

    ship.leave()
    ship.put_at(g.at(57))  # above Zenith: its only pad is 1983, so 1 aborts (it landed nowhere, quietly, before)
    assert "Landing sequence aborted" in _piloted(pilot, "pilot land 1") and ship.location == g.at(57)
    assert "The ship has landed." in _piloted(pilot, "pilot land 1983") and ship.location == g.at(3508)

    ship.leave()
    ship.put_at(g.at(301))  # (on no planet)
    assert "You are not on a planet." in _piloted(pilot, "pilot launch")


def test_shipwarp_and_launch_read_the_planets(world: GameWorld) -> None:
    g = world
    warps = [p.planet for p in landing.planets(g) if p.warp_point]
    assert sorted(nn(w) for w in warps) == ["aether", "earth", "frigid", "konack", "namek", "vegeta"]
    assert [p.planet for p in landing.planets(g) if not p.orbit] == ["neo"]  # (Neo Nirvana has no sky)


def test_the_dragon_balls_scatter_where_the_zones_say(world: GameWorld) -> None:
    g = world
    _on_planets(g)
    assert _scatters_to(g.at(300)) and not _scatters_to(g.at(16009))  # (Earth's, Arlia's)
    assert not _scatters_to(g.at(50))  # (space)
    earth = _planet(g, "earth")
    earth.dragon_balls = False
    assert not _scatters_to(g.at(300))

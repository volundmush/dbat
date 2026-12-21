"""The planets in play (the migration's M3b): the old world's planet room flags, and Zenith's numbers, made planet
zones as the world is imported (storage/planets.py), and the game asking a place's planet (Location.planet) where it
read those flags. The fixture's zone 3 has a room on each planet and zone 4 a few of Zenith's, none of them most of
its zone, so each goes to a zone of its own in its planet's."""

from __future__ import annotations

import json
from collections.abc import Iterator

import pytest
from pydantic import BaseModel

from dbat.consts import AdminLevel, RoomFlag
from dbat.entities.areas import Coordinates
from dbat.entities.character_utils import planet_check
from dbat.entities.location import NOWHERE, GridKind, GridRef
from dbat.harness import th
from dbat.harness.scene_kit import room_set_flag
from dbat.storage import world_json
from dbat.storage.planets import planets_from_flags
from dbat.storage.world_json import AreaFile, StructurePrototypeFile, ZoneFile
from dbat.storage.world_store import WorldKind
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.vnum import room_vnum

WHEN = 1_800_000_000
AREA = {"format": 1, "number": 2, "name": "Plains", "zone": 4, "shapes": [{"reach": {"east": 2}, "sector": "forest"}]}


def _zone(number: int, rooms: list[tuple[int, list[str]]], **given: object) -> ZoneFile:
    return ZoneFile.model_validate(
        {"format": 1, "number": number, "name": f"Zone {number}", "builders": "Someone", "lifespan": 15,
         "reset_mode": 2, "flags": ["quest"], "lowest": number * 100, "highest": number * 100 + 99,
         "rooms": [{"number": n, "name": "A room", "description": "", "sector": "field", "flags": f}
                   for n, f in rooms]} | given
    )  # fmt: skip


def _documents() -> dict[WorldKind, list[BaseModel]]:
    earthly = _zone(1, [(100, ["earth"]), (101, ["earth", "dark"]), (102, []), (103, ["namek"]), (104, ["earth"])])
    mixed = _zone(2, [(200, ["vegeta"]), (201, []), (202, [])])
    zenith = _zone(34, [(3400, []), (3401, [])])
    area = AreaFile.model_validate(
        {"format": 1, "number": 1, "name": "Sea", "zone": 1, "flags": ["frigid"],
         "shapes": [{"sector": "water_swim", "flags": ["earth"]}, {"sector": "water_swim", "flags": ["frigid"]}]}
    )  # fmt: skip
    proto = StructurePrototypeFile.model_validate({"format": 1, "number": 1, "name": "A house", "flags": ["earth"]})
    return {"zones": [earthly, mixed, zenith], "areas": [area], "structure_prototypes": [proto]}


def test_the_import_makes_planets_of_the_flags() -> None:
    documents = _documents()
    made = planets_from_flags(documents)
    zones = {z.number: z for z in documents["zones"] if isinstance(z, ZoneFile)}
    by_planet = {z.planet: z for z in zones.values() if z.planet is not None}
    assert made.planets == ["earth", "namek", "vegeta", "zenith", "frigid"]  # as they're met
    assert (by_planet["vegeta"].gravity, by_planet["vegeta"].planet_name) == (10, "@YVegeta@n")
    assert by_planet["earth"].lowest is None and by_planet["earth"].rooms == []
    # zone 1 is mostly Earth: on it, its room on no planet too; its Namek room in a zone of its own on Namek
    assert zones[1].parent == by_planet["earth"].number
    assert [r.number for r in zones[1].rooms] == [100, 101, 102, 104]
    assert zones[1].rooms[1].flags == ["dark"]
    namek = next(z for z in zones.values() if z.parent == by_planet["namek"].number)
    assert [r.number for r in namek.rooms] == [103] and namek.lowest is None
    assert (namek.name, namek.lifespan, namek.reset_mode, namek.flags) == ("Zone 1 (Namek)", 15, 2, ["quest"])
    # zone 2 is mostly on no planet: so it stays, its Vegeta room going
    assert zones[2].parent is None and [r.number for r in zones[2].rooms] == [201, 202]
    # Zenith by its numbers, which most of zone 34 is
    assert zones[34].parent == by_planet["zenith"].number
    # the Area on Frigid, in zone 1 (on Earth): in a zone of zone 1's on Frigid; its Earth Shape's flag dropped
    area = documents["areas"][0]
    assert isinstance(area, AreaFile) and area.flags == []
    assert nn(next(z for z in zones.values() if z.number == area.zone)).parent == by_planet["frigid"].number
    assert [s.flags for s in area.shapes] == [[], []]
    proto = documents["structure_prototypes"][0]
    assert isinstance(proto, StructurePrototypeFile) and proto.flags == []
    assert (made.zones_on_planets, made.zones_split, made.rooms_moved, made.rooms_gained) == (2, 3, 2, 1)
    assert made.flags_dropped == 2  # the Shape's and the prototype's
    # again: nothing to do
    assert not planets_from_flags(documents)
    assert len(documents["zones"]) == len(zones)


@pytest.fixture
def world() -> Iterator[GameWorld]:
    g = th.th_boot_at(WHEN)
    yield g
    th.th_shutdown(g)


def test_a_place_is_on_its_zones_planet(world: GameWorld) -> None:
    g = world
    assert g.at(330).planet == "earth" and g.at(331).planet == "vegeta" and g.at(3412).planet == "zenith"
    assert g.at(300).planet is None
    assert nn(g.room(room_vnum(331))).gravity == 10  # Vegeta's
    assert RoomFlag.EARTH not in nn(g.room(room_vnum(330))).room_flags  # the flag is gone
    assert nn(g.room(room_vnum(330))).zone is not None


def test_the_game_asks_the_planet(world: GameWorld) -> None:
    g = world
    a, b = th.th_player(g, "Alpha", AdminLevel.MORTAL), th.th_player(g, "Beta", AdminLevel.MORTAL)
    a.leave()
    a.put_at(g.at(330))
    b.leave()
    b.put_at(g.at(300))
    assert not planet_check(a, b)
    room_set_flag(g, room_vnum(300), RoomFlag.EARTH, True)  # the harness puts the room on Earth
    assert g.at(300).planet == "earth" and planet_check(a, b)
    room_set_flag(g, room_vnum(300), RoomFlag.EARTH, False)
    assert g.at(300).planet is None and nn(g.room(room_vnum(300))).zone is g.zone_holding(300)


def test_a_moved_room_keeps_its_name(world: GameWorld) -> None:
    """A sense or a scouter names a place by its room's number, so a room moved to a planet's zone is still where it
    was (zone 3's rooms below 795 are Nexus City)."""
    g = world
    a = th.th_player(g, "Alpha", AdminLevel.MORTAL)
    for n in (300, 330):
        a.leave()
        a.put_at(g.at(n))
        assert a.sense_location() == "Nexus City"
    assert nn(g.room(room_vnum(330))).zone is not nn(g.room(room_vnum(300))).zone


def test_the_surrounding_area(world: GameWorld) -> None:
    """A message to the surrounding area (an explosion, a landing) reaches a room's zone, not the zones in it, and a
    tile's whole Area."""
    g = world
    assert g.at(300).vicinity() is g.zone_holding(300) and g.at(330).vicinity() is nn(g.room(room_vnum(330))).zone
    assert g.at(330).vicinity() is not g.at(300).vicinity()
    world_json.area_loads(g, "2.json", json.dumps(AREA))
    area = g.areas[2]
    tiles = [g.grid_tile(GridRef(GridKind.AREA, 2), Coordinates(x, 0, 0)) for x in (0, 1)]
    assert tiles and all(t.vicinity() is area for t in tiles)
    assert area.zone is not None and tiles[0].vicinity() is not area.zone
    assert NOWHERE.vicinity() is None

"""Vehicles in space (the migration's M6a, systems/vehicles.py and systems/graph.py): piloted from their controls tile
they land on a planet's pads, or at a site by its name, as every ship does; launch to the planet's orbit;
launch and deactivate marker buoys; warp (iwarp), if their prototype has the accelerator; and see the radar among a
space Area's tiles, other ships pinged (a room with no way out to one isn't on a map)."""

from __future__ import annotations

import json
import re
from collections.abc import Iterator

import pytest

from dbat.consts import AdminLevel, ContainerFlag, RoomFlag, Sector
from dbat.consts.itemdata import VAL_CONTROL_FUEL, VAL_CONTROL_VEHICLE
from dbat.entities import Character
from dbat.entities.areas import Coordinates
from dbat.entities.flags import set_flag
from dbat.entities.location import GridKind, Location
from dbat.entities.structures import Structure
from dbat.harness import th
from dbat.harness.scene_kit import landing_rooms_on_planet
from dbat.legacy.landing import ORBITS
from dbat.storage import world_json
from dbat.storage.structures import make_structure
from dbat.storage.world import save_prototype
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.vnum import obj_vnum, room_vnum

V = GridKind.VEHICLE
# A pod: its hatch at (0, 0, 0), its cockpit north of it
POD = {"format": 1, "number": 1, "name": "Pod", "keywords": "pod", "short_description": "a space pod",
       "shapes": [{"reach": {"north": 1}, "sector": "inside", "name": "A cabin"}], "controls": [0, 1, 0],
       "fuel": 50, "speed": 0, "warps": True}  # fmt: skip
# Space as an Area, three tiles east to west
SPACE = {"format": 1, "number": 1, "name": "Deep space", "zone": 3, "sector": "space", "flags": ["space"],
         "tile_name": "Deep space", "shapes": [{"reach": {"east": 4}, "sector": "space"}]}  # fmt: skip


@pytest.fixture
def world() -> Iterator[GameWorld]:
    g = th.th_boot_at(1_800_000_000)
    for orbit in ORBITS.values():
        landing_rooms_on_planet(g, room_vnum(orbit))
    save_prototype(g, world_json.prototype_loads(g, V, "1.json", json.dumps(POD)))
    world_json.area_loads(g, "1.json", json.dumps(SPACE))
    yield g
    th.th_shutdown(g)


def _typed(ch: Character, line: str) -> str:
    ch.wait = 0
    th.th_take_output(ch)
    th.th_type(ch, line)
    return re.sub(r"@.", "", th.th_output(ch))


def _pod(g: GameWorld, where: Location, name: str = "Pilot") -> tuple[Structure, Character]:
    """A pod there, and a pilot seated at its controls."""
    pod = make_structure(g, V, 1, where)
    assert isinstance(pod, Structure)
    pilot = th.th_player(g, name, AdminLevel.MORTAL)
    pilot.leave()
    pilot.put_at(nn(pod.tile(Coordinates(0, 1, 0))).location)
    assert "You take a seat in the pilot's chair." in _typed(pilot, "pilot ready")
    return pod, pilot


def _earth(g: GameWorld) -> Location:
    return g.at(ORBITS["earth"])


def test_it_lands_on_a_pad_and_launches_again(world: GameWorld) -> None:
    g = world
    pod, pilot = _pod(g, _earth(g))
    seen = _typed(pilot, "pilot land")
    assert "Land on which pad?" in seen and "pilot land (area name)" in seen and "Nexus City" in seen
    assert "Landing sequence aborted, improper coordinates." in _typed(pilot, "pilot land 9")
    assert pod.standing == _earth(g)
    assert "The ship has landed." in _typed(pilot, "pilot land 1") and pod.standing == g.at(409)
    seen = _typed(pilot, "pilot launch")
    assert "The ship has reached low orbit." in seen and pod.standing == _earth(g) and "FUEL: 50" in seen
    assert pod.burned == 1  # (as a move burns it)
    assert "You are not on a planet." not in seen
    pod.place_at(g.at(301))  # (on no planet)
    assert "You are not on a planet." in _typed(pilot, "pilot launch")
    assert "You are not where you can land" in _typed(pilot, "pilot land 1")


def test_it_crashes_down_at_a_site_by_name(world: GameWorld) -> None:
    g = world
    pod, pilot = _pod(g, _earth(g))
    seen = _typed(pilot, "pilot land kami's lookout")
    assert "slams into the ground" in seen and pod.standing == g.at(1506)
    assert nn(g.room(room_vnum(1506))).dmg == 1
    _typed(pilot, "pilot launch")
    assert "made up place" in _typed(pilot, "pilot land atlantis") and pod.standing == g.at(300)

    ship = nn(g.read_object(obj_vnum(334)))  # a ship object lands by name the same way (any number)
    ship.item_number = obj_vnum(46149)  # (a fighter's: it once could only use a pad)
    set_flag(ship, ContainerFlag.CLOSED, True)
    ship.put_at(_earth(g))
    controls = nn(g.read_object(obj_vnum(337)))
    controls.value[VAL_CONTROL_VEHICLE], controls.value[VAL_CONTROL_FUEL] = 46149, 100
    controls.put_at(g.at(301))
    old = th.th_player(g, "Old", AdminLevel.MORTAL)
    old.leave()
    old.put_at(g.at(301))
    _typed(old, "pilot ready")
    seen = _typed(old, "pilot land")
    assert "pilot land (area name)" in seen and "Nexus City" in seen  # (every ship is told so)
    assert "slams into the ground" in _typed(old, "pilot land nexus city") and ship.location == g.at(300)


def test_it_marks_buoys_and_warps_to_them(world: GameWorld) -> None:
    g = world
    earth = nn(next(z for z in g.zones.all() if z.planet == "earth").warp_point)
    nn(earth.room).room_flags |= RoomFlag.SPACE  # (the fixture has no space)
    pod, pilot = _pod(g, g.at(301))
    assert "You need to be in space to launch a marker buoy." in _typed(pilot, "pilot mark 1")
    assert "Your ship needs to be in space" in _typed(pilot, "iwarp earth")
    deep = g.grid_tile(nn(g.areas[1]).ref, Coordinates(0, 0, 0))
    pod.place_at(deep)
    assert "Which marker" in _typed(pilot, "pilot mark 4")
    assert "You enter a unique code and launch a marker buoy." in _typed(pilot, "pilot mark 1")
    assert pilot.buoy(1) == deep
    assert "You need to 'deactivate' that marker." in _typed(pilot, "pilot mark 1")

    assert "Syntax: shipwarp [" in _typed(pilot, "iwarp")
    assert "Your ship is already there!" in _typed(pilot, "iwarp buoy1")
    assert "find your ship in a new location" in _typed(pilot, "iwarp earth") and pod.standing == earth
    assert "find your ship in a new location" in _typed(pilot, "iwarp buoy1") and pod.standing == deep
    assert "You have not launched that buoy!" in _typed(pilot, "iwarp buoy2")

    assert "command it to deactivate" in _typed(pilot, "pilot deactivate 1") and not pilot.buoy(1)
    assert "You haven't launched that buoy yet." in _typed(pilot, "pilot deactivate 1")
    nn(pod.layout).warps = False
    assert "not outfitted with an Instant Travel Warp Accelerator" in _typed(pilot, "iwarp earth")


def test_its_radar_in_a_room_off_the_map_and_in_a_space_area(world: GameWorld) -> None:
    g = world
    orbit = nn(_earth(g).room)  # (the fixture has no space: its orbit made some)
    orbit.sector_type, orbit.room_flags = Sector.SPACE, orbit.room_flags | RoomFlag.SPACE
    pod, pilot = _pod(g, _earth(g))
    seen = _typed(pilot, "radar")
    assert "can't find this place on a map" in seen  # (no way out of it to a tile)
    assert "You should be in space to use the radar." in _typed(pilot, "radar earth")  # (no way there by exits)
    assert "You need to wait a few more seconds" in _typed(pilot, "radar earth")

    area = nn(g.areas[1])
    pod.place_at(g.grid_tile(area.ref, Coordinates(0, 0, 0)))
    _typed(pilot, "pilot mark 2")
    other, watcher = _pod(g, g.grid_tile(area.ref, Coordinates(2, 0, 0)), "Other")
    th.th_take_output(watcher)
    pilot.ping = 0
    seen = _typed(pilot, "radar")
    lines = seen.split("\n")
    middle = next(line for line in lines if "X" in line)
    assert "#" in middle and middle.index("#") > middle.index("X")  # (the other pod, east of it)
    assert "An unknown radar signal has been detected!" in re.sub(r"@.", "", th.th_output(watcher))
    assert other.standing.at == Coordinates(2, 0, 0)

    pod.place_at(g.grid_tile(area.ref, Coordinates(3, 0, 0)))
    assert "Your radar detects Buoy Two to the west" in _typed(pilot, "radar buoy2")
    pilot.ping = 0
    pod.place_at(g.grid_tile(area.ref, Coordinates(0, 0, 0)))
    assert "already there" in _typed(pilot, "radar buoy2")

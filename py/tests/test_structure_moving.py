"""Moving Vehicles (systems/vehicles.py): piloted from their controls tile, driven a step where the place takes vehicles
(a VEHICLE or SPACE room, or a tile of a space Area), seen going and coming, heard inside, burning their own fuel, the
pilot waiting as its speed says; into a Vehicle that carries vehicles and out again."""

from __future__ import annotations

import json
import re
from collections.abc import Iterator

import pytest

from dbat.consts import PULSE_1SEC, AdminLevel, ContainerFlag, Direction, ItemType, RoomFlag, Sector
from dbat.entities import Character, Room
from dbat.entities.areas import Coordinates
from dbat.entities.flags import set_flag
from dbat.entities.location import GridKind, Location
from dbat.entities.room import Exit
from dbat.entities.structures import Hatch, Structure, put_prototype
from dbat.harness import th
from dbat.net import admin_writes
from dbat.net.account_service import Refused
from dbat.net.accounts import Account
from dbat.storage import world_json
from dbat.storage.structures import make_structure
from dbat.storage.world import save_prototype
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.vnum import obj_vnum, room_vnum, zone_vnum

C = Coordinates
S, V = GridKind.STRUCTURE, GridKind.VEHICLE
# A ship: its hatch at (0, 0, 0), its cockpit north of it, where it's driven from
SHIP = {"format": 1, "number": 1, "name": "Ship", "keywords": "ship", "short_description": "a little ship",
        "shapes": [{"reach": {"north": 1}, "sector": "inside", "name": "A cabin"}], "controls": [0, 1, 0],
        "fuel": 3, "speed": 4}  # fmt: skip
# A carrier: its bay, where it's entered, takes vehicles
CARRIER = {"format": 1, "number": 2, "name": "Carrier", "keywords": "carrier", "short_description": "a big carrier",
           "shapes": [{"sector": "inside", "name": "A bay", "flags": ["vehicle"]}], "controls": [0, 0, 0]}  # fmt: skip
HOUSE = {"format": 1, "number": 1, "name": "House", "keywords": "house", "short_description": "a house",
         "shapes": [{"sector": "inside", "name": "A hall", "flags": ["vehicle"]}]}  # fmt: skip
# A space Area east of room 307: one tile
SPACE = {"format": 1, "number": 1, "name": "Deep space", "zone": 3, "sector": "space", "flags": ["space"],
         "tile_name": "Deep space", "shapes": [{"sector": "space"}]}  # fmt: skip
GOD = Account("God", superuser_level=AdminLevel.GREATER_GOD)


def _room(g: GameWorld, n: int, name: str, flags: RoomFlag) -> Room:
    room = Room(g)
    room.number, room.zone, room.sector_type = room_vnum(n), nn(g.zone(zone_vnum(3))), Sector.FIELD
    room.name, room.description, room.room_flags = name, f"{name}.\r\n", flags
    g.put_room(room)
    return nn(g.room(room_vnum(n)))  # (the world's own)


@pytest.fixture
def world() -> Iterator[GameWorld]:
    """Room 306, a landing field; 307 east of it, in space, and a space Area's tile east of that; 308 north of 306,
    where no ship fits."""
    g = th.th_boot_at(1_800_000_000)
    field, space = _room(g, 306, "A landing field", RoomFlag.VEHICLE), _room(g, 307, "Near space", RoomFlag.SPACE)
    shed = _room(g, 308, "A shed", RoomFlag(0))
    world_json.area_loads(g, "1.json", json.dumps(SPACE))
    field.set_exit(Direction.EAST, Exit(to_room=g.at(307)))
    field.set_exit(Direction.NORTH, Exit(to_room=g.at(308)))
    space.set_exit(Direction.WEST, Exit(to_room=g.at(306)))
    space.set_exit(Direction.EAST, Exit(to_room=world_json.place_read(g, "#A1:0:0:0")))
    shed.set_exit(Direction.SOUTH, Exit(to_room=g.at(306)))
    save_prototype(g, world_json.prototype_loads(g, V, "1.json", json.dumps(SHIP)))
    save_prototype(g, world_json.prototype_loads(g, V, "2.json", json.dumps(CARRIER)))
    save_prototype(g, world_json.prototype_loads(g, S, "1.json", json.dumps(HOUSE)))
    yield g
    th.th_shutdown(g)


def _player(g: GameWorld, name: str, level: AdminLevel = AdminLevel.MORTAL) -> Character:
    ch = th.th_player(g, name, level)
    ch.leave()
    ch.put_at(g.at(306))
    return ch


def _typed(ch: Character, line: str) -> str:
    th.th_take_output(ch)
    th.th_type(ch, line)
    return re.sub(r"@.", "", th.th_output(ch))


def _heard(ch: Character) -> str:
    text = th.th_output(ch)
    th.th_take_output(ch)
    return re.sub(r"@.", "", text)


def _made(g: GameWorld, kind: GridKind, prototype: int, where: int = 306) -> Structure:
    made = make_structure(g, kind, prototype, g.at(where))
    assert isinstance(made, Structure)
    return made


def _seated(g: GameWorld, v: Structure, name: str = "Pilot") -> Character:
    """A pilot in its cockpit, seated."""
    pilot = _player(g, name)
    pilot.leave()
    pilot.put_at(nn(v.tile(C(0, 1, 0))).location)
    assert "You take a seat in the pilot's chair." in _typed(pilot, "pilot ready")
    return pilot


def test_its_pilot_drives_it_where_ships_go(world: GameWorld) -> None:
    g = world
    ship = _made(g, V, 1)
    watcher, passenger = _player(g, "Watcher"), _player(g, "Passenger")
    passenger.leave()
    passenger.put_at(nn(ship.entrance()).location)
    pilot = _seated(g, ship)
    assert "You have nothing to control here!" in _typed(passenger, "pilot ready")  # (the hatch isn't the controls)
    assert "Apparently west doesn't exist there." in _typed(pilot, "pilot west")
    assert "The ship can't fit there!" in _typed(pilot, "pilot north")
    _heard(watcher)
    _heard(passenger)

    seen = _typed(pilot, "pilot east")
    assert ship.standing == g.at(307) and "The ship flies onward:" in seen and "Near space" in seen
    assert "FUEL: 3" in seen and pilot.wait == PULSE_1SEC  # (speed 4)
    assert "A little ship flies east." in _heard(watcher)
    assert "engines of the ship roar as it moves" in _heard(passenger)
    th.th_state_files(world)  # (its file, as the database has it)
    with open("vehicles/1.json", encoding="utf-8") as f:
        assert json.loads(f.read())["standing"] == 307  # (saved at once)

    pilot.wait = 0
    deep = world_json.place_read(g, "#A1:0:0:0")
    looker = _looker(g, deep)
    seen = _typed(pilot, "pilot east")
    assert ship.standing == deep and "Deep space" in seen and ship.zone is g.zone(zone_vnum(3))
    assert "A little ship flies in from the west." in _heard(looker)


def _looker(g: GameWorld, where: Location) -> Character:
    """Someone who was there all along (nothing heard yet), to say what is heard there next."""
    ch = _player(g, "Looker")
    ch.leave()
    ch.put_at(where)
    _heard(ch)
    return ch


def test_its_own_fuel_burns_and_runs_out(world: GameWorld) -> None:
    g = world
    ship = _made(g, V, 1)
    pilot = _seated(g, ship)
    for i in range(12):
        pilot.wait = 0
        _typed(pilot, "pilot east" if i % 2 == 0 else "pilot west")
    assert (ship.fuel, ship.burned) == (1, 0)  # (a unit every sixth move, as a ship's controls)
    ship.fuel = 0
    assert "Your ship doesn't have enough fuel to move." in _typed(pilot, "pilot east")
    assert ship.standing == g.at(306)


def test_not_with_its_hatch_open_nor_away_from_its_controls(world: GameWorld) -> None:
    g = world
    ship = _made(g, V, 1)
    pilot = _seated(g, ship)
    ship.hatch = Hatch.OPEN
    assert "The hatch is open, are you insane!?" in _typed(pilot, "pilot east")
    ship.hatch = Hatch.LOCKED
    assert "flies onward" in _typed(pilot, "pilot east")
    pilot.wait = 0
    assert "Land on which pad?" in _typed(pilot, "pilot land")  # (it may land now: tests/test_vehicle_space.py)
    assert "Thats not a valid direction." in _typed(pilot, "pilot sideways")
    pilot.leave()
    pilot.put_at(nn(ship.entrance()).location)
    assert "You have nothing to control here!" in _typed(pilot, "pilot east")


def test_into_a_carrier_and_out_again(world: GameWorld) -> None:
    g = world
    ship, carrier, house = _made(g, V, 1), _made(g, V, 2), _made(g, S, 1)
    pilot = _seated(g, ship)
    assert "Drive into what?" in _typed(pilot, "pilot into")
    assert "Nothing here by that name!" in _typed(pilot, "pilot into barn")
    assert "My, we are in a clever mood today" in _typed(pilot, "pilot into ship")
    assert "That's not a ship." in _typed(pilot, "pilot into house")
    bay = nn(carrier.entrance()).location
    seen = _typed(pilot, "pilot into carrier")
    assert ship.standing == bay and "A bay" in seen and house.standing == g.at(306)
    assert ship.holders() == [carrier] and ship.zone is g.zone(zone_vnum(3))
    in_bay = _looker(g, bay)
    seen = _typed(pilot, "pilot out")
    assert ship.standing == g.at(306) and "A landing field" in seen
    assert "A little ship exits a big carrier." in _heard(in_bay)

    hold = CARRIER | {"shapes": [{"sector": "inside", "name": "A hold"}]}
    put_prototype(g, world_json.prototype_from_document(g, V, world_json.VehiclePrototypeFile.model_validate(hold)))
    assert "That ship can't carry other ships." in _typed(pilot, "pilot into carrier")


def test_a_vehicle_prototypes_speed_is_one_to_five(world: GameWorld) -> None:
    g = world
    fast = world_json.VehiclePrototypeFile.model_validate(SHIP | {"speed": 6})
    with pytest.raises(Refused) as e:
        admin_writes.create_prototype_document(g, GOD, V, fast)
    assert e.value.code == "bad_document" and "Speed is above 5" in e.value.text
    th.th_world_files(g)
    with open("world/vehicle_prototypes/1.json", encoding="utf-8") as f:
        assert json.loads(f.read())["speed"] == 4


# ---- beside a ship of rooms ----

# The ship as today's are: a VEHICLE object (384) at room 306 leading to its hatch room, 386, with its cockpit, 387,
# north of it, where its controls (385) lie
_SHIP_ROOMS = {C(0, 0, 0): 386, C(0, 1, 0): 387}


def _ship_of_rooms(g: GameWorld) -> Character:
    """The ship of rooms, and its pilot seated in its cockpit."""
    hatch_room = _room(g, 386, "A cabin", RoomFlag(0))
    cockpit = _room(g, 387, "A cabin", RoomFlag(0))
    for room in (hatch_room, cockpit):
        room.sector_type, room.description = Sector.INSIDE, ""
    hatch_room.set_exit(Direction.NORTH, Exit(to_room=g.at(387)))
    cockpit.set_exit(Direction.SOUTH, Exit(to_room=g.at(386)))
    for n, kind, name in ((384, ItemType.VEHICLE, "ship"), (385, ItemType.CONTROL, "controls")):
        proto = g.object_prototypes.emplace(obj_vnum(n))
        proto.item_number, proto.name, proto.type_flag = obj_vnum(n), name, kind
        proto.short_description = "a little ship" if kind is ItemType.VEHICLE else "the controls"
        proto.description = (
            "A little ship is here" if kind is ItemType.VEHICLE else ""
        )  # (shown with a full stop, as the Vehicle is)
    ship, controls = nn(g.read_object(obj_vnum(384))), nn(g.read_object(obj_vnum(385)))
    ship.value[0] = 386
    set_flag(ship, ContainerFlag.CLOSED, True)
    controls.value[0], controls.value[1], controls.value[2] = 384, 4, 3
    ship.put_at(g.at(306))
    controls.put_at(g.at(387))
    pilot = _player(g, "Pilot")
    pilot.leave()
    pilot.put_at(g.at(387))
    _typed(pilot, "pilot ready")
    return pilot


def _flown(of_rooms: bool) -> list[str]:
    """What the pilot, a passenger at the hatch and a watcher at room 306 see as the ship is flown about, in a world
    of its own."""
    g = th.th_boot_at(1_800_000_000)
    try:
        field, space = _room(g, 306, "A landing field", RoomFlag.VEHICLE), _room(g, 307, "Near space", RoomFlag.SPACE)
        field.set_exit(Direction.EAST, Exit(to_room=g.at(307)))
        space.set_exit(Direction.WEST, Exit(to_room=g.at(306)))
        if of_rooms:
            pilot = _ship_of_rooms(g)
            hatch = g.at(386)
        else:
            save_prototype(g, world_json.prototype_loads(g, V, "1.json", json.dumps(SHIP)))
            ship = _made(g, V, 1)
            pilot = _seated(g, ship)
            hatch = nn(ship.entrance()).location
        watcher, passenger = _player(g, "Watcher"), _player(g, "Passenger")
        passenger.leave()
        passenger.put_at(hatch)
        seen: list[str] = []
        for line in ("pilot east", "pilot north", "pilot west", "pilot west"):
            _heard(watcher)
            _heard(passenger)
            pilot.wait = 0
            seen += [_typed(pilot, line), _heard(passenger), _heard(watcher).lower().replace("\n\r", "\r\n")]
        return seen
    finally:
        th.th_shutdown(g)


def test_flown_as_a_ship_of_rooms_is() -> None:
    """The same but for the watcher's sentences, which now start with a capital, and end "\\r\\n", not "\\n\\r"."""
    seen = _flown(of_rooms=False)
    assert "engines of the ship roar" in seen[1] and "a little ship flies east." in seen[2]
    assert "Apparently north doesn't exist there." in seen[3]
    assert seen == _flown(of_rooms=True)

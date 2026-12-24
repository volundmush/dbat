"""dbat.convert_property on the fixture world, with a player's ship and a house made in it and saved as the game saves
them (rooms and objects, what their rooms keep, the old etc/hcontrol, a rent file holding the ship's key): a Vehicle
and a Structure made beside the rooms, standing nowhere, each tile and object as in its room, the owner and the key
holder; booted, and visited with goto; not made twice."""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from pathlib import Path

import pytest

from dbat.consts import (
    HCONTROL_FILE,
    AdminLevel,
    ContainerFlag,
    Direction,
    ExitFlag,
    HouseMode,
    ItemType,
    RoomFlag,
    Sector,
)
from dbat.consts.rents import Rent
from dbat.convert_property import convert_property
from dbat.convert_space import ConvertFailed
from dbat.database.engine import DATABASE_FILE
from dbat.entities import Object, Room
from dbat.entities.areas import Coordinates
from dbat.entities.location import GridKind, GridRef
from dbat.entities.room import Exit
from dbat.export import export_world
from dbat.harness import th
from dbat.legacy import hcontrol
from dbat.legacy.hcontrol import House
from dbat.storage.rent import write_rent
from dbat.storage.save_rooms import save_room
from dbat.storage.world import save_objects, save_zone
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.vnum import obj_vnum, room_vnum, zone_vnum

C = Coordinates
WHEN = 1_800_000_000
SHIP, KEY, HATCH, CONTROLS, CHAIR = 390, 391, 392, 393, 394


def _room(g: GameWorld, n: int, name: str, flags: RoomFlag) -> Room:
    room = Room(g)
    room.number, room.zone, room.sector_type = room_vnum(n), nn(g.zone(zone_vnum(3))), Sector.INSIDE
    room.name, room.description, room.room_flags = name, f"{name}, plainly.\r\n", flags
    g.put_room(room)
    return nn(g.room(room_vnum(n)))


def _object(g: GameWorld, n: int, kind: ItemType, name: str, short: str, long: str) -> None:
    proto = g.object_prototypes.emplace(obj_vnum(n))
    proto.item_number, proto.type_flag = obj_vnum(n), kind
    proto.name, proto.short_description, proto.description = name, short, long


def _made(g: GameWorld, n: int, where: int) -> Object:
    obj = nn(g.read_object(obj_vnum(n)))
    obj.put_at(g.at(where))
    return obj


def _saved_world(g: GameWorld) -> None:
    """A two-room ship (384, its hatch room, and 385, north of it, with its controls) standing at room 300, its key held
    by Keyholder; and a house (386, and 387 east of it, whose closed door out leads to room 300), owned by Owner."""
    hatch_room, cabin = (
        _room(g, 384, "A hatch room", RoomFlag.HOUSE | RoomFlag.SHIP | RoomFlag.SAVE),
        _room(g, 385, "A cabin", RoomFlag.HOUSE | RoomFlag.SHIP | RoomFlag.SAVE),
    )
    hatch_room.set_exit(Direction.NORTH, Exit(to_room=g.at(385)))
    cabin.set_exit(Direction.SOUTH, Exit(to_room=g.at(384)))
    house = RoomFlag.HOUSE | RoomFlag.SAVE  # (Save Rooms, as the import makes the house records' rooms)
    hall, study = _room(g, 386, "A hall", house), _room(g, 387, "A study", house)
    hall.set_exit(Direction.EAST, Exit(to_room=g.at(387)))
    study.set_exit(Direction.WEST, Exit(to_room=g.at(386)))
    study.set_exit(
        Direction.OUTSIDE, Exit(keyword="door", to_room=g.at(300), exit_info=ExitFlag.ISDOOR | ExitFlag.CLOSED)
    )
    _object(g, SHIP, ItemType.VEHICLE, "pod ship 1", "a little pod No. 1", "A little pod No. 1 is resting here")
    _object(g, KEY, ItemType.KEY, "pod key", "a pod key", "A pod key lies here")
    _object(g, HATCH, ItemType.HATCH, "hatch", "the hatch", "The hatch is here")
    _object(g, CONTROLS, ItemType.CONTROL, "controls", "the controls", "The controls are here")
    _object(g, CHAIR, ItemType.OTHER, "chair", "a chair", "A chair stands here")
    ship = nn(g.obj_proto(obj_vnum(SHIP)))
    ship.value[0], ship.value[2] = 384, KEY
    hatch = _made(g, HATCH, 384)  # (puts the ship at room 300, as its value 3 says: set before)
    hatch.value[0], hatch.value[3] = SHIP, 300
    hatch.set_container_flags(ContainerFlag.CLOSEABLE | ContainerFlag.CLOSED)
    controls = _made(g, CONTROLS, 385)
    controls.value[0], controls.value[1], controls.value[2], controls.value[3] = SHIP, 3, 200, 2
    _made(g, CHAIR, 385)
    _made(g, CHAIR, 386)
    owner, keyholder = th.th_player(g, "Owner", AdminLevel.MORTAL), th.th_player(g, "Keyholder", AdminLevel.MORTAL)
    keyholder.inventory.add(g.read_object(obj_vnum(KEY)))
    assert write_rent(keyholder, Rent.CRASH, 0, "crashsave")
    records = [House(vnum=room_vnum(n), owner=owner.idnum, mode=HouseMode.UNOWNED) for n in (384, 385)]
    records += [House(vnum=room_vnum(n), owner=owner.idnum, mode=HouseMode.PRIVATE) for n in (386, 387)]
    for n in (384, 385, 386, 387):
        save_room(g, nn(g.room(room_vnum(n))))
    Path(HCONTROL_FILE).write_text(hcontrol.dumps(g, records), encoding="utf-8")  # (the old file, as it was)
    zone = nn(g.zone(zone_vnum(3)))
    assert save_zone(g, zone) and save_objects(g, zone)


@pytest.fixture
def converted() -> Iterator[GameWorld]:
    g = th.th_boot_at(WHEN)
    _saved_world(g)
    th.th_stop(g)
    yield g
    th.th_shutdown(g)


def _file(path: str) -> dict[str, object]:
    with open(path, encoding="utf-8") as f:
        return json.loads(f.read())


def test_a_ship_and_a_house_are_made_beside_their_rooms(converted: GameWorld) -> None:
    report = convert_property(Path.cwd())
    assert (report.vehicle_prototypes, report.structure_prototypes) == (1, 1)  # (the fixture has no capsule houses)
    assert (report.vehicles, report.structures, report.specials) == (1, 1, 0)
    assert (report.tiles, report.objects, report.owned, report.authorized) == (4, 2, 1, 1)
    export_world(Path(DATABASE_FILE), Path.cwd())  # (the prototypes as files)

    pod = _file("world/vehicle_prototypes/1.json")
    assert (pod["short_description"], pod["long_description"], pod["keywords"]) == (
        "a little pod", "A little pod is resting here.", "pod ship")  # fmt: skip
    assert (pod["controls"], pod["speed"], pod["fuel"]) == ([0, 1, 0], 3, 200)
    assert not pod.get("warps", False)  # (only ship 18400 had the accelerator)
    ship = _file("vehicles/1.json")
    assert "standing" not in ship and "hatch" not in ship and ship["stood"] == 300  # (closed: as written, by default)
    assert (ship["fuel"], ship["burned"], ship["old_rooms"]) == (200, 2, {"0:0:0": 384, "0:1:0": 385})
    assert ship["short_description"] == "a little pod No. 1"  # (its own: the prototype's has no number)
    assert list(nn(ship["contents"])) == ["0:1:0"]  # type: ignore[arg-type] - the chair (not the hatch, nor controls)

    house = _file("structures/1.json")
    assert (house["stood"], house.get("hatch"), house["old_rooms"]) == (300, None, {"0:0:0": 387, "-1:0:0": 386})
    assert "owner" in house and list(nn(house["contents"])) == ["-1:0:0"]  # type: ignore[arg-type]
    assert _file("world/structure_prototypes/1.json")["name"] == "A hall"

    with pytest.raises(ConvertFailed, match="made from rooms already"):
        convert_property(Path.cwd())


def test_booted_and_visited(converted: GameWorld) -> None:
    convert_property(Path.cwd())
    g = th.th_start_again(WHEN)
    ship, house = g.vehicles[1], g.structures[1]
    assert not ship.standing and ship.stood == g.at(300) and house.zone is None
    keyholder = nn(th.th_existing_player(g, "Keyholder"))
    assert ship.authorized == {keyholder.idnum} and house.owner is not None and house.owner != keyholder.idnum
    staff = th.th_player(g, "Staff", AdminLevel.IMPLEMENTOR)
    th.th_type(staff, "goto #V1:0:1:0")
    assert staff.location.grid == GridRef(GridKind.VEHICLE, 1) and staff.location.at == C(0, 1, 0)
    th.th_take_output(staff)
    th.th_type(staff, "look")
    seen = re.sub(r"@.", "", th.th_output(staff))
    assert "A cabin" in seen and "a chair" in seen.lower()
    assert g.at(385).place is not None and any(o.item_number == obj_vnum(CHAIR) for o in g.at(385).contents)  # (as was)

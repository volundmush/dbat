"""The world the zone layout's tests (test_zone_layout.py, test_layout_edit.py, test_zones_studio.py) are on, made
by hand.

Old zone 1 (planet "earth") has the Dojo's rooms 10-12 in a row east, 13 east of 12 (unnamed), 14 east of 13 through a
door, and 15 east of 14; old zone 2 (in 1) has the Shop's rooms 20-21, 22 east of 21 (unnamed), and 23 northeast of 13
and north of 22 (unnamed: two steps from each place); old zone 3 (in 1) has room 30, whose one-way exit up leads to
15; zone 4 has no rooms. Area "The Yard" is zone 1's, Area "Empty" zone 4's."""

from __future__ import annotations

from typing import cast

from pydantic import BaseModel

from dbat.storage.world_json import AreaFile, ExitFile, RoomFile, ZoneFile
from dbat.storage.world_store import WorldKind

__all__ = ["join", "room", "world", "zone"]

BACK = {"east": "west", "west": "east", "north": "south", "south": "north", "northeast": "southwest"}


def room(n: int, name: str) -> RoomFile:
    return RoomFile(number=n, name=name, description="", sector="inside")


def join(rooms: dict[int, RoomFile], a: int, way: str, b: int, *, door: bool = False, back: bool = True) -> None:
    rooms[a].exits[way] = ExitFile(to=b, door=door)
    if back:
        rooms[b].exits[BACK[way]] = ExitFile(to=a, door=door)


def zone(n: int, name: str, rooms: list[RoomFile], **more: object) -> ZoneFile:
    return ZoneFile.model_validate(
        {
            "format": 1,
            "number": n,
            "name": name,
            "builders": "",
            "lifespan": 5,
            "reset_mode": 2,
            "rooms": [r.model_dump() for r in rooms],
            **more,
        }
    )


def world() -> dict[WorldKind, list[BaseModel]]:
    rooms = {n: room(n, name) for n, name in [
        (10, "@GThe Dojo@n: Gate"), (11, "the dojo: Hall"), (12, "The Dojo: Yard"), (13, "A Lane"), (14, "A Shed"),
        (15, "A Field"), (20, "The Shop: Front"), (21, "The Shop: Back"), (22, "An Alley"), (23, "A Square"),
        (30, "A Hermit's Hut"),
    ]}  # fmt: skip
    join(rooms, 10, "east", 11)
    join(rooms, 11, "east", 12)
    join(rooms, 12, "east", 13)
    join(rooms, 13, "east", 14, door=True)
    join(rooms, 14, "east", 15)
    join(rooms, 21, "east", 22)
    join(rooms, 13, "northeast", 23)
    join(rooms, 30, "up", 15, back=False)  # (one way: not a connection)
    join(rooms, 22, "north", 23)
    zones = [
        zone(1, "Earth: Dojo and more", [rooms[n] for n in (10, 11, 12, 13, 14, 15)], planet="earth"),
        zone(2, "Earth: The Shop", [rooms[n] for n in (20, 21, 22, 23)], parent=1),
        zone(3, "Hermitage", [rooms[30]], parent=1),
        zone(4, "Nothing", []),
    ]
    areas = [
        AreaFile.model_validate({"format": 1, "number": 1, "name": "The Yard", "zone": 1}),
        AreaFile.model_validate({"format": 1, "number": 2, "name": "Empty", "zone": 4}),
    ]
    return {"zones": cast("list[BaseModel]", zones), "areas": cast("list[BaseModel]", areas)}

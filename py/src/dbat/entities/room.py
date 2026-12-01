"""A room, as libs/dbat/include/dbat/rooms.hpp's room_data."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from dbat.consts import ROOM_ID_BASE, RoomFlag
from dbat.entities.components import Occupants, RoomInventory
from dbat.entities.entity import Entity
from dbat.registry import id_list
from dbat.vnum import room_vnum, trig_vnum

if TYPE_CHECKING:
    from dbat.entities import Zone
    from dbat.structs import extra_descr_data, room_direction_data, script_data

__all__ = ["Room"]


@dataclass(slots=True, eq=False)
class Room(Entity):
    """dbat/rooms.hpp"""

    number: room_vnum = room_vnum(0)
    zone: Zone | None = None
    sector_type: int = 0
    name: str = ""
    description: str = ""
    ex_description: list[extra_descr_data] = field(default_factory=lambda: [])
    dir_option: list[room_direction_data | None] = field(default_factory=lambda: [None] * 12)
    room_flags: RoomFlag = field(default_factory=lambda: RoomFlag(0))
    proto_script: list[trig_vnum] = field(default_factory=lambda: [])
    script: script_data | None = None
    light: int = 0
    func: object | None = None
    contents: id_list = field(default_factory=lambda: id_list())
    people: id_list = field(default_factory=lambda: id_list())
    timed: int = 0
    dmg: int = 0
    gravity: int = 0
    geffect: int = 0

    @property
    def uid(self) -> int:
        """The number DG Scripts know it by: ROOM_ID_BASE past its vnum."""
        return self.number.value + ROOM_ID_BASE

    @property
    def inventory(self) -> RoomInventory:
        """What lies here."""
        return RoomInventory(self)

    @property
    def occupants(self) -> Occupants:
        """Who is here."""
        return Occupants(self)

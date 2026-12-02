"""A room, as libs/dbat/include/dbat/rooms.hpp's room_data."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from dbat.consts import (
    ITEM_CAMPFIRE,
    ROOM_ID_BASE,
    SECT_CITY,
    SECT_IMPORTANT,
    SECT_INSIDE,
    SECT_SHOP,
    SECT_SPACE,
    SECT_UNDERWATER,
    SUN_DARK,
    SUN_SET,
    Direction,
    RoomFlag,
)
from dbat.dg.owners import RoomOwner
from dbat.entities.components import Occupants, RoomInventory
from dbat.entities.entity import Entity
from dbat.registry import id_list
from dbat.vnum import obj_vnum, room_vnum, trig_vnum

if TYPE_CHECKING:
    from dbat.entities import Zone
    from dbat.structs import extra_descr_data, room_direction_data, script_data

__all__ = ["Room"]


@dataclass(slots=True, eq=False)
class Room(Entity, RoomOwner):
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

    def exit(self, d: Direction) -> room_direction_data | None:
        return self.dir_option[d.id]

    def set_exit(self, d: Direction, exit_: room_direction_data | None) -> None:
        self.dir_option[d.id] = exit_

    @property
    def inventory(self) -> RoomInventory:
        """What lies here."""
        return RoomInventory(self)

    @property
    def occupants(self) -> Occupants:
        """Who is here."""
        return Occupants(self)

    def cooking_fire(self) -> int:
        """A campfire here (1), or the grill (2, object 19093): the last of them found, newest first."""
        found = 0
        for id_ in self.contents.ids():
            obj = self.world.objects.find(id_)
            if obj is None:
                continue
            if obj.type_flag == ITEM_CAMPFIRE:
                found = 1
            elif obj.item_number == obj_vnum(19093):
                found = 2
        return found

    def is_dark(self) -> bool:
        if self.light:
            return False
        if self.cooking_fire():
            return False
        flags = self.room_flags
        if RoomFlag.NOINSTANT in flags:
            return RoomFlag.DARK in flags
        if RoomFlag.DARK in flags:
            return True
        if RoomFlag.INDOORS in flags:
            return False
        if self.sector_type in (SECT_INSIDE, SECT_CITY, SECT_IMPORTANT, SECT_SHOP, SECT_SPACE):
            return False
        return self.world.weather_info.sunlight in (SUN_SET, SUN_DARK)

    def is_light(self) -> bool:
        return not self.is_dark()

    def is_sunken(self) -> bool:
        """Under water: a mystical cube of it, or the sector."""
        return self.geffect < 0 or self.sector_type == SECT_UNDERWATER

    def player_count(self) -> int:
        """How many players are here."""
        return sum(1 for ch in self.occupants if not ch.is_npc())

"""A room, as libs/dbat/include/dbat/rooms.hpp's room_data."""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from dbat.consts import (
    ROOM_ID_BASE,
    Direction,
    ItemType,
    RoomFlag,
    Sector,
    Sun,
)
from dbat.dg.owners import RoomOwner
from dbat.entities.components import Occupants, RoomInventory
from dbat.entities.entity import Entity
from dbat.registry import id_list
from dbat.sparse import set_or_drop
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
    sector_type: Sector = Sector.INSIDE
    name: str = ""
    description: str = ""
    ex_description: list[extra_descr_data] = field(default_factory=lambda: [])
    exits: dict[Direction, room_direction_data] = field(default_factory=lambda: {})  # through exit()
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

    def copy(self) -> Room:
        """A copy of the room as an editor makes one: its exits, extra descriptions, flags, triggers and lists copied,
        its zone and script shared."""
        return dataclasses.replace(
            self,
            ex_description=[dataclasses.replace(x) for x in self.ex_description],
            exits={d: dataclasses.replace(e, exit_info=e.exit_info) for d, e in self.exits.items()},
            room_flags=self.room_flags,
            proto_script=list(self.proto_script),
            contents=self.contents.copy(),
            people=self.people.copy(),
        )

    def exit(self, d: Direction) -> room_direction_data | None:
        return self.exits.get(d)

    def set_exit(self, d: Direction, exit_: room_direction_data | None) -> None:
        set_or_drop(self.exits, d, exit_)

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
            if obj.type_flag == ItemType.CAMPFIRE:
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
        if self.sector_type in (Sector.INSIDE, Sector.CITY, Sector.IMPORTANT, Sector.SHOP, Sector.SPACE):
            return False
        return self.world.weather_info.sunlight in (Sun.SET, Sun.DARK)

    def is_light(self) -> bool:
        return not self.is_dark()

    def is_sunken(self) -> bool:
        """Under water: a mystical cube of it, or the sector."""
        return self.geffect < 0 or self.sector_type == Sector.UNDERWATER

    def player_count(self) -> int:
        """How many players are here."""
        return sum(1 for ch in self.occupants if not ch.is_npc())

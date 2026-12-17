"""A room, as libs/dbat/include/dbat/rooms.hpp's room_data."""

from __future__ import annotations

import copy
import dataclasses
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from dbat.consts import (
    ROOM_ID_BASE,
    Direction,
    ExitFlag,
    ItemType,
    RoomFlag,
    Sector,
    Sun,
)
from dbat.dg.owners import RoomOwner
from dbat.entities.components import Occupants, RoomInventory
from dbat.entities.entity import Entity
from dbat.entities.location import NOWHERE, Location
from dbat.registry import IdList
from dbat.skills import Skill
from dbat.sparse import set_or_drop
from dbat.vnum import obj_vnum, room_vnum, trig_vnum

if TYPE_CHECKING:
    from dbat.dg.scripts import ScriptData
    from dbat.entities import Zone
    from dbat.entities.resets import Reset
    from dbat.structs import ExtraDescription

__all__ = ["Exit", "Room"]


@dataclass(slots=True, eq=False)
class Exit:
    """dbat/rooms.hpp"""

    general_description: str = ""
    keyword: str = ""
    exit_info: ExitFlag = field(default_factory=lambda: ExitFlag(0))
    key: obj_vnum | None = obj_vnum(0)
    to_room: Location = NOWHERE  # where it leads; NOWHERE: nowhere, though it may still be looked at
    dclock: int = 0
    dchide: int = 0
    dcskill: Skill | None = None  # the skill a move that way is checked against
    dcmove: int = 0
    failsavetype: int = 0
    dcfailsave: int = 0
    failroom: Location = NOWHERE
    totalfailroom: Location = NOWHERE


@dataclass(slots=True, eq=False)
class Room(Entity, RoomOwner):
    """dbat/rooms.hpp"""

    number: room_vnum = room_vnum(0)
    zone: Zone | None = None  # read it freely; a room in the world changes it with move_to_zone()
    sector_type: Sector = Sector.INSIDE
    name: str = ""
    description: str = ""
    ex_description: list[ExtraDescription] = field(default_factory=lambda: [])
    exits: dict[Direction, Exit] = field(default_factory=lambda: {})  # through exit()
    room_flags: RoomFlag = field(default_factory=lambda: RoomFlag(0))
    resets: list[Reset] = field(default_factory=lambda: [])  # what its zone's reset puts back here
    proto_script: list[trig_vnum] = field(default_factory=lambda: [])
    script: ScriptData | None = None
    light: int = 0
    func: object | None = None
    contents: IdList = field(default_factory=lambda: IdList())
    people: IdList = field(default_factory=lambda: IdList())
    timed: int = 0
    dmg: int = 0
    gravity: int = 0
    geffect: int = 0

    @property
    def uid(self) -> int:
        """The number DG Scripts know it by: ROOM_ID_BASE past its vnum."""
        return self.number.value + ROOM_ID_BASE

    @property
    def location(self) -> Location:
        """The place this room is, for what takes one, or is sent there."""
        return self.world.at(self.number)

    def move_to_zone(self, zone: Zone | None) -> None:
        """This room, which is in the world, made part of zone (or of none), and no longer of the one it was in."""
        if self.zone is not None:
            self.zone.room_vnums.discard(self.number)
        self.zone = zone
        if zone is not None:
            zone.room_vnums.add(self.number)

    def copy(self) -> Room:
        """A copy of the room as an editor makes one: its exits, extra descriptions, flags, triggers and lists copied,
        its zone and script shared."""
        return dataclasses.replace(
            self,
            ex_description=[dataclasses.replace(x) for x in self.ex_description],
            exits={d: dataclasses.replace(e, exit_info=e.exit_info) for d, e in self.exits.items()},
            room_flags=self.room_flags,
            resets=copy.deepcopy(self.resets),
            proto_script=list(self.proto_script),
            contents=self.contents.copy(),
            people=self.people.copy(),
        )

    def exit(self, d: Direction) -> Exit | None:
        return self.exits.get(d)

    def set_exit(self, d: Direction, exit_: Exit | None) -> None:
        set_or_drop(self.exits, d, exit_)

    def make_exit(self, d: Direction, to: Location) -> Exit:
        """A new exit that way, leading to that place (and whoever fails to get through it, to the Void)."""
        void = self.world.at(0)
        made = Exit(to_room=to, failroom=void, totalfailroom=void)
        self.set_exit(d, made)
        return made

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

"""A zone, as libs/dbat/include/dbat/zones.hpp's zone_data.

Its rooms are those whose `zone` it is (Room.move_to_zone()), whatever their numbers, and each
holds its own resets. The range bot..top is only for
the mobs, objects, shops, guilds and triggers whose files it divides, and for finding a new room a number."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from dbat.consts import ZoneFlag
from dbat.entities.entity import Entity
from dbat.vnum import zone_vnum
lazy from dbat.systems.zone_reset import reset_zone
lazy from dbat.vnum import room_vnum

if TYPE_CHECKING:
    from dbat.entities.room import Room
    from dbat.legacy.reset_commands import ResetCommand

__all__ = ["Zone"]


@dataclass(slots=True, eq=False)
class Zone(Entity):
    """dbat/zones.hpp"""

    number: zone_vnum = zone_vnum(0)
    name: str = ""
    builders: str = ""
    lifespan: int = 0
    age: int = 0
    bot: int = 0
    top: int = 0
    reset_mode: int = 0
    min_level: int = 0
    max_level: int = 0
    zone_flags: ZoneFlag = field(default_factory=lambda: ZoneFlag(0))
    commands_read: list[ResetCommand] = field(default_factory=lambda: [])  # its file's, until boot gives them to rooms
    room_vnums: set[room_vnum] = field(default_factory=lambda: set(), repr=False)  # kept by Room.move_to_zone()

    def rooms(self) -> Iterator[Room]:
        """The zone's rooms, in number order, from a snapshot: one deleted before its turn is passed over."""
        for v in sorted(self.room_vnums, key=lambda v: v.value):
            room = self.world.room(v)
            if room is not None:
                yield room

    def reset(self) -> None:
        """Resets its rooms (systems/zone_reset.py)."""
        reset_zone(self)

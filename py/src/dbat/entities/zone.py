"""A zone, as libs/dbat/include/dbat/zones.hpp's zone_data, in a tree of zones.

Its rooms are those whose `zone` it is (Room.move_to_zone()), whatever their numbers, and each
holds its own resets. Its numbers (bot..top) are only for
the mobs, objects, shops, guilds and triggers whose files it divides, and for finding a new room a number; a zone may
have none (one that holds other zones: a planet's).

A zone may have a parent, and holds what its parents hold unless it says otherwise: its flags (flagged()), its
gravity, and the planet it is on, the nearest zone up the tree marked as one (planet_zone()). A planet's zone says
where its sky is (orbit: where launching goes, and where its landing sites are landed on from), where a ship warps
to (warp_point), and the one place flyers may fly off it from (launch_from), each NOWHERE for none; and whether the
shadow dragons may scatter in it (dragon_balls, held from its parents where it says nothing)."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from dbat.consts import ZoneFlag
from dbat.entities.entity import Entity
from dbat.entities.location import NOWHERE, Location
from dbat.vnum import vnum_range, zone_vnum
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
    numbers: vnum_range | None = None  # its mobs', objects' and the rest's numbers; None for a zone of none
    reset_mode: int = 0
    min_level: int = 0
    max_level: int = 0
    zone_flags: ZoneFlag = field(default_factory=lambda: ZoneFlag(0))
    parent: zone_vnum | None = None  # the zone it is in, if any
    planet: str | None = None  # the planet it is, by its key ("earth"), if it is one
    planet_name: str = ""  # the planet's name, as players see it ("@GEarth@n")
    gravity: int | None = None  # its rooms' gravity, where they have none of their own; None: its parent's
    orbit: Location = NOWHERE  # a planet's: the space above it
    warp_point: Location = NOWHERE  # a planet's: where shipwarp takes a ship to it
    launch_from: Location = NOWHERE  # a planet's: the one place flyers may fly off it from, if there is one
    dragon_balls: bool | None = None  # whether the shadow dragons may scatter in it; None: as its parent says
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

    # ---- the tree ----

    def parent_zone(self) -> Zone | None:
        """The zone it is in, or None (none, or one that doesn't exist)."""
        return self.world.zone(self.parent) if self.parent is not None else None

    def children(self) -> Iterator[Zone]:
        """The zones in it, in number order."""
        return (z for z in self.world.zones.all() if z.parent == self.number)

    def ancestry(self) -> Iterator[Zone]:
        """The zone, then its parent, then that one's, to the top (a loop, which saving refuses, ends it)."""
        seen: set[int] = set()
        zone: Zone | None = self
        while zone is not None and zone.number.value not in seen:
            seen.add(zone.number.value)
            yield zone
            zone = zone.parent_zone()

    def flagged(self, flag: ZoneFlag, inherit: bool = True) -> bool:
        """Whether it has the flag, or (with inherit) a zone it is in has."""
        zones = self.ancestry() if inherit else iter((self,))
        return any(flag in z.zone_flags for z in zones)

    def inherited_gravity(self) -> int | None:
        """Its gravity, or the nearest of its parents', or None."""
        return next((z.gravity for z in self.ancestry() if z.gravity is not None), None)

    def planet_zone(self) -> Zone | None:
        """The planet it is on: itself if it is one, or the nearest zone it is in that is; None for none."""
        return next((z for z in self.ancestry() if z.planet is not None), None)

    def on_planet(self) -> str | None:
        """The key of the planet it is on (planet_zone()'s), or None."""
        planet = self.planet_zone()
        return planet.planet if planet is not None else None

    def scatters_dragon_balls(self) -> bool:
        """Whether the shadow dragons may scatter in it: as it says, or the nearest of its parents that says."""
        return next((z.dragon_balls for z in self.ancestry() if z.dragon_balls is not None), False)

    def holds_number(self, n: int) -> bool:
        """Whether n is one of its numbers (a zone of none holds none)."""
        return self.numbers is not None and self.numbers.holds(n)

    def numbered_neighbours(self) -> tuple[Zone | None, Zone | None]:
        """The zones with numbers nearest before and after it, in number order: its range must stay between theirs."""
        zones = [z for z in self.world.zones.all() if z.numbers is not None]
        before = [z for z in zones if z.number.value < self.number.value]
        after = [z for z in zones if z.number.value > self.number.value]
        return (before[-1] if before else None), (after[0] if after else None)

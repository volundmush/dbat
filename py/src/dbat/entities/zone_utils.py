"""Zone accessors, as libs/dbat/src/entities/zone_utils.cpp: so far what loading and saving use."""

from __future__ import annotations

from dbat.entities import Zone
from dbat.structs import GameWorld, reset_com

__all__ = ["zone_get_cmd", "zone_place"]


def zone_get_cmd(g: GameWorld, zone: Zone, n: int) -> reset_com:
    return zone.cmd[n]


def zone_place(g: GameWorld, zone: Zone | None) -> int:
    """The zone's place among all the zones, as when zones were an array; -1 for none."""
    return next((place for place, z in enumerate(g.zones.all()) if z is zone), -1)

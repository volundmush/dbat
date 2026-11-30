"""Zone accessors, as libs/dbat/src/entities/zone_utils.cpp: so far what loading and saving use."""

from __future__ import annotations

from dbat.consts import ZoneFlag
from dbat.structs import GameWorld, reset_com, zone_data

__all__ = ["zone_flagged", "zone_get_cmd", "zone_place", "zone_set_flag"]


def zone_get_cmd(g: GameWorld, zone: zone_data, n: int) -> reset_com:
    return zone.cmd[n]


def zone_flagged(g: GameWorld, zone: zone_data, flag: ZoneFlag) -> bool:
    return flag in zone.zone_flags


def zone_place(g: GameWorld, zone: zone_data | None) -> int:
    """The zone's place among all the zones, as when zones were an array; -1 for none."""
    return next((place for place, z in enumerate(g.zones.all()) if z is zone), -1)


def zone_set_flag(zone: zone_data, flag: ZoneFlag, on: bool) -> None:
    zone.zone_flags = zone.zone_flags.with_flag(flag, on)

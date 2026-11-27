"""Zone accessors, as libs/dbat/src/entities/zone_utils.cpp: so far what loading and saving use."""

from __future__ import annotations

from dbat.structs import GameWorld, reset_com, zone_data

__all__ = ["zone_get_cmd"]


def zone_get_cmd(g: GameWorld, zone: zone_data, n: int) -> reset_com:
    return zone.cmd[n]

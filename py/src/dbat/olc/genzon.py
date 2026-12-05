"""New zones, as libs/dbat/src/olc/genzon.cpp (a zone's command list is edited by Zone's methods)."""

from __future__ import annotations

from dbat.consts import (
    GLD_PREFIX,
    MOB_PREFIX,
    OBJ_PREFIX,
    SHP_PREFIX,
    TRG_PREFIX,
    WLD_PREFIX,
    ZON_PREFIX,
    AdminLevel,
    SaveKind,
    ZoneFlag,
)
from dbat.entities import Zone
from dbat.olc.genolc import add_to_save_list
from dbat.structs import GameWorld, room_vnum
from dbat.vnum import zone_vnum
lazy from dbat.storage.world import create_zone_files

__all__ = ["create_new_zone"]

_PREFIXES = {
    "z": ZON_PREFIX,
    "w": WLD_PREFIX,
    "o": OBJ_PREFIX,
    "m": MOB_PREFIX,
    "s": SHP_PREFIX,
    "t": TRG_PREFIX,
    "g": GLD_PREFIX,
}


def create_new_zone(g: GameWorld, vzone_num: zone_vnum, bottom: room_vnum, top: room_vnum) -> Zone | str:
    """A new zone, its world files and their index entries; or, as a str, why not."""
    if vzone_num.value < 0:
        return "You can't make negative zones.\r\n"
    if bottom > top:
        return "Bottom room cannot be greater than top room.\r\n"
    # New with bpl19, the OLC interface should decide whether to allow overlap before calling this function.
    if vzone_num.value > 1000:
        return "1000 is the highest zone allowed.\r\n"
    # Make sure the zone does not exist.
    room = vzone_num.value * 100  # Old CircleMUD 100-zones.
    for i in g.zones.all():
        if i.bot <= room <= i.top:
            return "A zone already covers that area.\r\n"

    # The zone's world files, empty but for the zone and its first room, and their index entries.
    error = create_zone_files(g, vzone_num, bottom)
    if error is not None:
        return error

    zone = g.zones.emplace(vzone_num)
    zone.name = "New Zone"
    zone.number = vzone_num
    zone.builders = "None"
    zone.bot = bottom.value
    zone.top = top.value
    zone.lifespan = 30
    zone.age = 0
    zone.reset_mode = 2
    zone.zone_flags = ZoneFlag(0)
    zone.min_level = 0
    zone.max_level = AdminLevel.IMPLEMENTOR
    zone.cmd = Zone.no_commands()  # No zone commands, just terminate it with an 'S'

    for v in range(bottom.value, top.value + 1):  # rooms already in its range now belong to it
        r = g.room(room_vnum(v))
        if r is not None:
            r.zone = zone

    add_to_save_list(g, zone.number, SaveKind.ZON)
    return zone

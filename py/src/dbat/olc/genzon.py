"""Zones in the editors, as libs/dbat/src/olc/genzon.cpp: their command lists, new zones, and what the savers use."""

from __future__ import annotations

import dataclasses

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
from dbat.structs import Char, GameWorld, reset_com, room_vnum
from dbat.vnum import zone_vnum
lazy from dbat.storage.world import create_zone_files

__all__ = ["add_cmd_to_list", "count_commands", "create_new_zone", "delete_zone_command", "empty_cmd_list",
           "new_command", "remove_room_zone_commands"]  # fmt: skip

_PREFIXES = {
    "z": ZON_PREFIX,
    "w": WLD_PREFIX,
    "o": OBJ_PREFIX,
    "m": MOB_PREFIX,
    "s": SHP_PREFIX,
    "t": TRG_PREFIX,
    "g": GLD_PREFIX,
}


def count_commands(cmds: list[reset_com]) -> int:
    """The commands before the closing 'S'."""
    count = 0
    while chr(cmds[count].command.code) != "S":
        count += 1
    return count


def empty_cmd_list() -> list[reset_com]:
    return [reset_com(command=Char.of("S"))]


def add_cmd_to_list(cmds: list[reset_com], newcmd: reset_com, pos: int) -> None:
    """A copy of newcmd (which may be in the list) put at pos."""
    copy = dataclasses.replace(newcmd)
    if not cmds:
        cmds[:] = empty_cmd_list()
    cmds.insert(pos, copy)


def new_command(zone: Zone, pos: int) -> bool:
    """Error check user input and then add new (blank) command"""
    subcmd = count_commands(zone.cmd)  # Error check to ensure users hasn't given too large an index
    if pos < 0 or pos > subcmd:
        return False
    add_cmd_to_list(zone.cmd, reset_com(command=Char.of("N")), pos)  # Ok, let's add a new (blank) command
    return True


def delete_zone_command(zone: Zone, pos: int) -> None:
    """Error check user input and then remove command"""
    subcmd = count_commands(zone.cmd)
    if pos < 0 or pos >= subcmd:
        return
    del zone.cmd[pos]


def remove_room_zone_commands(zone: Zone, room_num: room_vnum) -> None:
    """Delete all entries in zone_table that relate to this room so we can add all the ones we have in their place."""
    subcmd = 0
    cmd_room = room_vnum(-2)
    while (c := chr(zone.cmd[subcmd].command.code)) != "S":
        if c in "MOTV":
            cmd_room = room_vnum(zone.cmd[subcmd].arg3)
        elif c in "DR":
            cmd_room = room_vnum(zone.cmd[subcmd].arg1)
        if cmd_room == room_num:
            del zone.cmd[subcmd]
        else:
            subcmd += 1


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
    zone.cmd = empty_cmd_list()  # No zone commands, just terminate it with an 'S'

    for v in range(bottom.value, top.value + 1):  # rooms already in its range now belong to it
        r = g.room(room_vnum(v))
        if r is not None:
            r.zone = zone

    add_to_save_list(g, zone.number, SaveKind.ZON)
    return zone

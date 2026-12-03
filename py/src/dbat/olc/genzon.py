"""Zones in the editors, as libs/dbat/src/olc/genzon.cpp: their command lists, new zones, and what the savers use."""

# ruff: noqa: E501 - made from the C++ one for one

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
    LogLevel,
    SaveKind,
    ZoneFlag,
)
from dbat.entities import Zone
from dbat.entities.room_utils import room_of
from dbat.io.load_error import load_error
from dbat.io.reader import scan_ints, text_reader
from dbat.io.writer import replace_file, text_writer
from dbat.olc.genolc import add_to_save_list
from dbat.structs import Char, GameWorld, reset_com, room_vnum
from dbat.util.formatting import str_format
from dbat.util.log import mudlog
from dbat.vnum import raw_or_none, vnum, zone_vnum

__all__ = ["add_cmd_to_list", "count_commands", "create_new_zone", "create_world_index", "delete_zone_command", "empty_cmd_list",
           "find_zone_by_thing", "new_command", "remove_room_zone_commands"]  # fmt: skip

_PREFIXES = {
    "z": ZON_PREFIX,
    "w": WLD_PREFIX,
    "o": OBJ_PREFIX,
    "m": MOB_PREFIX,
    "s": SHP_PREFIX,
    "t": TRG_PREFIX,
    "g": GLD_PREFIX,
}


def create_world_index(g: GameWorld, znum: zone_vnum, type_: str) -> None:
    """Adds <znum>.<type> to its kind's index, in order, if it isn't there."""
    prefix = _PREFIXES.get(type_[:1])
    if prefix is None:
        return  # caller messed up
    old_name = f"{prefix}/index"
    try:
        oldfile = text_reader.open(old_name)
    except load_error:
        mudlog(g, LogLevel.BRIEF, AdminLevel.IMPLEMENTOR, True, "SYSERR: OLC: Failed to open {}.", old_name)
        return
    newfile = text_writer(old_name)
    # Index contents must be in order: search through the old file for the right place, insert the new file, then
    # copy the rest over.
    entry = f"{znum.value:d}.{type_}"
    found = False
    num = [0]  # a line that isn't a number keeps the last one's
    while (line := oldfile.line()) is not None:
        if line[:1] == "$":
            newfile.write(entry + "\n$\n" if not found else "$\n")
            break
        if not found:
            scan_ints(line, num)
            if num[0] == znum.value:
                found = True
            elif num[0] > znum.value:
                found = True
                newfile.write(f"{entry}\n")
        newfile.write(f"{line}\n")
    newfile.commit()  # out with the old, in with the new


def find_zone_by_thing(g: GameWorld, vnum: int | vnum | None) -> Zone | None:
    """The first zone, in vnum order, whose range holds vnum (a room's, an object's or a mob's); None for none."""
    n = raw_or_none(vnum) if not isinstance(vnum, int) else vnum
    for _, zone in g.zones.visit():  # no snapshot: nothing changes the zones meanwhile
        if zone.bot <= n <= zone.top:
            return zone
    return None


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


def remove_room_zone_commands(g: GameWorld, zone: Zone, room_num: room_vnum) -> None:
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

    # The zone's world files, empty but for the zone and its first room.
    files = (
        (str_format("{}{:d}.zon", ZON_PREFIX, vzone_num), str_format("#{:d}\nNew Zone~\n{:d} 30 2\nS\n$\n", vzone_num, vzone_num.value * 100 + 99),
         "SYSERR: OLC: Can't write new zone file.", "Could not write zone file.\r\n"),
        (str_format("{}{:d}.wld", WLD_PREFIX, vzone_num), str_format("#{:d}\nThe Beginning~\nNot much here.\n~\n{:d} 0 0\nS\n$\n", bottom, vzone_num),
         "SYSERR: OLC: Can't write new world file.", "Could not write world file.\r\n"),
        (str_format("{}{:d}.mob", MOB_PREFIX, vzone_num), "$\n", "SYSERR: OLC: Can't write new mob file.", "Could not write mobile file.\r\n"),
        (str_format("{}{:d}.obj", OBJ_PREFIX, vzone_num), "$\n", "SYSERR: OLC: Can't write new obj file.", "Could not write object file.\r\n"),
        (str_format("{}{:d}.shp", SHP_PREFIX, vzone_num), "$~\n", "SYSERR: OLC: Can't write new shop file.", "Could not write shop file.\r\n"),
        (str_format("{}{:d}.trg", TRG_PREFIX, vzone_num), "$~\n", "SYSERR: OLC: Can't write new trigger file", "Could not write trigger file.\r\n"),
        # quirk: a '/' more than the others
        (str_format("{}/{:d}.gld", GLD_PREFIX, vzone_num), "$~\n", "SYSERR: OLC: Can't write new guild file", "Could not write guild file.\r\n"),
    )  # fmt: skip
    for path, text, log, error in files:
        if not replace_file(path, text, False):
            mudlog(g, LogLevel.BRIEF, AdminLevel.IMPLEMENTOR, True, "{}", log)
            return error

    # Update index files.
    for kind in ("zon", "wld", "mob", "obj", "shp", "trg", "gld"):
        create_world_index(g, vzone_num, kind)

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
        r = room_of(g, room_vnum(v))
        if r is not None:
            r.zone = zone

    add_to_save_list(g, zone.number, SaveKind.ZON)
    return zone

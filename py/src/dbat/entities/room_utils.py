"""The room accessors of libs/dbat/src/entities/room_utils.cpp that take a room's vnum (and so can find none), ported
by hand: the generated ones (dbat.entities.accessors) take the room itself. Where the C++ overloads a name for both,
this is the vnum one."""

from __future__ import annotations

from dbat.consts import SECT_INSIDE, room_flag
from dbat.registry import id_list
from dbat.structs import GameWorld, room_data, room_direction_data
from dbat.util.cint import int8
from dbat.vnum import room_vnum

__all__ = [
    "room_contents_slot",
    "room_flagged",
    "room_get_dir_option",
    "room_get_light",
    "room_of",
    "room_sect",
    "room_set_flag",
    "room_set_light",
]


def room_of(g: GameWorld, vnum: room_vnum | None) -> room_data | None:
    return g.rooms.find(vnum) if vnum is not None else None


def room_sect(g: GameWorld, room: room_vnum | None) -> int:
    r = room_of(g, room)
    return r.sector_type if r is not None else SECT_INSIDE


def room_flagged(g: GameWorld, loc: room_vnum | None, flag: room_flag) -> bool:
    r = room_of(g, loc)
    return r is not None and r.room_flags.test(flag)


def room_set_flag(g: GameWorld, room: room_vnum | None, flag: room_flag, on: bool) -> None:
    r = room_of(g, room)
    if r is not None:
        r.room_flags.set(flag, on)


def room_contents_slot(g: GameWorld, room: room_vnum | None) -> id_list | None:
    r = room_of(g, room)
    return r.contents if r is not None else None


def room_get_light(g: GameWorld, room: room_vnum | None) -> int:
    r = room_of(g, room)
    return r.light if r is not None else 0


def room_set_light(g: GameWorld, room: room_vnum | None, v: int) -> None:
    r = room_of(g, room)
    if r is not None:
        r.light = int8(v)


def room_get_dir_option(g: GameWorld, room: room_vnum | None, i: int) -> room_direction_data | None:
    r = room_of(g, room)
    return r.dir_option[i] if r is not None else None

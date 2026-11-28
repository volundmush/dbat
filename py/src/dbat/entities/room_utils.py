"""The room accessors of libs/dbat/src/entities/room_utils.cpp that take a room's vnum (and so can find none), ported
by hand: the generated ones (dbat.entities.accessors) take the room itself. Where the C++ overloads a name for both,
this is the vnum one."""

from __future__ import annotations

from dbat.consts import (
    ITEM_CAMPFIRE,
    SECT_CITY,
    SECT_IMPORTANT,
    SECT_INSIDE,
    SECT_SHOP,
    SECT_SPACE,
    SUN_DARK,
    SUN_SET,
    exit_flag,
    room_flag,
)
from dbat.registry import id_list
from dbat.structs import GameWorld, extra_descr_data, room_data, room_direction_data, zone_data
from dbat.util.cint import int8
from dbat.vnum import obj_vnum, raw_or_none, room_vnum

__all__ = [
    "cook_element",
    "num_pc_in_room",
    "room_contents_slot",
    "room_ex_description",
    "room_ex_description_slot",
    "room_exit_flagged",
    "room_flagged",
    "room_get_dir_option",
    "room_get_dmg",
    "room_get_geffect",
    "room_get_gravity",
    "room_get_light",
    "room_get_name",
    "room_get_timed",
    "room_get_zone",
    "room_is_dark",
    "room_is_light",
    "room_of",
    "room_sect",
    "room_set_description",
    "room_set_dir_option",
    "room_set_dmg",
    "room_set_flag",
    "room_set_geffect",
    "room_set_gravity",
    "room_set_light",
    "room_set_sector_type",
    "room_set_timed",
    "room_sunken",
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


def cook_element(g: GameWorld, room: room_vnum | None) -> int:
    """A campfire in the room (1), or the grill (2, object 19093): the last of them found, newest first."""
    found = 0
    r = room_of(g, room)
    if r is None:
        return 0
    for id_ in r.contents.ids():
        obj = g.objects.find(id_)
        if obj is None:
            continue
        if obj.type_flag == ITEM_CAMPFIRE:
            found = 1
        elif obj.item_number == obj_vnum(19093):
            found = 2
    return found


def room_is_dark(g: GameWorld, room: room_vnum | None) -> bool:
    r = room_of(g, room)
    if r is None:
        from dbat.util.log import mud_log

        mud_log("room_is_dark: Invalid room {:d}.", raw_or_none(room))
        return False
    if r.light:
        return False
    if cook_element(g, room):
        return False
    flags = r.room_flags
    if flags.test(room_flag.noinstant):
        return flags.test(room_flag.dark)
    if flags.test(room_flag.dark):
        return True
    if flags.test(room_flag.indoors):
        return False
    if r.sector_type in (SECT_INSIDE, SECT_CITY, SECT_IMPORTANT, SECT_SHOP, SECT_SPACE):
        return False
    return g.weather_info.sunlight in (SUN_SET, SUN_DARK)


def room_is_light(g: GameWorld, room: room_vnum | None) -> bool:
    return not room_is_dark(g, room)


def room_set_geffect(g: GameWorld, room: room_vnum | None, v: int) -> None:
    r = room_of(g, room)
    if r is not None:
        r.geffect = v


def room_set_gravity(g: GameWorld, room: room_vnum | None, v: int) -> None:
    r = room_of(g, room)
    if r is not None:
        r.gravity = v


def room_set_dir_option(g: GameWorld, room: room_vnum | None, i: int, v: room_direction_data | None) -> None:
    """The exit, which the room now owns (in place of any it had)."""
    r = room_of(g, room)
    if r is not None:
        r.dir_option[i] = v


def room_set_sector_type(g: GameWorld, room: room_vnum | None, v: int) -> None:
    r = room_of(g, room)
    if r is not None:
        r.sector_type = v


def room_set_description(g: GameWorld, room: room_vnum | None, v: str) -> None:
    r = room_of(g, room)
    if r is not None:
        r.description = v


def room_get_zone(g: GameWorld, room: room_vnum | None) -> zone_data | None:
    r = room_of(g, room)
    return r.zone if r is not None else None


def room_sunken(g: GameWorld, room: room_vnum | None) -> bool:
    """Under water: a mystical cube of it, or the sector."""
    from dbat.consts import SECT_UNDERWATER

    r = room_of(g, room)
    return (r.geffect if r is not None else 0) < 0 or room_sect(g, room) == SECT_UNDERWATER


def room_get_name(g: GameWorld, room: room_vnum | None) -> str:
    """The room's name; no such room reads as no name."""
    r = room_of(g, room)
    return r.name if r is not None else ""


def num_pc_in_room(g: GameWorld, room: room_data | None) -> int:
    """How many players are in the room."""
    from dbat.entities.character_utils import char_is_npc
    from dbat.entities.iterate import room_people

    return sum(1 for ch in room_people(g, room) if not char_is_npc(ch))


def room_exit_flagged(ex: room_direction_data, flag: exit_flag) -> bool:
    return ex.exit_info.test(flag)


def room_get_timed(g: GameWorld, room: room_vnum | None) -> int:
    r = room_of(g, room)
    return r.timed if r is not None else 0


def room_set_timed(g: GameWorld, room: room_vnum | None, v: int) -> None:
    r = room_of(g, room)
    if r is not None:
        r.timed = v


def room_get_geffect(g: GameWorld, room: room_vnum | None) -> int:
    r = room_of(g, room)
    return r.geffect if r is not None else 0


def room_get_gravity(g: GameWorld, room: room_vnum | None) -> int:
    r = room_of(g, room)
    return r.gravity if r is not None else 0


def room_ex_description(g: GameWorld, room: room_vnum | None) -> list[extra_descr_data]:
    """(room_get_ex_description(g, room)) The room's extra descriptions; none for no room."""
    r = room_of(g, room)
    return r.ex_description if r is not None else []


def room_get_dmg(g: GameWorld, room: room_vnum | None) -> int:
    r = room_of(g, room)
    return r.dmg if r is not None else 0


def room_set_dmg(g: GameWorld, room: room_vnum | None, v: int) -> None:
    r = room_of(g, room)
    if r is not None:
        r.dmg = v


def room_ex_description_slot(room: room_data) -> list[extra_descr_data]:
    """The room's extra descriptions, the list itself."""
    return room.ex_description

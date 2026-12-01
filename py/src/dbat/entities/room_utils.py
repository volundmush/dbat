"""The room accessors of libs/dbat/src/entities/room_utils.cpp that take a room's vnum (and so can find none), ported
by hand: the generated ones (dbat.entities.accessors) take the room itself. Where the C++ overloads a name for both,
this is the vnum one."""

from __future__ import annotations

from dbat.consts import (
    SECT_INSIDE,
)
from dbat.entities import Room, Zone
from dbat.registry import id_list
from dbat.structs import GameWorld, extra_descr_data, room_direction_data
from dbat.vnum import raw_or_none, room_vnum

__all__ = [
    "cook_element",
    "num_pc_in_room",
    "room_contents_slot",
    "room_ex_description",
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
    "room_set_geffect",
    "room_set_gravity",
    "room_set_light",
    "room_set_sector_type",
    "room_set_timed",
    "room_sunken",
]


def room_of(g: GameWorld, vnum: room_vnum | None) -> Room | None:
    return g.rooms.find(vnum) if vnum is not None else None


def room_sect(g: GameWorld, room: room_vnum | None) -> int:
    r = room_of(g, room)
    return r.sector_type if r is not None else SECT_INSIDE


def room_contents_slot(g: GameWorld, room: room_vnum | None) -> id_list | None:
    r = room_of(g, room)
    return r.contents if r is not None else None


def room_get_light(g: GameWorld, room: room_vnum | None) -> int:
    r = room_of(g, room)
    return r.light if r is not None else 0


def room_set_light(g: GameWorld, room: room_vnum | None, v: int) -> None:
    r = room_of(g, room)
    if r is not None:
        r.light = v


def room_get_dir_option(g: GameWorld, room: room_vnum | None, i: int) -> room_direction_data | None:
    r = room_of(g, room)
    return r.dir_option[i] if r is not None else None


def cook_element(g: GameWorld, room: room_vnum | None) -> int:
    """The room's cooking fire (Room.cooking_fire()); none for no room."""
    r = room_of(g, room)
    return r.cooking_fire() if r is not None else 0


def room_is_dark(g: GameWorld, room: room_vnum | None) -> bool:
    """Room.is_dark(); no such room is logged and lit."""
    r = room_of(g, room)
    if r is None:
        from dbat.util.log import mud_log

        mud_log("room_is_dark: Invalid room {:d}.", raw_or_none(room))
        return False
    return r.is_dark()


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


def room_get_zone(g: GameWorld, room: room_vnum | None) -> Zone | None:
    r = room_of(g, room)
    return r.zone if r is not None else None


def room_sunken(g: GameWorld, room: room_vnum | None) -> bool:
    """Room.is_sunken(); no room (SECT_INSIDE, no gravity effect) isn't."""
    r = room_of(g, room)
    return r.is_sunken() if r is not None else False


def room_get_name(g: GameWorld, room: room_vnum | None) -> str:
    """The room's name; no such room reads as no name."""
    r = room_of(g, room)
    return r.name if r is not None else ""


def num_pc_in_room(g: GameWorld, room: Room | None) -> int:
    """Room.player_count(); none for no room."""
    return room.player_count() if room is not None else 0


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

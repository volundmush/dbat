"""Moving things about, as libs/dbat/src/entities/relocate.cpp: objects into and out of rooms, containers and
inventories, and on and off characters; characters into and out of rooms."""

from __future__ import annotations

from dbat.consts import (
    ITEM_VEHICLE,
    VAL_CONTAINER_FLAGS,
    ContainerFlag,
    ExtraFlag,
)
from dbat.dg.dg_lookup import obj_by_id
from dbat.entities import Character, Object, ObjectTemplate
from dbat.entities.character_utils import (
    char_is_evil,
    char_is_good,
    char_is_neutral,
)
from dbat.entities.components import character_to_room, object_to_room
from dbat.entities.objects import obj_get_vnum
from dbat.entities.room_utils import (
    room_get_dir_option,
)
from dbat.structs import GameWorld, id_list, room_direction_data
from dbat.util.log import mud_log
from dbat.vnum import obj_vnum, room_vnum

__all__ = [
    "char_to_room",
    "find_vehicle_by_vnum",
    "invalid_align",
    "obj_get_exit",
    "obj_get_posted_to",
    "obj_set_posted_to",
    "obj_to_char",
    "obj_to_room",
    "obj_weight_changed",
    "object_list_new_owner",
]


def obj_get_posted_to(g: GameWorld, obj: Object) -> Object | None:
    """(object_utils.cpp)"""
    return obj_by_id(g, obj.posted_to_uid) if obj.posted_to_uid else None


def obj_set_posted_to(obj: Object, v: Object | None) -> None:
    """(object_utils.cpp)"""
    obj.posted_to_uid = v.id if v is not None else 0


def obj_get_exit(g: GameWorld, obj: Object, door: int) -> room_direction_data | None:
    """(object_utils.cpp)"""
    return room_get_dir_option(g, obj.in_room, door)


def obj_container_flags(obj: ObjectTemplate) -> ContainerFlag:
    """(object_utils.cpp)"""
    flags = ContainerFlag(0)
    flags = flags.with_word(0, obj.value[VAL_CONTAINER_FLAGS])
    return flags


def obj_set_container_flags(obj: ObjectTemplate, flags: ContainerFlag) -> None:
    """(object_utils.cpp)"""
    obj.value[VAL_CONTAINER_FLAGS] = flags.word(0)


def find_vehicle_by_vnum(g: GameWorld, vnum: obj_vnum) -> Object | None:
    """(systems/vehicles.cpp) A vehicle of that vnum lying in a room, if there is one."""
    for _, i in g.objects.visit():
        if i.type_flag == ITEM_VEHICLE and i.in_room is not None and obj_get_vnum(g, i) == vnum:
            return i
    return None


def obj_to_room(g: GameWorld, object_: Object | None, room: room_vnum | None) -> None:
    """Puts an object in a room."""
    object_to_room(g, object_, room)


def obj_to_char(g: GameWorld, object_: Object | None, ch: Character | None) -> None:
    """Gives an object to a character."""
    if ch is None:
        mud_log("SYSERR: NULL obj ({}) or char ({}) passed to obj_to_char.", "obj", "ch")
        return
    ch.inventory.add(object_)


def obj_weight_changed(g: GameWorld, obj: Object, change: int) -> None:
    outer = obj.in_obj
    while outer is not None:
        outer.weight = outer.weight + change
        obj = outer
        outer = outer.in_obj
    carrier = obj.carried_by
    if carrier is not None:
        carrier.carry_weight = carrier.carry_weight + change


def invalid_align(ch: Character, obj: Object) -> bool:
    if ExtraFlag.ANTI_EVIL in obj.extra_flags and char_is_evil(ch):
        return True
    if ExtraFlag.ANTI_GOOD in obj.extra_flags and char_is_good(ch):
        return True
    return ExtraFlag.ANTI_NEUTRAL in obj.extra_flags and char_is_neutral(ch)


def char_to_room(g: GameWorld, ch: Character | None, room: room_vnum | None) -> None:
    """Places a character in a room."""
    character_to_room(g, ch, room)


def object_list_new_owner(g: GameWorld, list_: id_list, ch: Character | None) -> None:
    """Set all carried_by to point to new owner"""
    for id_ in list_.ids():
        obj = obj_by_id(g, id_)
        if obj is not None:
            object_list_new_owner(g, obj.contains, ch)
            obj.carried_by = ch

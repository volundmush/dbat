"""Moving things about, as libs/dbat/src/entities/relocate.cpp: objects into and out of rooms, containers and
inventories, and on and off characters; characters into and out of rooms."""

from __future__ import annotations

from dbat.consts import (
    VAL_CONTAINER_FLAGS,
    ContainerFlag,
)
from dbat.entities import Character, Object, ObjectTemplate
from dbat.entities.components import character_to_room, object_to_room
from dbat.entities.location import NOWHERE
from dbat.structs import GameWorld, IdList
from dbat.util.log import mud_log
from dbat.vnum import room_vnum

__all__ = ["char_to_room", "obj_to_char", "obj_to_room", "object_list_new_owner"]


def obj_container_flags(obj: ObjectTemplate) -> ContainerFlag:
    """(object_utils.cpp)"""
    flags = ContainerFlag(0)
    flags = flags.with_word(0, obj.value[VAL_CONTAINER_FLAGS])
    return flags


def obj_to_room(object_: Object | None, room: room_vnum | None) -> None:
    """Puts an object in a room."""
    if object_ is not None:
        object_.put_at(object_.world.at(room))
    else:
        object_to_room(None, NOWHERE)


def obj_to_char(object_: Object | None, ch: Character | None) -> None:
    """Gives an object to a character."""
    if ch is None:
        mud_log(f"SYSERR: NULL obj ({'obj'}) or char ({'ch'}) passed to obj_to_char.")
        return
    ch.inventory.add(object_)


def char_to_room(ch: Character | None, room: room_vnum | None) -> None:
    """Places a character in a room."""
    if ch is not None:
        ch.put_at(ch.world.at(room))
    else:
        character_to_room(None, NOWHERE)


def object_list_new_owner(g: GameWorld, list_: IdList, ch: Character | None) -> None:
    """Set all carried_by to point to new owner"""
    for id_ in list_.ids():
        obj = g.objects.find(id_)
        if obj is not None:
            object_list_new_owner(g, obj.contains, ch)
            obj.carried_by = ch

"""Vehicles, as libs/dbat/src/systems/vehicles.cpp: so far finding a ship's controls."""

from __future__ import annotations

from dbat.consts import ITEM_CONTROL, NUM_WEARS
from dbat.entities.character_utils import char_can_see_obj
from dbat.entities.iterate import char_inventory, obj_list
from dbat.entities.room_utils import room_of
from dbat.registry import id_list
from dbat.structs import GameWorld, char_data, obj_data

__all__ = ["find_control"]


def _get_obj_in_list_type(g: GameWorld, type_: int, list_: id_list) -> obj_data | None:
    return next((i for i in obj_list(g, list_) if i.type_flag == type_), None)


def find_control(g: GameWorld, ch: char_data) -> obj_data | None:
    """The controls ch can reach: in the room, carried, or worn."""
    room = room_of(g, ch.in_room)
    controls = _get_obj_in_list_type(g, ITEM_CONTROL, room.contents if room is not None else id_list())
    if controls is None:
        for item in char_inventory(g, ch):
            if controls is not None:
                break
            if char_can_see_obj(g, ch, item) and item.type_flag == ITEM_CONTROL:
                controls = item
    if controls is None:
        j = 0
        while j < NUM_WEARS and controls is None:
            eq = ch.equipment[j]
            if eq is not None and char_can_see_obj(g, ch, eq) and eq.type_flag == ITEM_CONTROL:
                controls = eq
            j += 1
    return controls

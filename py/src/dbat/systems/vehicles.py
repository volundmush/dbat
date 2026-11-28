"""Vehicles, as libs/dbat/src/systems/vehicles.cpp: so far finding a ship's controls."""

from __future__ import annotations

from dbat.commands.informative.look import look_at_room
from dbat.consts import ITEM_CONTROL, ITEM_HATCH, NUM_OF_DIRS, NUM_WEARS, act_to, dirs, exit_flag, rev_dir, room_flag
from dbat.entities.accessors import (
    char_get_desc,
    exit_keyword,
    obj_get_in_room,
    obj_get_short_description,
    obj_get_type_flag,
    obj_get_value,
    obj_set_value,
)
from dbat.entities.character_utils import char_can_go, char_can_see_obj, send_to_char
from dbat.entities.iterate import char_inventory, obj_list, room_contents
from dbat.entities.relocate import obj_from_room, obj_get_exit, obj_to_room
from dbat.entities.room_utils import room_flagged, room_get_dir_option, room_of
from dbat.net.messages import act, act_target, send_to_room
from dbat.registry import id_list
from dbat.structs import GameWorld, char_data, obj_data, room_vnum
from dbat.util.cint import nn
from dbat.util.formatting import str_format
from dbat.util.stringutils import add_commas, fname
from dbat.vnum import raw_or_none

__all__ = [
    "drive_in_direction",
    "find_control",
]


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


def drive_in_direction(g: GameWorld, ch: char_data, vehicle: obj_data, dir_: int) -> None:
    """The ship flown a room that way, burning fuel, if it can go."""
    ex = obj_get_exit(g, vehicle, dir_)
    if ex is None or ex.to_room is None:
        send_to_char(g, ch, "@wApparently {} doesn't exist there.\r\n", dirs[dir_])
    elif ex.exit_info.test(exit_flag.closed):
        # But the door is closed
        if exit_keyword(ex):
            send_to_char(g, ch, "@wThe {} seems to be closed.\r\n", fname(exit_keyword(ex)))
        else:
            send_to_char(g, ch, "@wIt seems to be closed.\r\n")
    elif not room_flagged(g, ex.to_room, room_flag.vehicle) and not room_flagged(g, ex.to_room, room_flag.space):
        # But the vehicle can't go that way
        send_to_char(g, ch, "@wThe ship can't fit there!\r\n")
    else:
        # But nothing!  Let's go that way!
        send_to_room(
            g,
            obj_get_in_room(vehicle),
            str_format("{} @wflies {}.\n\r", obj_get_short_description(vehicle), dirs[dir_]),
        )

        was_in = obj_get_in_room(vehicle)
        obj_from_room(g, vehicle)
        obj_to_room(g, vehicle, nn(room_get_dir_option(g, was_in, dir_)).to_room)
        controls = find_control(g, ch)
        if controls is not None:
            if obj_get_value(controls, 3) < 5:
                obj_set_value(controls, 3, obj_get_value(controls, 3) + 1)
            else:
                obj_set_value(controls, 3, 0)
                obj_set_value(controls, 2, obj_get_value(controls, 2) - 1)
                if obj_get_value(controls, 2) < 0:
                    obj_set_value(controls, 2, 0)

        for hatch in room_contents(g, room_vnum(obj_get_value(vehicle, 0))):
            if obj_get_type_flag(hatch) == ITEM_HATCH:
                obj_set_value(hatch, 3, raw_or_none(obj_get_in_room(vehicle)))

        is_in = obj_get_in_room(vehicle)

        if char_get_desc(ch) is not None:
            act(
                g,
                "@wThe @De@Wn@wg@Di@wn@We@Ds@w of the ship @rr@Ro@ra@Rr@w as it moves.",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
        send_to_char(g, ch, "@wThe ship flies onward:\r\n")
        look_at_room(g, is_in, ch, 0)
        if controls is not None:
            fuel = obj_get_value(controls, 2)
            send_to_char(
                g, ch, "@RFUEL@D: {}{}@n\r\n", "@G" if fuel >= 200 else "@Y" if fuel >= 100 else "@r", add_commas(fuel)
            )
        for door in range(NUM_OF_DIRS):
            if char_can_go(g, ch, door):
                send_to_room(
                    g,
                    nn(room_get_dir_option(g, ch.in_room, door)).to_room,
                    "@wThe @De@Wn@wg@Di@wn@We@Ds@w of the ship @rr@Ro@ra@Rr@w as it moves.\r\n",
                )
        send_to_room(
            g,
            is_in,
            str_format("{} @wflies in from the {}.\r\n", obj_get_short_description(vehicle), dirs[rev_dir[dir_]]),
        )

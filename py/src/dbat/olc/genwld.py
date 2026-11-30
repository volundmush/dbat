"""Generic OLC library, rooms, as libs/dbat/src/olc/genwld.cpp: putting an edited room into the world, and deleting
one. (Saving the rooms is db/world/rooms.py's.)"""

from __future__ import annotations

import dataclasses

from dbat.consts import ADMLVL_GOD, LOG_BRF, NUM_OF_DIRS, SL_WLD
from dbat.dg.dg_handler import extract_script
from dbat.entities.accessors import shop_rooms
from dbat.entities.iterate import room_contents, room_people
from dbat.entities.relocate import char_from_room, char_to_room, obj_from_room, obj_to_room
from dbat.entities.room_utils import room_of
from dbat.entities.zone_utils import zone_get_cmd
from dbat.olc.genolc import add_to_save_list, text_or_undefined
from dbat.structs import Char, GameWorld, room_data, room_direction_data, room_vnum
from dbat.util.asserts import nn
from dbat.util.log import mud_log, mudlog

__all__ = ["add_room", "copy_room_value", "delete_room", "free_room_strings"]


def _copy_exit(e: room_direction_data | None) -> room_direction_data | None:
    """A room owns its exits: copying the room copies them."""
    if e is None:
        return None
    return dataclasses.replace(e, exit_info=e.exit_info.copy())


def copy_room_value(room: room_data) -> room_data:
    """A copy of room as C++ copies one: its exits, extra descriptions, flags, triggers and lists copied, its zone and
    script shared."""
    return dataclasses.replace(
        room,
        ex_description=[dataclasses.replace(x) for x in room.ex_description],
        dir_option=[_copy_exit(e) for e in room.dir_option],
        room_flags=room.room_flags.copy(),
        proto_script=list(room.proto_script),
        contents=room.contents.copy(),
        people=room.people.copy(),
    )


def _assign(to: room_data, frm: room_data) -> None:
    """*to = *frm: every field, copied as copy_room_value() copies them, into the room that is in the world."""
    copied = copy_room_value(frm)
    for f in dataclasses.fields(room_data):
        setattr(to, f.name, getattr(copied, f.name))


def free_room_strings(room: room_data) -> bool:
    """Its exits go (its descriptions are freed with it)."""
    room.dir_option = [None] * NUM_OF_DIRS
    return True


def _copy_room_strings(dest: room_data, source: room_data) -> None:
    dest.description = text_or_undefined(source.description)
    dest.name = text_or_undefined(source.name)
    # exits and extra descriptions are copied with the room


def add_room(g: GameWorld, room: room_data) -> room_vnum | None:
    """The room put into the world: over the one with its number, which keeps who and what is in it, or as a new
    one."""
    vnum = room.number
    slot = room_of(g, vnum)
    if slot is not None:
        if slot.script is not None:
            extract_script(g, slot)
        people, contents = slot.people, slot.contents
        # copy_room(): Don't put people and objects in two locations.
        free_room_strings(slot)
        _assign(slot, room)
        _copy_room_strings(slot, room)
        room.people.clear()
        room.contents.clear()
        slot.people = people
        slot.contents = contents
        add_to_save_list(g, nn(room.zone).number, SL_WLD)
        mud_log("GenOLC: add_room: Updated existing room #{:d}.", vnum)
        return vnum

    slot = g.rooms.emplace(vnum)
    _assign(slot, room)
    _copy_room_strings(slot, room)
    mud_log("GenOLC: add_room: Added room {:d}.", vnum)
    add_to_save_list(g, nn(room.zone).number, SL_WLD)
    return vnum


def delete_room(g: GameWorld, vnum: room_vnum) -> bool:
    room = room_of(g, vnum)
    if vnum <= room_vnum(0) or room is None:  # Can't delete void yet.
        return False

    # Everyone with nowhere else to go ends up here.
    if vnum == g.r_mortal_start_room or vnum == g.config_info.room_nums.mortal_start_room:
        mud_log("GenOLC: delete_room: Refusing to delete the mortal start room, #{:d}.", vnum)
        return False

    add_to_save_list(g, nn(room.zone).number, SL_WLD)
    # This is something you might want to read about in the logs.
    mud_log("GenOLC: delete_room: Deleting room #{:d} ({}).", vnum, room.name)

    if g.r_immort_start_room == vnum:
        mud_log("WARNING: GenOLC: delete_room: Deleting immortal start room!")
        g.r_immort_start_room = room_vnum(0)  # The Void
    if g.r_frozen_start_room == vnum:
        mud_log("WARNING: GenOLC: delete_room: Deleting frozen start room!")
        g.r_frozen_start_room = room_vnum(0)  # The Void

    # Dump the contents of this room into the Void. We could also just extract the people, mobs, and objects here.
    for obj in list(room_contents(g, vnum)):
        obj_from_room(g, obj)
        obj_to_room(g, obj, room_vnum(0))
    for ppl in list(room_people(g, vnum)):
        char_from_room(g, ppl)
        char_to_room(g, ppl, room_vnum(0))

    free_room_strings(room)
    if room.script is not None:
        extract_script(g, room)
    room.proto_script.clear()

    # Exits to this room go nowhere, or are removed if they had nothing to show.
    for other in g.rooms.all():
        for j in range(NUM_OF_DIRS):
            e = other.dir_option[j]
            if e is None or e.to_room != vnum:
                continue
            if not e.keyword and not e.general_description:
                other.dir_option[j] = None  # no description, remove exit completely
            else:
                e.to_room = None  # description is set, just point to nowhere

    # Cancel the zone commands that used this room.
    for zone in g.zones.all():
        j = 0
        while (c := chr((cmd := zone_get_cmd(g, zone, j)).command.code)) != "S":
            if c in "MOTV":
                if room_vnum(cmd.arg3) == vnum:
                    cmd.command = Char.of("*")  # Cancel command.
            elif c in "DR":
                if room_vnum(cmd.arg1) == vnum:
                    cmd.command = Char.of("*")  # Cancel command.
            elif c not in "GPE*":
                mudlog(g, LOG_BRF, ADMLVL_GOD, True, "SYSERR: GenOLC: delete_room: Unknown zone entry found!")
            j += 1

    # Remove this room from all shop lists.
    for shop in g.shops.all():
        rooms = shop_rooms(shop)
        for k in range(len(rooms)):
            if rooms[k] == vnum:
                rooms[k] = room_vnum(0)  # set to the void

    g.rooms.take(vnum)
    return True

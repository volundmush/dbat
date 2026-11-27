"""The world's wizard commands, as libs/dbat/src/commands/wizard/world.cpp: so far find_target_room(), which attach
uses. (The commands are P5.)"""

from __future__ import annotations

from dbat.consts import ADMLVL_GOD, ADMLVL_VICE, find_flag, room_flag, zone_flag
from dbat.entities.character_utils import send_to_char
from dbat.entities.room_utils import room_flagged, room_of
from dbat.olc.genolc import can_edit_zone
from dbat.structs import GameWorld, char_data
from dbat.systems.search import get_char_vis, get_number, get_obj_vis, search_target
from dbat.util.args import take_arg
from dbat.util.ctype import is_digit
from dbat.util.stringutils import parse_int
from dbat.vnum import room_vnum

__all__ = ["find_target_room"]


def find_target_room(g: GameWorld, ch: char_data, rawroomstr: str) -> room_vnum | None:
    """The room a wizard command names: by number, or where a character or object of that name is; None, having
    told ch why, if there's none they may go to."""
    roomstr, _ = take_arg(rawroomstr)
    if not roomstr:
        send_to_char(g, ch, "You must supply a room number or name.\r\n")
        return None

    location: room_vnum | None = None
    if is_digit(roomstr[0]) and "." not in roomstr:
        location = room_vnum(parse_int(roomstr))
        if room_of(g, location) is None:
            send_to_char(g, ch, "No room exists with that number.\r\n")
            return None
    else:
        t = search_target(roomstr)
        t.number = get_number(t)
        target_mob = get_char_vis(g, ch, t, find_flag.char_world)
        if target_mob is not None:
            location = target_mob.in_room
            if location is None:
                send_to_char(g, ch, "That character is currently lost.\r\n")
                return None
        else:
            target_obj = get_obj_vis(g, ch, t)
            if target_obj is not None:
                if target_obj.in_room is not None:
                    location = target_obj.in_room
                elif target_obj.carried_by is not None and target_obj.carried_by.in_room is not None:
                    location = target_obj.carried_by.in_room
                elif target_obj.worn_by is not None and target_obj.worn_by.in_room is not None:
                    location = target_obj.worn_by.in_room
                if location is None:
                    send_to_char(g, ch, "That object is currently not in a room.\r\n")
                    return None
        if location is None:
            send_to_char(g, ch, "Nothing exists by that name.\r\n")
            return None

    # a location has been found -- if you're >= GRGOD, no restrictions.
    if ch.admlevel >= ADMLVL_VICE:
        return location
    rm = room_of(g, location)
    assert rm is not None
    zone = rm.zone
    assert zone is not None
    if not can_edit_zone(g, ch, zone) and ch.admlevel < ADMLVL_GOD and zone.zone_flags.test(zone_flag.quest):
        send_to_char(g, ch, "This target is in a quest zone.\r\n")
        return None
    if ch.admlevel < ADMLVL_VICE and zone.zone_flags.test(zone_flag.noimmort):
        send_to_char(g, ch, "This target is in a zone closed to all.\r\n")
        return None
    if room_flagged(g, location, room_flag.godroom):
        send_to_char(g, ch, "You are not godly enough to use that room!\r\n")
        return None
    return location

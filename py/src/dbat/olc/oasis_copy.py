"""Copying and building on the fly, as libs/dbat/src/olc/oasis_copy.cpp: so far buildwalk(), which moving reaches."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

import copy

from dbat.consts import ADMLVL_IMMORT, SL_WLD, abbr_dirs, dirs, pref_flag, rev_dir
from dbat.entities.accessors import char_get_desc, char_get_in_room
from dbat.entities.character_utils import (
    char_get_admlevel,
    char_get_exit,
    char_get_name,
    char_is_npc,
    char_prf_flagged,
    send_to_char,
    send_to_imm,
)
from dbat.entities.room_utils import (
    room_get_dir_option,
    room_get_name,
    room_get_zone,
    room_of,
    room_sect,
    room_set_description,
    room_set_dir_option,
)
from dbat.olc.genolc import add_to_save_list, can_edit_zone, genolc_zone_bottom, text_or_undefined
from dbat.olc.genzon import find_zone_by_thing
from dbat.olc.session import leave_olc, log_stops_editing, olc_session, open_session
from dbat.structs import GameWorld, char_data, descriptor_data, room_data, room_direction_data, room_vnum, zone_data
from dbat.systems.maputils import update_space
from dbat.util.args import skip_spaces, take_arg
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.stringutils import parse_int, search_block
from dbat.vnum import raw_or_none, vnum_or_none
lazy from dbat.db.world.rooms import save_rooms
lazy from dbat.olc.redit import redit_save_internally

__all__ = ["buildwalk", "do_dig", "do_rcopy"]


class _room_maker(olc_session):
    """dig and buildwalk make a room as redit would, for that moment in a session of their own: quirk: so leaving it,
    the room sees the builder stop using OLC, and the log has them stop editing the zone, never having started."""

    def __init__(self, zone: zone_data) -> None:
        self.zone = zone

    def parse(self, g: GameWorld, d: descriptor_data, line: str) -> None:
        pass

    def log_leaving(self, g: GameWorld, d: descriptor_data) -> None:
        log_stops_editing(g, d, self.zone.number)


def _redit_find_new_vnum(g: GameWorld, zone: zone_data) -> room_vnum | None:
    """For buildwalk. Finds the next free vnum in the zone"""
    vnum = room_vnum(genolc_zone_bottom(g, zone))
    if room_of(g, vnum) is None:
        return None
    while room_of(g, vnum) is not None:
        vnum = room_vnum(vnum.value + 1)
    return None if vnum.value > zone.top else vnum


def buildwalk(g: GameWorld, ch: char_data, dir_: int) -> bool:
    """A new room made that way, for an immortal walking with buildwalk on; whether one was."""
    from dbat.olc.oasis import send_cannot_edit

    if not char_is_npc(ch) and char_prf_flagged(g, ch, pref_flag.buildwalk) and char_get_admlevel(ch) >= ADMLVL_IMMORT:
        here_zone = nn(room_get_zone(g, char_get_in_room(ch)))
        if not can_edit_zone(g, ch, here_zone):
            send_cannot_edit(g, ch, here_zone.number)
        elif (vnum := _redit_find_new_vnum(g, here_zone)) is None:
            send_to_char(g, ch, "No free vnums are available in this zone!\r\n")
        else:
            d = nn(char_get_desc(ch))
            open_session(g, d, _room_maker(here_zone), "buildwalk()")
            room = room_data()
            room.name = "New BuildWalk Room"
            room.description = str_format("This unfinished room was created by {}.\r\n", char_get_name(ch))
            redit_save_internally(g, room, vnum, here_zone, [])  # a free one was found
            # Link rooms
            room_set_dir_option(g, char_get_in_room(ch), dir_, room_direction_data())  # char_set_exit()
            nn(char_get_exit(g, ch, dir_)).to_room = vnum
            room_set_dir_option(g, vnum, rev_dir[dir_], room_direction_data())
            nn(room_get_dir_option(g, vnum, rev_dir[dir_])).to_room = char_get_in_room(ch)
            # Report room creation to user
            send_to_char(g, ch, "@yRoom #{:d} created by BuildWalk.@n\r\n", raw_or_none(vnum))
            leave_olc(g, d)
            update_space(g)
            return True
    return False


def do_dig(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    from dbat.olc.oasis import send_cannot_edit

    # Grab the room's name (if available).
    sdir, rest = take_arg(argument)
    sroom, rest = take_arg(rest)
    new_room_name = skip_spaces(rest)

    # Can't dig if we don't know where to go.
    if not sdir or not sroom:
        send_to_char(g, ch, "Format: tunnel <direction> <room> - to create an exit\r\n        tunnel <direction> -1     - to delete an exit\r\n")  # fmt: skip
        return

    rawvnum = parse_int(sroom)
    rvnum = vnum_or_none(room_vnum, rawvnum)  # -1 removes the exit
    rrnum = rvnum
    dir_ = search_block(sdir, abbr_dirs, False)
    if dir_ < 0:
        dir_ = search_block(sdir, dirs, False)
    here = char_get_in_room(ch)
    zone = room_get_zone(g, here)

    if dir_ < 0:
        send_to_char(g, ch, "Cannot create an exit to the '{}'.\r\n", sdir)
        return
    # Make sure that the builder has access to the zone he's in.
    if zone is None or not can_edit_zone(g, ch, zone):
        send_cannot_edit(g, ch, zone.number if zone is not None else None)
        return
    # Lets not allow digging to limbo. After all, it'd just get us more errors on 'show errors'
    if rvnum == room_vnum(0):
        send_to_char(g, ch, "The target exists, but you can't dig to limbo!\r\n")
        return
    # target room == -1 removes the exit
    if rvnum is None:
        if room_get_dir_option(g, here, dir_) is not None:
            room_set_dir_option(g, here, dir_, None)
            add_to_save_list(g, nn(room_get_zone(g, here)).number, SL_WLD)
            send_to_char(g, ch, "You remove the exit to the {}.\r\n", dirs[dir_])
            return
        send_to_char(g, ch, "There is no exit to the {}.\r\nNo exit removed.\r\n", dirs[dir_])
        return
    # Can't dig in a direction, if it's already a door.
    if room_get_dir_option(g, here, dir_) is not None:
        send_to_char(g, ch, "There already is an exit to the {}.\r\n", dirs[dir_])
        return

    # Make sure that the builder has access to the zone he's linking to.
    zone = find_zone_by_thing(g, rvnum)
    if zone is None:
        send_to_char(g, ch, "You cannot link to a non-existing zone!\r\n")
        return
    if not can_edit_zone(g, ch, zone):
        send_cannot_edit(g, ch, zone.number)
        return
    # Now we know the builder is allowed to make the link. If the room doesn't exist, create it.
    if room_of(g, rrnum) is None:
        d = nn(char_get_desc(ch))
        open_session(g, d, _room_maker(zone), "do_dig")
        room = room_data()
        room.name = new_room_name or "An unfinished room"
        room.description = "You are in an unfinished room.\r\n"
        redit_save_internally(g, room, nn(rvnum), zone, [])  # a number was given
        send_to_char(g, ch, "New room ({:d}) created.\r\n", raw_or_none(rvnum))
        leave_olc(g, d)
        update_space(g)
        rrnum = rvnum  # update rrnum to the correct room rnum after adding the room

    # Now dig.
    room_set_dir_option(g, here, dir_, room_direction_data())
    exit_ = nn(room_get_dir_option(g, here, dir_))
    exit_.general_description = ""
    exit_.keyword = ""
    exit_.to_room = rrnum
    add_to_save_list(g, nn(room_get_zone(g, here)).number, SL_WLD)
    save_rooms(g, room_get_zone(g, rrnum))
    send_to_char(g, ch, "You make an exit {} to room {:d} ({}).\r\n", dirs[dir_], raw_or_none(rvnum),
                 room_get_name(g, rrnum))  # fmt: skip

    # check if we can dig from there to here.
    if room_get_dir_option(g, rrnum, rev_dir[dir_]) is not None:
        send_to_char(g, ch, "You cannot dig from {:d} to here. The target room already has an exit to the {}.\r\n",
                     raw_or_none(rvnum), dirs[rev_dir[dir_]])  # fmt: skip
    else:
        room_set_dir_option(g, rrnum, rev_dir[dir_], room_direction_data())
        back = nn(room_get_dir_option(g, rrnum, rev_dir[dir_]))
        back.general_description = ""
        back.keyword = ""
        back.to_room = char_get_in_room(ch)
        add_to_save_list(g, nn(room_get_zone(g, rrnum)).number, SL_WLD)
        save_rooms(g, room_get_zone(g, rrnum))


def do_rcopy(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    from dbat.olc.oasis import send_cannot_edit

    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)

    if not arg:
        send_to_char(g, ch, "Syntax: rclone <base rnum> <target rnum>\r\nOr be in the room you wish to be the target and provide base vnum.\r\n")  # fmt: skip
        return

    if not arg2:
        tvnum = room_vnum(parse_int(arg))
        rvnum = char_get_in_room(ch)
    else:
        rvnum = room_vnum(parse_int(arg2))
        tvnum = room_vnum(parse_int(arg))

    if rvnum == room_vnum(0) or tvnum == room_vnum(0):
        send_to_char(g, ch, "The void is fine as it is, try again.\r\n")
        return
    if rvnum == tvnum:
        send_to_char(g, ch, "Don't copy a room to its self!\r\n")
        return

    trnum = tvnum
    rrnum = rvnum
    if room_of(g, trnum) is None:
        send_to_char(g, ch, "Could not find base room: {:d}\r\n", tvnum)
        return
    target = room_of(g, rrnum)
    if target is None:
        send_to_char(g, ch, "Could not find target room: {:d}\r\n", raw_or_none(rvnum))
        return

    zone = room_get_zone(g, rrnum)
    if zone is None or not can_edit_zone(g, ch, zone):
        send_to_char(g, ch, "\r\n")
        send_cannot_edit(g, ch, zone.number if zone is not None else None)
        return

    base = nn(room_of(g, trnum))
    # Free descriptions.
    target.sector_type = room_sect(g, trnum)
    # Copy over description name and extra descriptions
    room_set_description(g, rrnum, text_or_undefined(base.description))
    target.name = text_or_undefined(base.name)
    # Copy over any existings extra descriptions
    target.ex_description = [copy.copy(e) for e in base.ex_description]
    # Finally copy over room flags
    target.room_flags = base.room_flags.copy()
    send_to_imm(g, str_format("Log: {} has copied room [{:d}] to room [{:d}].", char_get_name(ch), tvnum,
                              raw_or_none(rvnum)))  # fmt: skip
    add_to_save_list(g, nn(room_get_zone(g, rrnum)).number, SL_WLD)
    save_rooms(g, room_get_zone(g, rrnum))
    send_to_char(g, ch, "Room [{:d}] copied to room [{:d}].\r\n", tvnum, raw_or_none(rvnum))

"""Houses, as libs/dbat/src/db/house.cpp: booting them (their control records, and the objects left in them) and
crash-saving what is in them. (The house commands are P5.)

A house file (house/<vnum>.house) holds the objects' records (dbat.db.players.object_records), with no header.
"""

from __future__ import annotations

import dataclasses
import os

from dbat.consts import (
    ADMLVL_IMMORT,
    HCONTROL_FILE,
    HOUSE_CLAN,
    HOUSE_PRIVATE,
    HOUSE_UNOWNED,
    LIB_HOUSE,
    LOG_NRM,
    MAX_GUESTS,
    MAX_HOUSES,
    abbr_dirs,
    admin_flag,
    dirs,
    extra_flag,
    room_flag,
)
from dbat.db.etc.hcontrol import House_save_control, read_house_control
from dbat.db.players.index import get_id_by_name, get_name_by_id
from dbat.db.players.object_records import bag_rows, read_object_records, record_kind, write_object_record
from dbat.dg.dg_lookup import obj_by_id
from dbat.entities.accessors import (
    char_get_idnum,
    char_get_in_room,
    char_get_invis_level,
    obj_get_contains,
    obj_get_in_obj,
    obj_get_weight,
    obj_set_weight,
)
from dbat.entities.character_utils import char_adm_flagged, char_get_name, send_to_char
from dbat.entities.game_world import game_now
from dbat.entities.relocate import obj_to_room
from dbat.entities.room_utils import room_flagged, room_get_dir_option, room_of, room_set_flag
from dbat.io.load_error import load_error
from dbat.io.paths import why_unreadable
from dbat.io.reader import line_cursor, text_reader
from dbat.io.writer import text_writer
from dbat.registry import id_list
from dbat.structs import GameWorld, char_data, house_control_rec, obj_data
from dbat.util.args import skip_spaces, take_arg, take_word
from dbat.util.log import mud_log, mudlog
from dbat.util.stringutils import CAP, asctime_text, is_abbrev, parse_int, search_block, upper_first
from dbat.value_semantics import reset
from dbat.vnum import raw_or_none, room_vnum

__all__ = [
    "HCONTROL_FORMAT",
    "House_boot",
    "House_can_enter",
    "House_delete_file",
    "House_save_all",
    "do_hcontrol",
    "do_house",
    "find_house",
    "hcontrol_list_houses",
]


def House_get_filename(vnum: room_vnum | None) -> str | None:
    if vnum is None:
        return None
    return f"{LIB_HOUSE}{vnum.value}.house"


def House_save(g: GameWorld, list_: id_list, out: text_writer, location: int) -> None:
    """Saves all objects for a house (recursive; the first call must be followed by House_restore_weight())."""
    saved: list[obj_data] = []
    ids = list_.ids()

    # Newest first, an object that isn't to be rented is passed over, but only one at a time: the one after it is
    # saved whatever it is. That is how the old recursion along the list behaved, and what the house files hold.
    i = 0
    while i < len(ids):
        obj = obj_by_id(g, ids[i])
        if obj is not None and obj.extra_flags.test(extra_flag.norent) and i + 1 < len(ids):
            i += 1
            obj = obj_by_id(g, ids[i])
        elif obj is not None and obj.extra_flags.test(extra_flag.norent):
            obj = None
        if obj is not None:
            saved.append(obj)
        i += 1

    # Oldest first, each after what it contains.
    for obj in reversed(saved):
        House_save(g, obj_get_contains(obj), out, min(0, location) - 1)
        write_object_record(g, out, obj, location)
        tmp = obj_get_in_obj(obj)
        while tmp is not None:
            obj_set_weight(tmp, obj_get_weight(tmp) - obj_get_weight(obj))
            tmp = obj_get_in_obj(tmp)


def House_restore_weight(g: GameWorld, list_: id_list) -> None:
    """Restores the weight of containers after House_save() has changed them for saving."""
    for id_ in list_.ids():
        obj = obj_by_id(g, id_)
        if obj is not None:
            House_restore_weight(g, obj_get_contains(obj))
            outer = obj_get_in_obj(obj)
            if outer is not None:
                obj_set_weight(outer, obj_get_weight(outer) + obj_get_weight(obj))


def House_crashsave(g: GameWorld, vnum: room_vnum | None) -> None:
    """Saves all objects in a house."""
    room = room_of(g, vnum)
    if room is None:
        return
    path = House_get_filename(vnum)
    if path is None:
        return
    out = text_writer(path, True)
    House_save(g, room.contents, out, 0)
    saved = out.commit()
    House_restore_weight(g, room.contents)
    if saved:  # otherwise leave it flagged so the next pass tries again
        room_set_flag(g, vnum, room_flag.house_crash, False)


def House_delete_file(vnum: room_vnum | None) -> None:
    """Deletes a house's save file."""
    path = House_get_filename(vnum)
    if path is None:
        return
    if not os.path.exists(path):
        return
    try:
        os.remove(path)
    except OSError as e:
        mud_log("SYSERR: Error deleting house file #{:d}. (2): {}", raw_or_none(vnum), e.strerror or str(e))


def find_house(g: GameWorld, vnum: room_vnum | None) -> int | None:
    for i in range(g.num_of_houses):
        if g.house_control[i].vnum == vnum:
            return i
    return None


def House_boot(g: GameWorld) -> None:
    """From boot_db: loads the control records, the houses' objects, and sets their rooms' flags. A record whose
    owner or room is gone, or whose room is a house already, is dropped. load_error if the control file is broken."""
    for h in g.house_control:
        reset(h)

    file = read_house_control()
    if file.missing:
        mud_log("   No houses to load. File '{}' does not exist.", HCONTROL_FILE)
        return

    for temp_house in file.houses:
        if g.num_of_houses >= MAX_HOUSES:
            break
        if get_name_by_id(g, temp_house.owner) is None:
            continue  # owner no longer exists -- skip
        if room_of(g, temp_house.vnum) is None:
            continue  # this vnum doesn't exist -- skip
        if find_house(g, temp_house.vnum) is not None:
            continue  # this vnum is already a house -- skip

        _assign(g.house_control[g.num_of_houses], temp_house)
        g.num_of_houses += 1
        room_set_flag(g, temp_house.vnum, room_flag.house, True)
        House_load(g, temp_house.vnum)

    House_save_control(g)  # keeps what it held as etc/hcontrol.bak
    if file.converted:
        mud_log(
            "Converted {} from the old binary format ({:d} houses); the old file is kept as {}.bak",
            HCONTROL_FILE,
            len(file.houses),
            HCONTROL_FILE,
        )


def _assign(h: house_control_rec, other: house_control_rec) -> None:
    """`h = other`, by value."""
    for f in dataclasses.fields(other):
        name = f.name
        v = getattr(other, name)
        if name == "guests":
            v = list(v)
        elif name == "bitvector":
            v = v.copy()
        setattr(h, name, v)


def House_save_all(g: GameWorld) -> None:
    for i in range(g.num_of_houses):
        if room_of(g, g.house_control[i].vnum) is not None:
            House_crashsave(g, g.house_control[i].vnum)


def House_load(g: GameWorld, rvnum: room_vnum | None) -> bool:
    if room_of(g, rvnum) is None:
        return False
    path = House_get_filename(rvnum)
    if path is None:
        return False
    try:
        file = text_reader.open(path)
    except load_error:
        if os.path.exists(path):  # if it fails, NOT because of no file
            mud_log("SYSERR: READING HOUSE FILE {} (5): {}", path, why_unreadable(path))
        return False

    in_ = line_cursor(file)
    in_.next()
    rows = bag_rows(g, None, rvnum)

    def loaded(temp: obj_data, locate: int) -> None:
        obj_to_room(g, temp, rvnum)
        rows.place(temp, locate)

    try:
        read_object_records(g, in_, record_kind.house, loaded)
    except load_error as e:
        mud_log("SYSERR: {}", e.text())
        return False
    return True


def House_can_enter(g: GameWorld, ch: char_data, house: room_vnum | None) -> bool:
    """Whether ch may enter the house: anyone, unless it is private and ch neither owns it nor is a guest."""
    i = find_house(g, house)
    if char_adm_flagged(ch, admin_flag.allhouses) or i is None:
        return True
    h = g.house_control[i]
    if h.mode in (HOUSE_CLAN, HOUSE_UNOWNED):
        return True
    if h.mode == HOUSE_PRIVATE:
        return char_get_idnum(ch) == h.owner or char_get_idnum(ch) in h.guests[: h.num_of_guests]
    return False


def _House_list_guests(g: GameWorld, ch: char_data, i: int, quiet: bool) -> None:
    house = g.house_control[i]
    if house.num_of_guests == 0:
        if not quiet:
            send_to_char(g, ch, "  Guests: None\r\n")
        return

    send_to_char(g, ch, "  Guests: ")
    num_printed = 0
    for j in range(house.num_of_guests):
        temp = get_name_by_id(g, house.guests[j])  # Avoid <UNDEF>. -gg 6/21/98
        if temp is None:
            continue
        num_printed += 1
        send_to_char(g, ch, "{} ", upper_first(temp))
    if num_printed == 0:
        send_to_char(g, ch, "all dead")
    send_to_char(g, ch, "\r\n")


def hcontrol_list_houses(g: GameWorld, ch: char_data) -> None:
    if not g.num_of_houses:
        send_to_char(g, ch, "No houses have been defined.\r\n")
        return

    send_to_char(
        g,
        ch,
        "Address  Atrium  Build Date  Guests  Owner        Last Paymt\r\n-------  ------  ----------  ------  ------------ ----------\r\n",  # noqa: E501
    )
    for i in range(g.num_of_houses):
        house = g.house_control[i]
        temp = get_name_by_id(g, house.owner)
        if temp is None:
            continue
        built_on = asctime_text(house.built_on)[:10] if house.built_on else "Unknown"
        last_pay = asctime_text(house.last_payment)[:10] if house.last_payment else "None"
        send_to_char(
            g,
            ch,
            "{:>7d} {:<10}    {:>2d}    {:<12} {}\r\n",
            raw_or_none(house.vnum),
            built_on,
            house.num_of_guests,
            CAP(temp),
            last_pay,
        )
        _House_list_guests(g, ch, i, True)


# "House Control" functions

HCONTROL_FORMAT = (
    "Usage: hcontrol build <house vnum> <exit direction> <player name>\r\n"
    "       hcontrol destroy <house vnum>\r\n"
    "       hcontrol pay <house vnum>\r\n"
    "       hcontrol show\r\n"
)


def _hcontrol_build_house(g: GameWorld, ch: char_data, arg: str) -> None:
    if g.num_of_houses >= MAX_HOUSES:
        send_to_char(g, ch, "Max houses already defined.\r\n")
        return

    # first arg: house's vnum
    arg1, arg = take_arg(arg)
    if not arg1:
        send_to_char(g, ch, HCONTROL_FORMAT)
        return
    virt_house = room_vnum(parse_int(arg1))
    real_house = virt_house
    if room_of(g, real_house) is None:
        send_to_char(g, ch, "No such room exists.\r\n")
        return
    if find_house(g, virt_house) is not None:
        send_to_char(g, ch, "House already exists.\r\n")
        return

    # second arg: direction of house's exit
    arg1, arg = take_arg(arg)
    if not arg1:
        send_to_char(g, ch, HCONTROL_FORMAT)
        return
    exit_num = search_block(arg1, dirs, False)
    if exit_num < 0:
        exit_num = search_block(arg1, abbr_dirs, False)
    if exit_num < 0:
        send_to_char(g, ch, "'{}' is not a valid direction.\r\n", arg1)
        return
    exit_ = room_get_dir_option(g, real_house, exit_num)
    if exit_ is None or exit_.to_room is None:
        send_to_char(g, ch, "There is no exit {} from room {:d}.\r\n", dirs[exit_num], virt_house)
        return

    # third arg: player's name
    arg1, arg = take_arg(arg)
    if not arg1:
        send_to_char(g, ch, HCONTROL_FORMAT)
        return
    owner = get_id_by_name(g, arg1)
    if owner < 0:
        send_to_char(g, ch, "Unknown player '{}'.\r\n", arg1)
        return

    temp_house = house_control_rec()
    temp_house.mode = HOUSE_PRIVATE
    temp_house.vnum = virt_house
    temp_house.exit_num = exit_num
    temp_house.built_on = game_now(g)
    temp_house.last_payment = 0
    temp_house.owner = owner
    temp_house.num_of_guests = 0

    _assign(g.house_control[g.num_of_houses], temp_house)
    g.num_of_houses += 1

    room_set_flag(g, real_house, room_flag.house, True)
    House_crashsave(g, virt_house)

    send_to_char(g, ch, "House built.  Mazel tov!\r\n")
    House_save_control(g)


def _hcontrol_destroy_house(g: GameWorld, ch: char_data, arg: str) -> None:
    if not arg:
        send_to_char(g, ch, HCONTROL_FORMAT)
        return
    i = find_house(g, room_vnum(parse_int(arg)))
    if i is None:
        send_to_char(g, ch, "Unknown house.\r\n")
        return
    real_atrium = g.house_control[i].atrium
    if room_of(g, real_atrium) is None:
        mud_log("SYSERR: House {:d} had invalid atrium {:d}!", parse_int(arg), raw_or_none(real_atrium))
    else:
        room_set_flag(g, real_atrium, room_flag.atrium, False)

    real_house = g.house_control[i].vnum
    if room_of(g, real_house) is None:
        mud_log("SYSERR: House {:d} had invalid vnum {:d}!", parse_int(arg), raw_or_none(real_house))
    else:
        room_set_flag(g, real_house, room_flag.house, False)
        room_set_flag(g, real_house, room_flag.house_crash, False)

    House_delete_file(g.house_control[i].vnum)

    for j in range(i, g.num_of_houses - 1):
        _assign(g.house_control[j], g.house_control[j + 1])
    g.num_of_houses -= 1

    send_to_char(g, ch, "House deleted.\r\n")
    House_save_control(g)

    # Now, reset the room_flag.atrium flag on all existing houses' atriums, just in case the house we just deleted
    # shared an atrium with another house. --JE 9/19/94
    for k in range(g.num_of_houses):
        real_atrium = g.house_control[k].atrium
        if room_of(g, real_atrium) is not None:
            room_set_flag(g, real_atrium, room_flag.atrium, True)


def _hcontrol_pay_house(g: GameWorld, ch: char_data, arg: str) -> None:
    if not arg:
        send_to_char(g, ch, HCONTROL_FORMAT)
        return
    i = find_house(g, room_vnum(parse_int(arg)))
    if i is None:
        send_to_char(g, ch, "Unknown house.\r\n")
        return
    mudlog(g, LOG_NRM, max(ADMLVL_IMMORT, char_get_invis_level(g, ch)), True, "Payment for house {} collected by {}.",
           arg, char_get_name(ch))  # fmt: skip
    g.house_control[i].last_payment = game_now(g)
    House_save_control(g)
    send_to_char(g, ch, "Payment recorded.\r\n")


def do_hcontrol(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """The hcontrol command itself, used by imms to create/destroy houses."""
    arg1, rest = take_word(argument)
    arg2 = skip_spaces(rest)

    if is_abbrev(arg1, "build"):
        _hcontrol_build_house(g, ch, arg2)
    elif is_abbrev(arg1, "destroy"):
        _hcontrol_destroy_house(g, ch, arg2)
    elif is_abbrev(arg1, "pay"):
        _hcontrol_pay_house(g, ch, arg2)
    elif is_abbrev(arg1, "show"):
        hcontrol_list_houses(g, ch)
    else:
        send_to_char(g, ch, HCONTROL_FORMAT)


def do_house(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if not room_flagged(g, char_get_in_room(ch), room_flag.house):
        send_to_char(g, ch, "You must be in your house to set guests.\r\n")
        return
    i = find_house(g, char_get_in_room(ch))
    if i is None:
        send_to_char(g, ch, "Um.. this house seems to be screwed up.\r\n")
        return
    house = g.house_control[i]
    if char_get_idnum(ch) != house.owner:
        send_to_char(g, ch, "Only the primary owner can set guests.\r\n")
    elif not arg:
        _House_list_guests(g, ch, i, False)
    elif (id_ := get_id_by_name(g, arg)) < 0:
        send_to_char(g, ch, "No such player.\r\n")
    elif id_ == char_get_idnum(ch):
        send_to_char(g, ch, "It's your house!\r\n")
    else:
        for j in range(house.num_of_guests):
            if house.guests[j] == id_:
                for k in range(j, house.num_of_guests):
                    # quirk: the last guest's place takes what's past the array, which no one reads
                    house.guests[k] = house.guests[k + 1] if k + 1 < MAX_GUESTS else 0
                house.num_of_guests -= 1
                House_save_control(g)
                send_to_char(g, ch, "Guest deleted.\r\n")
                return
        if house.num_of_guests == MAX_GUESTS:
            send_to_char(g, ch, "You have too many guests.\r\n")
            return
        j = house.num_of_guests
        house.num_of_guests += 1
        house.guests[j] = id_
        House_save_control(g)
        send_to_char(g, ch, "Guest added.\r\n")

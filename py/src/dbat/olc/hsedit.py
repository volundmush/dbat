"""The house editor, as libs/dbat/src/olc/hsedit.cpp (Jamdog's House OLC): the house in one room, as the house
control list has it, or new."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

import copy

from dbat.consts import (
    ADMLVL_BUILDER,
    ADMLVL_GRGOD,
    CON_HSEDIT,
    HOUSE_NUM_FLAGS,
    HOUSE_PRIVATE,
    LOG_BRF,
    LOG_CMP,
    LOG_NRM,
    MAX_GUESTS,
    MAX_HOUSES,
    NUM_HOUSE_TYPES,
    NUM_OF_DIRS,
    HouseFlag,
    RoomFlag,
    dirs,
)
from dbat.db.etc.hcontrol import House_save_control
from dbat.db.house import House_delete_file, find_house
from dbat.db.players.index import get_id_by_name, get_name_by_id, player_name_or
from dbat.entities import Zone
from dbat.entities.accessors import char_get_idnum, char_get_olc_zone
from dbat.entities.character_utils import char_get_name, send_to_char
from dbat.entities.flags import set_flag
from dbat.entities.game_world import game_now
from dbat.entities.room_utils import room_get_dir_option, room_get_name, room_of
from dbat.name_table import name_table
from dbat.net.output import write_to_output
from dbat.olc.oasis import clear_screen
from dbat.olc.session import begin_editing, leave_olc, log_stops_editing, olc_session
from dbat.structs import GameWorld, descriptor_data, house_control_rec, room_vnum
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log, mudlog
from dbat.util.stringutils import asctime_text, parse_int, upper_first
from dbat.value_semantics import assign
from dbat.vnum import raw_or_none

__all__ = ["house_editor", "start_house_editor"]

_HOUSE_TYPES = name_table(("PLAYER_OWNED", "IMM_OWNED", "CLAN_OWNED", "UNOWNED"))

# The atrium directions' menu lines, in the order of the directions
_ATRIUM_DIRECTIONS = ("North  ", "East   ", "South  ", "West   ", "Up     ", "Down   ", "NorthW ", "NorthE ", "SouthE ",
                      "SouthW ", "Inside ", "Outside")  # fmt: skip

# numbered as hsedit_parse() logs them
_MAIN_MENU, _CONFIRM_SAVE, _OWNER_MENU, _OWNER_NAME, _OWNER_ID = 0, 1, 2, 3, 4
_ATRIUM, _DIR_MENU, _GUEST_MENU, _GUEST_ADD, _GUEST_DELETE, _GUEST_CLEAR = 6, 7, 8, 9, 10, 11
_FLAGS, _BUILD_DATE, _PAYMENT, _TYPE, _CONFIRM_DELETE, _NO_VNUM = 12, 13, 14, 15, 16, 21


def _list_guests(g: GameWorld, house: house_control_rec) -> str:
    """The guests' names, as the main menu lists them"""
    if house.num_of_guests == 0:
        return "NONE"
    names = ""
    printed = 0
    for j in range(house.num_of_guests):
        name = get_name_by_id(g, house.guests[j])
        if name is None:  # Avoid <UNDEF>. -gg 6/21/98
            continue
        printed += 1
        names += str_format("{} ", upper_first(name))
    return names if printed else "all dead"


def _menu_date(when: int, never: str) -> str:
    """A date as the menu shows it: the day, without the time"""
    return asctime_text(when)[:10] if when else never


class house_editor(olc_session):
    """The house editor: the house in one room, as the house control list has it, or new"""

    def __init__(self) -> None:
        self.asking = _MAIN_MENU
        self.zone: Zone | None = None  # the zone the house's room is in
        self.number = room_vnum(0)  # the house's room, set before the editor opens
        self.house = house_control_rec()  # the house as it's being edited
        self.changed = False

    def log_leaving(self, g: GameWorld, d: descriptor_data) -> None:
        log_stops_editing(g, d, self.zone.number if self.zone is not None else None)

    def menu(self, g: GameWorld, d: descriptor_data) -> None:
        house = self.house
        clear_screen(g, d)
        send_to_char(g, nn(d.character), str_format(
            "@D-- @RJamdog's House OLC Editor @D--\r\n@D--@g House number : @D[@c{:d}@D]     @gHouse zone: @D[@c{:d}@D]\r\n@g1@D)@g Owner       : @c{:d} -- {}\r\n@g2@D)@g Atrium      : @c{:d}\r\n@g3@D)@g Direction   : @c{}\r\n@g4@D)@g House Type  : @c{}\r\n@g5@D)@g Built on    : @c{}\r\n@g6@D)@g Payment     : @c{}\r\n@g7@D)@g Guests      : @c{}\r\n@g8@D)@g Flags       : @c{}\r\n@gX@D)@g Delete this house\r\n@gQ@D)@g Quit\r\n@gEnter choice : @n",
            self.number, nn(self.zone).number, house.owner, player_name_or(g, house.owner, "(NOBODY)"), raw_or_none(house.atrium),
            dirs[house.exit_num] if 0 <= house.exit_num <= 11 else "NONE", _HOUSE_TYPES[house.mode],
            _menu_date(house.built_on, "Unknown"), _menu_date(house.last_payment, "None"), _list_guests(g, house),
            (house.bitvector.mask_label_list() or "None ")))  # fmt: skip
        self.asking = _MAIN_MENU

    def owner_menu(self, g: GameWorld, d: descriptor_data) -> None:
        send_to_char(g, nn(d.character), str_format(
            "@g1@D)@g Owner Name : @c{}@n\r\n@g2@D)@g Owner ID   : @c{:d}\r\n@gQ@D)@g Back to main menu\r\n@gEnter choice : @n",
            player_name_or(g, self.house.owner, ""), self.house.owner))  # fmt: skip  # no owner: "(null)", once
        self.asking = _OWNER_MENU

    def dir_menu(self, g: GameWorld, d: descriptor_data) -> None:
        house = self.house
        ch = nn(d.character)
        mudlog(g, LOG_CMP, ADMLVL_BUILDER, True, "(LOG) hsedit_dir_menu: house vnum = {:d}", raw_or_none(house.vnum))
        if house.vnum is None or house.vnum < room_vnum(0) or room_of(g, house.vnum) is None:
            send_to_char(
                g,
                ch,
                "WARNING: You cannot set an atium direction before selecting a valid room vnum\r\n(Press Enter)\r\n",
            )
            self.asking = _NO_VNUM
            return
        text = ""
        for direction in range(12):
            exit_ = room_get_dir_option(g, house.vnum, direction)
            to = exit_.to_room if exit_ is not None else None
            text += str_format(
                "@g{:d}@D)@g {}: @D(@c{}@D)\r\n",
                direction + 1,
                _ATRIUM_DIRECTIONS[direction],
                "NO ROOM" if to is None else room_get_name(g, to),
            )
        text += "@gQ@D)@g Back to main menu\r\n@gEnter atrium direction : @n"
        self.asking = _DIR_MENU
        send_to_char(g, ch, text)

    def type_menu(self, g: GameWorld, d: descriptor_data) -> None:
        ch = nn(d.character)
        clear_screen(g, d)
        for t in range(NUM_HOUSE_TYPES):
            send_to_char(g, ch, "@g{:>2d}@D)@y {:<20.20} @n", t, _HOUSE_TYPES[t])
            if t % 2:
                send_to_char(g, ch, "\r\n")
        send_to_char(g, ch, "\r\nEnter house type : ")
        self.asking = _TYPE

    def guest_menu(self, g: GameWorld, d: descriptor_data) -> None:
        text = ""
        for i in range(MAX_GUESTS):
            guest = self.house.guests[i]
            text += str_format("{}@g{:d}@D)@c {} @D(@gID: @c{:d}@D)@n\r\n", " " if i < 9 else "", i + 1, player_name_or(g, guest, "@D(@yNOT SET@D)@n"),
                               0 if guest < 1 else guest)  # fmt: skip
        text += "\r\n@gA@D)@g Add a guest\r\n@gD@D)@g Delete a guest\r\n@gC@D)@g Clear guest list\r\n@gQ@D)@g Back to main menu\r\n@gEnter selection @D(@gA@D/@gD@D/@gC@D/@gQ@D)@n: "
        send_to_char(g, nn(d.character), text)
        self.asking = _GUEST_MENU

    def flags_menu(self, g: GameWorld, d: descriptor_data) -> None:
        ch = nn(d.character)
        clear_screen(g, d)
        for flag in range(HOUSE_NUM_FLAGS):
            send_to_char(g, ch, "@g{:>2d}@D)@y {:<20.20} @n", flag + 1, HouseFlag.labels()[flag])
            if flag % 2:
                send_to_char(g, ch, "\r\n")
        send_to_char(
            g,
            ch,
            "\r\nHouse flags: @g{}@n\r\nEnter house flags, 0 to quit : ",
            (self.house.bitvector.mask_label_list() or "None "),
        )
        self.asking = _FLAGS

    def save(self, g: GameWorld, d: descriptor_data) -> None:
        """Puts the house into the house control list, and flags its rooms"""
        house = self.house
        existing = find_house(g, self.number)
        if existing is not None:
            assign(g.house_control[existing], house)
        else:
            added = g.num_of_houses
            g.num_of_houses += 1
            if added < MAX_HOUSES:
                assign(g.house_control[added], house)
                g.house_control[added].vnum = self.number
            else:
                send_to_char(g, nn(d.character), "MAX House limit reached - Unable to save this house!")
                mudlog(g, LOG_NRM, ADMLVL_BUILDER, True, "HSEDIT: Max houses limit reached - Unable to save OLC data")
        if room_of(g, house.vnum) is not None:
            set_flag(room_of(g, house.vnum), RoomFlag.HOUSE, True)
        if room_of(g, house.atrium) is not None:
            set_flag(room_of(g, house.atrium), RoomFlag.ATRIUM, True)

    def delete_house(self, g: GameWorld, d: descriptor_data) -> None:
        found = find_house(g, self.house.vnum)
        if found is None:
            mudlog(g, LOG_BRF, ADMLVL_BUILDER, True, "SYSERR: hsedit: Invalid house vnum in hedit_delete_house\r\n")
            leave_olc(g, d)
            return
        i = found
        room = g.house_control[i].vnum
        if room_of(g, room) is None:
            mud_log("SYSERR: House {:d} had invalid vnum {:d}!", raw_or_none(self.house.vnum), raw_or_none(room))
        else:
            # quirk: clears room_flag.bfs_mark, meant room_flag.house and room_flag.house_crash: their numbers or-ed as
            # bits, 11 | 12 is 15
            set_flag(room_of(g, room), RoomFlag.BFS_MARK, False)
        House_delete_file(g.house_control[i].vnum)
        for k in range(i, g.num_of_houses - 1):
            assign(g.house_control[k], g.house_control[k + 1])
        g.num_of_houses -= 1
        send_to_char(g, nn(d.character), "House deleted.\r\n")
        House_save_control(g)
        leave_olc(g, d)

    def parse_guests(self, g: GameWorld, d: descriptor_data, line: str) -> bool:
        """The guest list's menu and the prompts it leads to; False if the line is for the main menu's end"""
        answer = line[:1]
        ch = nn(d.character)
        house = self.house
        a = self.asking
        if a == _GUEST_MENU:
            if answer in ("a", "A"):
                if house.num_of_guests > MAX_GUESTS - 1:
                    send_to_char(
                        g, ch, "Guest List Full! - delete some before adding more\r\nEnter selection (A/D/C/Q) : "
                    )
                else:
                    send_to_char(g, ch, "Name of guest to add: ")
                    self.asking = _GUEST_ADD
            elif answer in ("d", "D"):
                if house.num_of_guests < 1:
                    send_to_char(
                        g,
                        ch,
                        "Guest List Empty! - add a guest before trying to delete one\r\nEnter selection (A/D/C/Q) : ",
                    )
                else:
                    send_to_char(g, ch, "Name of guest to delete : ")
                    self.asking = _GUEST_DELETE
            elif answer in ("c", "C"):
                send_to_char(g, ch, "Clear guest list? (Y/N) : ")
                self.asking = _GUEST_CLEAR
            elif answer in ("q", "Q"):
                self.menu(g, d)
            else:
                send_to_char(g, ch, "Invalid choice!\r\n\r\n")
                self.guest_menu(g, d)
            return True
        if a in (_GUEST_ADD, _GUEST_DELETE):
            guest_id = get_id_by_name(g, line)
            n = house.num_of_guests
            at = next((k for k in range(n) if house.guests[k] == guest_id), None)
            if guest_id < 0:
                send_to_char(g, ch, "No such player.\r\n")
            elif guest_id == char_get_idnum(ch):
                send_to_char(g, ch, "House owner should not be in the guest list!\r\n")
            elif a == _GUEST_ADD and at is not None:
                send_to_char(g, ch, "That player is already in the guest list!.\r\n")
            elif a == _GUEST_ADD:
                house.guests[n] = guest_id
                house.num_of_guests += 1
                send_to_char(g, ch, "Guest added.\r\n")
            elif at is None:
                send_to_char(g, ch, "That player isn't in the guest list!\r\n")
            else:
                for k in range(at, n - 1):
                    house.guests[k] = house.guests[k + 1]
                house.guests[n - 1] = (
                    0 if n == len(house.guests) else house.guests[n]
                )  # what was after the list moves up, as it always did
                house.num_of_guests -= 1
                send_to_char(g, ch, "Guest deleted.\r\n")
                self.changed = True
            self.guest_menu(g, d)
            return True
        if a == _GUEST_CLEAR:
            if answer in ("n", "N"):
                send_to_char(g, ch, "Invalid choice!")  # quirk: that's no answer
                return True
            if answer in ("y", "Y"):
                house.num_of_guests = 0
                house.guests[:] = [0] * len(house.guests)
                send_to_char(g, ch, "Guest List Cleared!")
                self.changed = True
                self.guest_menu(g, d)
                return False  # quirk: and the main menu after it
            send_to_char(g, ch, "Invalid choice!\r\nClear Guest List? (Y/N) : ")
            return True
        return False

    def parse(self, g: GameWorld, d: descriptor_data, line: str) -> None:
        answer = line[:1]
        number_given = parse_int(line)
        ch = nn(d.character)
        house = self.house
        a = self.asking
        mudlog(g, LOG_CMP, ADMLVL_BUILDER, False, "(LOG) hsedit_parse: OLC mode {:d}", a)
        if a == _CONFIRM_SAVE:
            if answer in ("y", "Y"):
                self.save(g, d)
                mudlog(g, LOG_CMP, ADMLVL_BUILDER, True, "OLC: {} edits house {:d}", char_get_name(ch), self.number)
                if g.config_info.operation.auto_save_olc:
                    House_save_control(g)
                    write_to_output(g, d, "House saved to disk.\r\n")
                else:
                    write_to_output(g, d, "House saved to memory.\r\n")
                leave_olc(g, d)
            elif answer in ("n", "N"):
                leave_olc(g, d)
            else:
                send_to_char(g, ch, "Invalid choice!\r\n")
                send_to_char(g, ch, "Do you wish to save this house internally? : ")
            return
        if a == _MAIN_MENU:
            if answer in ("q", "Q"):
                if self.changed:
                    send_to_char(g, ch, "Do you wish to save this house internally? : ")
                    self.asking = _CONFIRM_SAVE
                else:
                    leave_olc(g, d)
            elif answer == "1":
                self.owner_menu(g, d)
            elif answer in ("2", "3"):
                if not house.vnum or room_of(g, house.vnum) is None:
                    send_to_char(g, ch, "ERROR: Invalid house VNUM\r\n(Press Enter)\r\n")
                    mudlog(
                        g,
                        LOG_NRM,
                        ADMLVL_GRGOD if answer == "2" else ADMLVL_BUILDER,
                        True,
                        "SYSERR: Invalid house VNUM in hsedit",
                    )
                elif answer == "2":
                    send_to_char(g, ch, "Enter atrium room vnum:")
                    self.asking = _ATRIUM
                else:
                    self.dir_menu(g, d)
            elif answer == "4":
                self.type_menu(g, d)
            elif answer == "5":
                send_to_char(g, ch, "Set build date to now? (Y/N):")
                self.asking = _BUILD_DATE
            elif answer == "6":
                send_to_char(g, ch, "Set last payment as now? (Y/N) : ")
                self.asking = _PAYMENT
            elif answer == "7":
                self.guest_menu(g, d)
            elif answer == "8":
                self.flags_menu(g, d)
            elif answer in ("x", "X"):
                send_to_char(g, ch, "Are you sure you want to delete this house? (Y/N) : ")
                self.asking = _CONFIRM_DELETE
            else:
                send_to_char(g, ch, "Invalid choice!\r\n")
                self.menu(g, d)
            return
        if a == _OWNER_MENU:
            if answer == "1":
                send_to_char(g, ch, "Enter the name of the owner : ")
                self.asking = _OWNER_NAME
            elif answer == "2":
                send_to_char(g, ch, "Enter the user id of the owner : ")
                self.asking = _OWNER_ID
            elif answer == "Q":  # quirk: not 'q'
                self.menu(g, d)
            return
        if a in (_OWNER_NAME, _OWNER_ID):
            owner = get_id_by_name(g, line) if a == _OWNER_NAME else number_given
            if (owner < 0) if a == _OWNER_NAME else get_name_by_id(g, owner) is None:
                send_to_char(g, ch, "There is no such player.\r\n")
                self.owner_menu(g, d)
                return
            house.owner = owner
        elif a == _ATRIUM:
            if number_given == 0:
                self.menu(g, d)
                return
            if room_of(g, room_vnum(number_given)) is None:
                send_to_char(
                    g, ch, "Room VNUM does not exist.\r\nEnter a valid room VNUM for this atrium (0 to exit) : "
                )
                return
            exit_to = -1  # the last direction leading there
            for direction in range(12):
                exit_ = room_get_dir_option(g, house.vnum, direction)
                if exit_ is not None and exit_.to_room == room_vnum(number_given):
                    exit_to = direction
            if exit_to < 0:
                send_to_char(
                    g, ch, "Atrium MUST be an adjoining room.\r\nEnter a valid room VNUM for this atrium (0 to exit) : "
                )
                return
            house.atrium = room_vnum(number_given)
            house.exit_num = exit_to
        elif a == _DIR_MENU:
            direction = number_given - 1
            if answer in ("q", "Q") or direction == -1:
                self.menu(g, d)
                return
            if direction < 0 or direction >= NUM_OF_DIRS:
                send_to_char(g, ch, "Invalid choice, Please select a direction (1-12, Q to quit) : ")
                return
            exit_ = room_get_dir_option(g, house.vnum, direction)
            if exit_ is None or exit_.to_room is None:
                send_to_char(
                    g,
                    ch,
                    "You cannot set the atrium to a room that doesn't exist!\r\n"
                    if exit_ is None
                    else "You cannot set the atrium to nowhere!\r\n",
                )
                self.dir_menu(g, d)
                return
            house.exit_num = direction
            house.atrium = exit_.to_room
        elif a == _NO_VNUM:  # Just an 'enter' keypress - don't do anything
            pass
        elif a in (_BUILD_DATE, _PAYMENT):  # quirk: any answer but 'n' counts as a change, though only 'y' makes one
            if answer in ("y", "Y"):
                if a == _BUILD_DATE:
                    house.built_on = game_now(g)
                else:
                    house.last_payment = game_now(g)
            elif answer in ("n", "N"):
                send_to_char(
                    g, ch, "Build Date not changed\r\n" if a == _BUILD_DATE else "Last Payment Date not changed\r\n"
                )
                self.menu(g, d)
                return
        elif a == _CONFIRM_DELETE:
            if answer in ("y", "Y"):
                self.delete_house(g, d)
                return
            if answer in ("n", "N"):
                send_to_char(g, ch, "House not deleted!\r\n")
                self.menu(g, d)
                return
        elif a in (_GUEST_MENU, _GUEST_ADD, _GUEST_DELETE, _GUEST_CLEAR):
            if self.parse_guests(g, d, line):
                return
        elif a == _TYPE:
            if number_given < 0 or number_given >= NUM_HOUSE_TYPES:
                send_to_char(g, ch, "Invalid choice!")
                self.type_menu(g, d)
                return
            house.mode = number_given
        elif a == _FLAGS:
            if number_given < 0 or number_given > HOUSE_NUM_FLAGS:
                send_to_char(g, ch, "That's not a valid choice!\r\n")
                self.flags_menu(g, d)
                return
            if number_given != 0:
                house.bitvector = house.bitvector.toggled_bit(number_given - 1)  # 1 to HOUSE_NUM_FLAGS
                self.flags_menu(g, d)
                return
        # If we get this far, something has been changed
        self.changed = True
        self.menu(g, d)


def start_house_editor(g: GameWorld, d: descriptor_data, editor: house_editor, number: int) -> None:
    """The end of do_oasis_hsedit(): the house (or a new one) copied into the editor, and its menu."""
    ch = nn(d.character)
    editor.number = room_vnum(number)
    existing = find_house(g, editor.number)
    if existing is not None:
        editor.house = copy.deepcopy(g.house_control[existing])
    elif g.num_of_houses >= MAX_HOUSES:
        # quirk: the session is left behind, though the builder isn't editing
        send_to_char(g, ch, "MAX houses limit reached ({:d}) - Unable to create more.\r\n", MAX_HOUSES)
        mudlog(g, LOG_NRM, ADMLVL_BUILDER, True, "HSEDIT: MAX houses limit reached ({:d})\r\n", MAX_HOUSES)
        return
    else:
        editor.house = house_control_rec(vnum=editor.number, exit_num=-1, built_on=game_now(g), mode=HOUSE_PRIVATE)
    editor.menu(g, d)
    begin_editing(g, d, CON_HSEDIT)
    mudlog(g, LOG_CMP, ADMLVL_BUILDER, True, "OLC: (hsedit) {} starts editing zone {:d} allowed zone {:d}", char_get_name(ch), nn(editor.zone).number,
           raw_or_none(char_get_olc_zone(g, ch)))  # fmt: skip

"""The house editor, as libs/dbat/src/olc/hsedit.cpp (Jamdog's House OLC): the house in one room, as the house
control list has it, or new."""

from __future__ import annotations

import copy
from enum import IntEnum

from dbat.consts import (
    HOUSE_NUM_FLAGS,
    MAX_GUESTS,
    MAX_HOUSES,
    AdminLevel,
    ConnectionState,
    Direction,
    HouseFlag,
    HouseMode,
    LogLevel,
    RoomFlag,
)
from dbat.entities import Zone
from dbat.entities.flags import set_flag
from dbat.entities.room_utils import room_get_dir_option, room_get_name
from dbat.name_table import name_table
from dbat.olc.editor import Answer, Editor
from dbat.olc.fields import Field, FieldKind, fields
from dbat.olc.session import log_stops_editing
from dbat.storage.etc import save_house_control
from dbat.storage.houses import delete_house
from dbat.structs import GameWorld, descriptor_data, house_control_rec, room_vnum
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log, mudlog
from dbat.util.stringutils import asctime_text, parse_int, upper_first
from dbat.value_semantics import assign
from dbat.vnum import raw_or_none

__all__ = ["HouseEditor", "start_house_editor"]

_HOUSE_TYPES = name_table(("PLAYER_OWNED", "IMM_OWNED", "CLAN_OWNED", "UNOWNED"))

# The atrium directions' menu lines, in the order of the directions
_ATRIUM_DIRECTIONS = ("North  ", "East   ", "South  ", "West   ", "Up     ", "Down   ", "NorthW ", "NorthE ", "SouthE ",
                      "SouthW ", "Inside ", "Outside")  # fmt: skip


class _Mode(IntEnum):
    """What the editor is asking, by the number each line typed is logged with ("hsedit_parse: OLC mode N")"""

    MAIN_MENU = 0
    CONFIRM_SAVE = 1
    OWNER_MENU = 2
    OWNER_NAME = 3
    OWNER_ID = 4
    ATRIUM = 6
    DIR_MENU = 7
    GUEST_MENU = 8
    GUEST_ADD = 9
    GUEST_DELETE = 10
    GUEST_CLEAR = 11
    FLAGS = 12
    BUILD_DATE = 13
    PAYMENT = 14
    TYPE = 15
    CONFIRM_DELETE = 16
    NO_VNUM = 21


fields(
    house_control_rec,
    Field("owner", FieldKind.NUMBER, "Owner"),
    Field("atrium", FieldKind.VNUM, "Atrium"),
    Field("exit_num", FieldKind.CHOICE, "Direction", choices=Direction),
    Field("mode", FieldKind.CHOICE, "House Type", choices=HouseMode),
    Field("built_on", FieldKind.NUMBER, "Built on"),
    Field("last_payment", FieldKind.NUMBER, "Payment"),
    Field("guests", FieldKind.LIST, "Guests"),
    Field("bitvector", FieldKind.FLAGS, "Flags", choices=HouseFlag),
)


def _list_guests(g: GameWorld, house: house_control_rec) -> str:
    """The guests' names, as the main menu lists them"""
    if not house.guests:
        return "NONE"
    names = ""
    printed = 0
    for guest in house.guests:
        name = g.player_name(guest)
        if name is None:  # Avoid <UNDEF>. -gg 6/21/98
            continue
        printed += 1
        names += str_format("{} ", upper_first(name))
    return names if printed else "all dead"


def _menu_date(when: int, never: str) -> str:
    """A date as the menu shows it: the day, without the time"""
    return asctime_text(when)[:10] if when else never


class HouseEditor(Editor):
    """The house editor: the house in one room, as the house control list has it, or new"""

    def __init__(self, d: descriptor_data) -> None:
        super().__init__(d)
        self.mode = _Mode.MAIN_MENU
        self.zone: Zone | None = None  # the zone the house's room is in
        self.number = room_vnum(0)  # the house's room, set before the editor opens
        self.house = house_control_rec()  # the house as it's being edited
        self.changed = False

    def log_leave(self) -> None:
        log_stops_editing(self.d, self.zone.number if self.zone is not None else None)

    def ask_as(self, mode: _Mode, answer: Answer, prompt: str = "") -> None:
        self.mode = mode
        self.ask(answer, prompt)

    def parse(self, d: descriptor_data, line: str) -> None:
        mudlog(self.world, LogLevel.COMPLETE, AdminLevel.BUILDER, False, "(LOG) hsedit_parse: OLC mode {:d}", self.mode)
        super().parse(d, line)

    def done(self) -> None:
        """Something was changed: back to the main menu"""
        self.changed = True
        self.menu()

    def menu(self) -> None:
        g = self.world
        house = self.house
        self.clear_screen()
        self.ch.send(
            "@D-- @RJamdog's House OLC Editor @D--\r\n"
            "@D--@g House number : @D[@c{:d}@D]     @gHouse zone: @D[@c{:d}@D]\r\n"
            "@g1@D)@g Owner       : @c{:d} -- {}\r\n"
            "@g2@D)@g Atrium      : @c{:d}\r\n"
            "@g3@D)@g Direction   : @c{}\r\n"
            "@g4@D)@g House Type  : @c{}\r\n"
            "@g5@D)@g Built on    : @c{}\r\n"
            "@g6@D)@g Payment     : @c{}\r\n"
            "@g7@D)@g Guests      : @c{}\r\n"
            "@g8@D)@g Flags       : @c{}\r\n"
            "@gX@D)@g Delete this house\r\n@gQ@D)@g Quit\r\n@gEnter choice : @n",
            self.number, nn(self.zone).number, house.owner, g.player_name_or(house.owner, "(NOBODY)"),
            raw_or_none(house.atrium), Direction.label_of(house.exit_num) if 0 <= house.exit_num <= 11 else "NONE",
            _HOUSE_TYPES[house.mode.id], _menu_date(house.built_on, "Unknown"), _menu_date(house.last_payment, "None"),
            _list_guests(g, house), (house.bitvector.mask_label_list() or "None "),
        )  # fmt: skip
        self.ask_as(_Mode.MAIN_MENU, self.main_choice)

    def owner_menu(self) -> None:
        g = self.world
        self.ch.send(
            "@g1@D)@g Owner Name : @c{}@n\r\n@g2@D)@g Owner ID   : @c{:d}\r\n@gQ@D)@g Back to main menu\r\n"
            "@gEnter choice : @n",
            g.player_name_or(self.house.owner, ""), self.house.owner,
        )  # fmt: skip  # no owner: "(null)", once
        self.ask_as(_Mode.OWNER_MENU, self.owner_choice)

    def dir_menu(self) -> None:
        g = self.world
        house = self.house
        mudlog(g, LogLevel.COMPLETE, AdminLevel.BUILDER, True, "(LOG) hsedit_dir_menu: house vnum = {:d}",
               raw_or_none(house.vnum))  # fmt: skip
        if house.vnum is None or house.vnum < room_vnum(0) or g.room(house.vnum) is None:
            self.ch.send(
                "WARNING: You cannot set an atium direction before selecting a valid room vnum\r\n(Press Enter)\r\n"
            )
            self.ask_as(_Mode.NO_VNUM, lambda _: self.done())  # Just an 'enter' keypress - don't do anything
            return
        text = ""
        for direction in Direction:
            exit_ = room_get_dir_option(g, house.vnum, direction)
            to = exit_.to_room if exit_ is not None else None
            text += str_format("@g{:d}@D)@g {}: @D(@c{}@D)\r\n", direction.id + 1, _ATRIUM_DIRECTIONS[direction.id],
                               "NO ROOM" if to is None else room_get_name(g, to))  # fmt: skip
        text += "@gQ@D)@g Back to main menu\r\n@gEnter atrium direction : @n"
        self.ask_as(_Mode.DIR_MENU, self.dir_choice)
        self.ch.send(text)

    def type_menu(self) -> None:
        self.clear_screen()
        for t in HouseMode:
            self.ch.send("@g{:>2d}@D)@y {:<20.20} @n", t.id, _HOUSE_TYPES[t.id])
            if t.id % 2:
                self.ch.send("\r\n")
        self.ch.send("\r\nEnter house type : ")
        self.ask_as(_Mode.TYPE, self.set_type)

    def guest_menu(self) -> None:
        g = self.world
        text = ""
        for i in range(MAX_GUESTS):
            guest = self.house.guests[i] if i < len(self.house.guests) else 0
            text += str_format("{}@g{:d}@D)@c {} @D(@gID: @c{:d}@D)@n\r\n", " " if i < 9 else "", i + 1,
                               g.player_name_or(guest, "@D(@yNOT SET@D)@n"), 0 if guest < 1 else guest)  # fmt: skip
        text += (
            "\r\n@gA@D)@g Add a guest\r\n@gD@D)@g Delete a guest\r\n@gC@D)@g Clear guest list\r\n"
            "@gQ@D)@g Back to main menu\r\n@gEnter selection @D(@gA@D/@gD@D/@gC@D/@gQ@D)@n: "
        )
        self.ch.send(text)
        self.ask_as(_Mode.GUEST_MENU, self.guest_choice)

    def flags_menu(self) -> None:
        self.clear_screen()
        for flag in range(HOUSE_NUM_FLAGS):
            self.ch.send("@g{:>2d}@D)@y {:<20.20} @n", flag + 1, HouseFlag.labels()[flag])
            if flag % 2:
                self.ch.send("\r\n")
        self.ch.send("\r\nHouse flags: @g{}@n\r\nEnter house flags, 0 to quit : ",
                     self.house.bitvector.mask_label_list() or "None ")  # fmt: skip
        self.ask_as(_Mode.FLAGS, self.toggle_flag)

    def save(self) -> None:
        """Puts the house into the house control list, and flags its rooms"""
        g = self.world
        house = self.house
        existing = g.house(self.number)
        if existing is not None:
            assign(existing, house)
        elif len(g.houses) < MAX_HOUSES:
            g.houses.append(copy.deepcopy(house))
            g.houses[-1].vnum = self.number
        else:
            self.ch.send("MAX House limit reached - Unable to save this house!")
            mudlog(
                g,
                LogLevel.NORMAL,
                AdminLevel.BUILDER,
                True,
                "HSEDIT: Max houses limit reached - Unable to save OLC data",
            )
        if g.room(house.vnum) is not None:
            set_flag(g.room(house.vnum), RoomFlag.HOUSE, True)
        if g.room(house.atrium) is not None:
            set_flag(g.room(house.atrium), RoomFlag.ATRIUM, True)

    def delete_house(self) -> None:
        g = self.world
        found = g.house(self.house.vnum)
        if found is None:
            mudlog(
                g,
                LogLevel.BRIEF,
                AdminLevel.BUILDER,
                True,
                "SYSERR: hsedit: Invalid house vnum in hedit_delete_house\r\n",
            )
            self.leave()
            return
        room = found.vnum
        if g.room(room) is None:
            mud_log("SYSERR: House {:d} had invalid vnum {:d}!", raw_or_none(self.house.vnum), raw_or_none(room))
        else:
            # quirk: clears room_flag.bfs_mark, meant room_flag.house and room_flag.house_crash: their numbers or-ed as
            # bits, 11 | 12 is 15
            set_flag(g.room(room), RoomFlag.BFS_MARK, False)
        delete_house(found.vnum)
        g.houses.remove(found)
        self.ch.send("House deleted.\r\n")
        save_house_control(g)
        self.leave()

    def confirm_save(self, line: str) -> None:
        g = self.world
        ch = self.ch
        match line[:1]:
            case "y" | "Y":
                self.save()
                mudlog(g, LogLevel.COMPLETE, AdminLevel.BUILDER, True, "OLC: {} edits house {:d}", ch.display_name(),
                       self.number)  # fmt: skip
                if g.config_info.operation.auto_save_olc:
                    save_house_control(g)
                    self.send("House saved to disk.\r\n")
                else:
                    self.send("House saved to memory.\r\n")
                self.leave()
            case "n" | "N":
                self.leave()
            case _:
                ch.send("Invalid choice!\r\n")
                ch.send("Do you wish to save this house internally? : ")

    def main_choice(self, line: str) -> None:
        g = self.world
        ch = self.ch
        house = self.house
        answer = line[:1]
        match answer:
            case "q" | "Q":
                if self.changed:
                    self.ask_as(_Mode.CONFIRM_SAVE, self.confirm_save, "")
                    ch.send("Do you wish to save this house internally? : ")
                else:
                    self.leave()
            case "1":
                self.owner_menu()
            case "2" | "3":
                if not house.vnum or g.room(house.vnum) is None:
                    ch.send("ERROR: Invalid house VNUM\r\n(Press Enter)\r\n")
                    mudlog(g, LogLevel.NORMAL, AdminLevel.GREATER_GOD if answer == "2" else AdminLevel.BUILDER, True,
                           "SYSERR: Invalid house VNUM in hsedit")  # fmt: skip
                elif answer == "2":
                    ch.send("Enter atrium room vnum:")
                    self.ask_as(_Mode.ATRIUM, self.set_atrium)
                else:
                    self.dir_menu()
            case "4":
                self.type_menu()
            case "5":
                ch.send("Set build date to now? (Y/N):")
                self.ask_as(_Mode.BUILD_DATE, self.set_date(_Mode.BUILD_DATE))
            case "6":
                ch.send("Set last payment as now? (Y/N) : ")
                self.ask_as(_Mode.PAYMENT, self.set_date(_Mode.PAYMENT))
            case "7":
                self.guest_menu()
            case "8":
                self.flags_menu()
            case "x" | "X":
                ch.send("Are you sure you want to delete this house? (Y/N) : ")
                self.ask_as(_Mode.CONFIRM_DELETE, self.confirm_delete)
            case _:
                ch.send("Invalid choice!\r\n")
                self.menu()

    def owner_choice(self, line: str) -> None:
        match line[:1]:
            case "1":
                self.ch.send("Enter the name of the owner : ")
                self.ask_as(_Mode.OWNER_NAME, self.set_owner(by_name=True))
            case "2":
                self.ch.send("Enter the user id of the owner : ")
                self.ask_as(_Mode.OWNER_ID, self.set_owner(by_name=False))
            case "Q":  # quirk: not 'q'
                self.menu()
            case _:
                pass

    def set_owner(self, by_name: bool) -> Answer:
        def answer(line: str) -> None:
            g = self.world
            owner = g.player_id(line) if by_name else parse_int(line)
            if (owner < 0) if by_name else g.player_name(owner) is None:
                self.ch.send("There is no such player.\r\n")
                self.owner_menu()
                return
            self.house.owner = owner
            self.done()

        return answer

    def set_atrium(self, line: str) -> None:
        g = self.world
        house = self.house
        number = parse_int(line)
        if number == 0:
            self.menu()
            return
        if g.room(room_vnum(number)) is None:
            self.ch.send("Room VNUM does not exist.\r\nEnter a valid room VNUM for this atrium (0 to exit) : ")
            return
        exit_to: Direction | None = None  # the last direction leading there
        for direction in Direction:
            exit_ = room_get_dir_option(g, house.vnum, direction)
            if exit_ is not None and exit_.to_room == room_vnum(number):
                exit_to = direction
        if exit_to is None:
            self.ch.send("Atrium MUST be an adjoining room.\r\nEnter a valid room VNUM for this atrium (0 to exit) : ")
            return
        house.atrium = room_vnum(number)
        house.exit_num = exit_to.id
        self.done()

    def dir_choice(self, line: str) -> None:
        number = parse_int(line)
        direction = Direction.by_id(number - 1)
        if line[:1] in ("q", "Q") or number == 0:
            self.menu()
            return
        if direction is None:
            self.ch.send("Invalid choice, Please select a direction (1-12, Q to quit) : ")
            return
        exit_ = room_get_dir_option(self.world, self.house.vnum, direction)
        if exit_ is None or exit_.to_room is None:
            self.ch.send("You cannot set the atrium to a room that doesn't exist!\r\n" if exit_ is None
                         else "You cannot set the atrium to nowhere!\r\n")  # fmt: skip
            self.dir_menu()
            return
        self.house.exit_num = direction.id
        self.house.atrium = exit_.to_room
        self.done()

    def set_date(self, mode: _Mode) -> Answer:
        def answer(line: str) -> None:  # quirk: any answer but 'n' counts as a change, though only 'y' makes one
            match line[:1]:
                case "y" | "Y":
                    if mode == _Mode.BUILD_DATE:
                        self.house.built_on = self.world.now()
                    else:
                        self.house.last_payment = self.world.now()
                case "n" | "N":
                    self.ch.send("Build Date not changed\r\n" if mode == _Mode.BUILD_DATE
                                 else "Last Payment Date not changed\r\n")  # fmt: skip
                    self.menu()
                    return
                case _:
                    pass
            self.done()

        return answer

    def confirm_delete(self, line: str) -> None:
        match line[:1]:
            case "y" | "Y":
                self.delete_house()
            case "n" | "N":
                self.ch.send("House not deleted!\r\n")
                self.menu()
            case _:
                self.done()

    def guest_choice(self, line: str) -> None:
        ch = self.ch
        house = self.house
        match line[:1]:
            case "a" | "A":
                if len(house.guests) >= MAX_GUESTS:
                    ch.send("Guest List Full! - delete some before adding more\r\nEnter selection (A/D/C/Q) : ")
                else:
                    ch.send("Name of guest to add: ")
                    self.ask_as(_Mode.GUEST_ADD, self.change_guest(adding=True))
            case "d" | "D":
                if not house.guests:
                    ch.send(
                        "Guest List Empty! - add a guest before trying to delete one\r\nEnter selection (A/D/C/Q) : "
                    )
                else:
                    ch.send("Name of guest to delete : ")
                    self.ask_as(_Mode.GUEST_DELETE, self.change_guest(adding=False))
            case "c" | "C":
                ch.send("Clear guest list? (Y/N) : ")
                self.ask_as(_Mode.GUEST_CLEAR, self.clear_guests)
            case "q" | "Q":
                self.menu()
            case _:
                ch.send("Invalid choice!\r\n\r\n")
                self.guest_menu()

    def change_guest(self, adding: bool) -> Answer:
        def answer(line: str) -> None:
            ch = self.ch
            house = self.house
            guest_id = self.world.player_id(line)
            listed = guest_id in house.guests
            if guest_id < 0:
                ch.send("No such player.\r\n")
            elif guest_id == ch.idnum:
                ch.send("House owner should not be in the guest list!\r\n")
            elif adding and listed:
                ch.send("That player is already in the guest list!.\r\n")
            elif adding:
                house.guests.append(guest_id)
                ch.send("Guest added.\r\n")
            elif not listed:
                ch.send("That player isn't in the guest list!\r\n")
            else:
                house.guests.remove(guest_id)
                ch.send("Guest deleted.\r\n")
                self.changed = True
            self.guest_menu()

        return answer

    def clear_guests(self, line: str) -> None:
        match line[:1]:
            case "n" | "N":
                self.ch.send("Invalid choice!")  # quirk: that's no answer
            case "y" | "Y":
                self.house.guests.clear()
                self.ch.send("Guest List Cleared!")
                self.changed = True
                self.guest_menu()
                self.done()  # quirk: and the main menu after it
            case _:
                self.ch.send("Invalid choice!\r\nClear Guest List? (Y/N) : ")

    def set_type(self, line: str) -> None:
        mode = HouseMode.by_id(parse_int(line))
        if mode is None:
            self.ch.send("Invalid choice!")
            self.type_menu()
            return
        self.house.mode = mode
        self.done()

    def toggle_flag(self, line: str) -> None:
        number = parse_int(line)
        if number < 0 or number > HOUSE_NUM_FLAGS:
            self.ch.send("That's not a valid choice!\r\n")
            self.flags_menu()
            return
        if number != 0:
            self.house.bitvector = self.house.bitvector.toggled_bit(number - 1)  # 1 to HOUSE_NUM_FLAGS
            self.flags_menu()
            return
        self.done()


def start_house_editor(d: descriptor_data, editor: HouseEditor, number: int) -> None:
    """The end of do_oasis_hsedit(): the house (or a new one) copied into the editor, and its menu."""
    g = d.world
    ch = nn(d.character)
    editor.number = room_vnum(number)
    existing = g.house(editor.number)
    if existing is not None:
        editor.house = copy.deepcopy(existing)
    elif len(g.houses) >= MAX_HOUSES:
        # quirk: the session is left behind, though the builder isn't editing
        ch.send("MAX houses limit reached ({:d}) - Unable to create more.\r\n", MAX_HOUSES)
        mudlog(g, LogLevel.NORMAL, AdminLevel.BUILDER, True, "HSEDIT: MAX houses limit reached ({:d})\r\n", MAX_HOUSES)
        return
    else:
        editor.house = house_control_rec(vnum=editor.number, exit_num=-1, built_on=g.now(), mode=HouseMode.PRIVATE)
    editor.menu()
    editor.open(ConnectionState.HSEDIT)
    mudlog(g, LogLevel.COMPLETE, AdminLevel.BUILDER, True,
           "OLC: (hsedit) {} starts editing zone {:d} allowed zone {:d}", ch.display_name(), nn(editor.zone).number,
           raw_or_none(ch.olc_zone))  # fmt: skip

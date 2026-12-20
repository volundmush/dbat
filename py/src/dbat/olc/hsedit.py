"""The house editor, as libs/dbat/src/olc/hsedit.cpp (Jamdog's House OLC): the house in one room, as the house
control list has it, or new."""

from __future__ import annotations

import copy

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
from dbat.entities.location import NOWHERE
from dbat.name_table import NameTable
from dbat.olc.editor import Answer, Editor
from dbat.olc.fields import Field, FieldKind, fields
from dbat.storage import history
from dbat.storage.etc import save_house_control
from dbat.storage.houses import delete_house
from dbat.structs import GameWorld, House, room_vnum
from dbat.util.asserts import nn
from dbat.util.log import mud_log, mudlog
from dbat.util.stringutils import asctime_text, parse_int, upper_first
from dbat.value_semantics import assign
from dbat.vnum import raw_or_none
lazy from dbat.net.session import GameSession

__all__ = ["HouseEditor", "start_house_editor"]

_HOUSE_TYPES = NameTable(("PLAYER_OWNED", "IMM_OWNED", "CLAN_OWNED", "UNOWNED"))

# The atrium directions' menu lines, in the order of the directions
_ATRIUM_DIRECTIONS = ("North  ", "East   ", "South  ", "West   ", "Up     ", "Down   ", "NorthW ", "NorthE ", "SouthE ",
                      "SouthW ", "Inside ", "Outside")  # fmt: skip


fields(
    House,
    Field("owner", FieldKind.NUMBER, "Owner"),
    Field("atrium", FieldKind.VNUM, "Atrium"),
    Field("exit_num", FieldKind.CHOICE, "Direction", choices=Direction),
    Field("mode", FieldKind.CHOICE, "House Type", choices=HouseMode),
    Field("built_on", FieldKind.NUMBER, "Built on"),
    Field("last_payment", FieldKind.NUMBER, "Payment"),
    Field("guests", FieldKind.LIST, "Guests"),
    Field("bitvector", FieldKind.FLAGS, "Flags", choices=HouseFlag),
)


def _list_guests(g: GameWorld, house: House) -> str:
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
        names += f"{upper_first(name)} "
    return names if printed else "all dead"


def _menu_date(when: int, never: str) -> str:
    """A date as the menu shows it: the day, without the time"""
    return asctime_text(when)[:10] if when else never


class HouseEditor(Editor):
    """The house editor: the house in one room, as the house control list has it, or new"""

    def __init__(self, d: GameSession) -> None:
        super().__init__(d)
        self.zone: Zone | None = None  # the zone the house's room is in
        self.number = room_vnum(0)  # the house's room, set before the editor opens
        self.house = House()  # the house as it's being edited
        self.changed = False

    def log_leave(self) -> None:
        self.log_stops_editing(self.zone.number if self.zone is not None else None)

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
            f"@D--@g House number : @D[@c{self.number}@D]     @gHouse zone: @D[@c{nn(self.zone).number}@D]\r\n"
            f"@g1@D)@g Owner       : @c{house.owner} -- {g.player_name_or(house.owner, '(NOBODY)')}\r\n"
            f"@g2@D)@g Atrium      : @c{raw_or_none(house.atrium.vnum)}\r\n"
            "@g3@D)@g Direction   : "
            f"@c{Direction.label_of(house.exit_num) if 0 <= house.exit_num <= 11 else 'NONE'}\r\n"
            f"@g4@D)@g House Type  : @c{_HOUSE_TYPES[house.mode.id]}\r\n"
            f"@g5@D)@g Built on    : @c{_menu_date(house.built_on, 'Unknown')}\r\n"
            f"@g6@D)@g Payment     : @c{_menu_date(house.last_payment, 'None')}\r\n"
            f"@g7@D)@g Guests      : @c{_list_guests(g, house)}\r\n"
            f"@g8@D)@g Flags       : @c{house.bitvector.mask_label_list() or 'None '}\r\n"
            "@gX@D)@g Delete this house\r\n@gQ@D)@g Quit\r\n@gEnter choice : @n"
        )
        self.ask(self.main_choice)

    def owner_menu(self) -> None:
        g = self.world
        self.ch.send(
            f"@g1@D)@g Owner Name : @c{g.player_name_or(self.house.owner, '')}@n\r\n@g2@D)@g Owner ID   : "
            f"@c{self.house.owner}\r\n@gQ@D)@g Back to main menu\r\n"
            "@gEnter choice : @n"
        )  # no owner: "(null)", once
        self.ask(self.owner_choice)

    def dir_menu(self) -> None:
        g = self.world
        house = self.house
        mudlog(
            g,
            LogLevel.COMPLETE,
            AdminLevel.BUILDER,
            True,
            f"(LOG) hsedit_dir_menu: house vnum = {raw_or_none(house.vnum)}",
        )
        if g.room(house.vnum) is None:  # (none, or no such room)
            self.ch.send(
                "WARNING: You cannot set an atium direction before selecting a valid room vnum\r\n(Press Enter)\r\n"
            )
            self.ask(lambda _: self.done())  # Just an 'enter' keypress - don't do anything
            return
        text = ""
        for direction in Direction:
            exit_ = g.at(house.vnum).exit(direction)
            to = exit_.to_room if exit_ is not None else NOWHERE
            text += (
                f"@g{direction.id + 1}@D)@g {_ATRIUM_DIRECTIONS[direction.id]}: "
                f"@D(@c{'NO ROOM' if not to else to.name}@D)\r\n"
            )
        text += "@gQ@D)@g Back to main menu\r\n@gEnter atrium direction : @n"
        self.ask(self.dir_choice)
        self.ch.send(text)

    def type_menu(self) -> None:
        self.clear_screen()
        for t in HouseMode:
            self.ch.send(f"@g{t.id:>2}@D)@y {_HOUSE_TYPES[t.id]:<20.20} @n")
            if t.id % 2:
                self.ch.send("\r\n")
        self.ch.send("\r\nEnter house type : ")
        self.ask(self.set_type)

    def guest_menu(self) -> None:
        g = self.world
        text = ""
        for i in range(MAX_GUESTS):
            guest = self.house.guests[i] if i < len(self.house.guests) else 0
            text += (
                f"{' ' if i < 9 else ''}@g{i + 1}@D)@c {g.player_name_or(guest, '@D(@yNOT SET@D)@n')} @D(@gID: "
                f"@c{0 if guest < 1 else guest}@D)@n\r\n"
            )
        text += (
            "\r\n@gA@D)@g Add a guest\r\n@gD@D)@g Delete a guest\r\n@gC@D)@g Clear guest list\r\n"
            "@gQ@D)@g Back to main menu\r\n@gEnter selection @D(@gA@D/@gD@D/@gC@D/@gQ@D)@n: "
        )
        self.ch.send(text)
        self.ask(self.guest_choice)

    def flags_menu(self) -> None:
        self.clear_screen()
        for flag in range(HOUSE_NUM_FLAGS):
            self.ch.send(f"@g{flag + 1:>2}@D)@y {HouseFlag.labels()[flag]:<20.20} @n")
            if flag % 2:
                self.ch.send("\r\n")
        self.ch.send(
            f"\r\nHouse flags: @g{self.house.bitvector.mask_label_list() or 'None '}@n\r\nEnter house flags, 0 to quit "
            ": "
        )
        self.ask(self.toggle_flag)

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
        if house.atrium.room is not None:
            set_flag(house.atrium.room, RoomFlag.ATRIUM, True)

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
            mud_log(f"SYSERR: House {raw_or_none(self.house.vnum)} had invalid vnum {raw_or_none(room)}!")
        else:
            set_flag(g.room(room), RoomFlag.HOUSE, False)
            set_flag(g.room(room), RoomFlag.HOUSE_CRASH, False)
        before = history.snapshot(g, "house", raw_or_none(found.vnum))
        delete_house(g, found.vnum)
        g.houses.remove(found)
        history.record(g, self.who(), "house", raw_or_none(found.vnum), before)
        self.ch.send("House deleted.\r\n")
        save_house_control(g)
        self.leave()

    def confirm_save(self, line: str) -> None:
        g = self.world
        ch = self.ch
        match line[:1]:
            case "y" | "Y":
                before = history.snapshot(g, "house", self.number.value)
                self.save()
                history.record(g, self.who(), "house", self.number.value, before)
                mudlog(
                    g,
                    LogLevel.COMPLETE,
                    AdminLevel.BUILDER,
                    True,
                    f"OLC: {ch.display_name()} edits house {self.number}",
                )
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
                    self.ask(self.confirm_save, "")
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
                    self.ask(self.set_atrium)
                else:
                    self.dir_menu()
            case "4":
                self.type_menu()
            case "5":
                ch.send("Set build date to now? (Y/N):")
                self.ask(self.set_date(building=True))
            case "6":
                ch.send("Set last payment as now? (Y/N) : ")
                self.ask(self.set_date(building=False))
            case "7":
                self.guest_menu()
            case "8":
                self.flags_menu()
            case "x" | "X":
                ch.send("Are you sure you want to delete this house? (Y/N) : ")
                self.ask(self.confirm_delete)
            case _:
                ch.send("Invalid choice!\r\n")
                self.menu()

    def owner_choice(self, line: str) -> None:
        match line[:1]:
            case "1":
                self.ch.send("Enter the name of the owner : ")
                self.ask(self.set_owner(by_name=True))
            case "2":
                self.ch.send("Enter the user id of the owner : ")
                self.ask(self.set_owner(by_name=False))
            case "Q" | "q":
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
        word = line.strip()
        if word in ("", "0"):
            self.menu()
            return
        there = g.find_location(word)
        if there is None:
            self.ch.send("Room VNUM does not exist.\r\nEnter a valid room VNUM for this atrium (0 to exit) : ")
            return
        exit_to: Direction | None = None  # the last direction leading there
        for direction in Direction:
            exit_ = g.at(house.vnum).exit(direction)
            if exit_ is not None and exit_.to_room == there:
                exit_to = direction
        if exit_to is None:
            self.ch.send("Atrium MUST be an adjoining room.\r\nEnter a valid room VNUM for this atrium (0 to exit) : ")
            return
        house.atrium = there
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
        exit_ = self.world.at(self.house.vnum).exit(direction)
        if exit_ is None or not exit_.to_room:
            self.ch.send("You cannot set the atrium to a room that doesn't exist!\r\n" if exit_ is None
                         else "You cannot set the atrium to nowhere!\r\n")  # fmt: skip
            self.dir_menu()
            return
        self.house.exit_num = direction.id
        self.house.atrium = exit_.to_room
        self.done()

    def set_date(self, building: bool) -> Answer:
        def answer(line: str) -> None:
            match line[:1]:
                case "y" | "Y":
                    if building:
                        self.house.built_on = self.world.now()
                    else:
                        self.house.last_payment = self.world.now()
                    self.done()
                case "n" | "N":
                    self.ch.send("Build Date not changed\r\n" if building else "Last Payment Date not changed\r\n")
                    self.menu()
                case _:
                    self.ch.send("Set build date to now? (Y/N):" if building else "Set last payment as now? (Y/N) : ")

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
                    self.ask(self.change_guest(adding=True))
            case "d" | "D":
                if not house.guests:
                    ch.send(
                        "Guest List Empty! - add a guest before trying to delete one\r\nEnter selection (A/D/C/Q) : "
                    )
                else:
                    ch.send("Name of guest to delete : ")
                    self.ask(self.change_guest(adding=False))
            case "c" | "C":
                ch.send("Clear guest list? (Y/N) : ")
                self.ask(self.clear_guests)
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
                self.guest_menu()
            case "y" | "Y":
                self.house.guests.clear()
                self.ch.send("Guest List Cleared!")
                self.changed = True
                self.guest_menu()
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


def start_house_editor(d: GameSession, editor: HouseEditor, number: int) -> None:
    """The end of do_oasis_hsedit(): the house (or a new one) copied into the editor, and its menu."""
    g = d.world
    ch = nn(d.character)
    editor.number = room_vnum(number)
    existing = g.house(editor.number)
    if existing is not None:
        editor.house = copy.deepcopy(existing)
    elif len(g.houses) >= MAX_HOUSES:
        d.olc = None  # (never opened)
        ch.send(f"MAX houses limit reached ({MAX_HOUSES}) - Unable to create more.\r\n")
        mudlog(g, LogLevel.NORMAL, AdminLevel.BUILDER, True, f"HSEDIT: MAX houses limit reached ({MAX_HOUSES})\r\n")
        return
    else:
        editor.house = House(vnum=editor.number, atrium=g.at(0), exit_num=-1, built_on=g.now(), mode=HouseMode.PRIVATE)
    editor.menu()
    editor.open(ConnectionState.HSEDIT)
    mudlog(
        g,
        LogLevel.COMPLETE,
        AdminLevel.BUILDER,
        True,
        f"OLC: (hsedit) {ch.display_name()} starts editing zone {nn(editor.zone).number} allowed zone "
        f"{raw_or_none(ch.olc_zone)}",
    )

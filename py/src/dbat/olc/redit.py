"""OasisOLC, rooms, as libs/dbat/src/olc/redit.cpp: the room editor, a copy of one room, its exits, extra descriptions
and triggers, put into the world on saving. A mortal remodeling a room with a droid has the name, the description and
the extra descriptions. (Original author: Levork; Harvey Gilpin, George Greer.)"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dbat.consts import (
    AdminLevel,
    ConnectionState,
    ContextHelp,
    Direction,
    ExitFlag,
    LogLevel,
    RoomFlag,
    ScriptType,
    Sector,
    act_to,
)
from dbat.entities import Room, Zone
from dbat.entities.flags import toggle_flag
from dbat.net.messages import act, act_target
from dbat.net.output import write_to_output
from dbat.olc.editor import Editor
from dbat.olc.extra_desc import ExtraDescs, extra_desc_style
from dbat.olc.fields import Field, FieldKind, fields
from dbat.olc.genolc import text_or_undefined
from dbat.olc.genwld import add_room, copy_room_value, delete_room
from dbat.olc.improved_edit import send_editor_help
from dbat.olc.limits import MAX_EXIT_DESC, MAX_ROOM_DESC, MAX_ROOM_NAME
from dbat.olc.oasis import clear_screen
from dbat.olc.script_editor import ScriptList
from dbat.olc.session import log_stops_editing, yes_or_no
from dbat.olc.text_editor import TextSlot, smash_tilde
from dbat.olc.widgets import ChoiceMenu, FlagMenu
from dbat.skills import Skill
from dbat.storage.world import save_rooms
from dbat.structs import (
    descriptor_data,
    extra_descr_data,
    obj_vnum,
    room_direction_data,
    room_vnum,
    trig_vnum,
)
from dbat.systems.maputils import update_space
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mudlog
from dbat.util.stringutils import parse_int, search_replace
from dbat.vnum import raw_or_none, vnum_or_none
lazy from dbat.commands.wizard.comm import CmdWiznet

__all__ = ["REMODEL_DROID", "RoomEditor", "redit_save_internally", "start_room_editor"]

REMODEL_DROID = obj_vnum(19094)  # the R.A.D. a mortal remodels a room with


@dataclass(frozen=True, slots=True)
class _exit_choice:
    """An exit of the main menu: the key choosing it, and how the menu names it"""

    key: str
    dir: Direction
    label: str


# In the menu's two columns: the first six on the left, the others beside them
_EXITS = (
    _exit_choice("5", Direction.NORTH, "north"),
    _exit_choice("6", Direction.EAST, "east"),
    _exit_choice("7", Direction.SOUTH, "south"),
    _exit_choice("8", Direction.WEST, "west"),
    _exit_choice("9", Direction.UP, "up"),
    _exit_choice("a", Direction.DOWN, "down"),
    _exit_choice("b", Direction.NORTHWEST, "northwest"),
    _exit_choice("c", Direction.NORTHEAST, "northeast"),
    _exit_choice("d", Direction.SOUTHEAST, "southeast"),
    _exit_choice("e", Direction.SOUTHWEST, "southwest"),
    _exit_choice("f", Direction.INSIDE, "in"),
    _exit_choice("g", Direction.OUTSIDE, "out"),
)


def _set_int(name: str) -> Callable[[room_direction_data, int], None]:
    """Stores a number into one of an exit's int fields, any negative one as -1"""
    return lambda e, n: setattr(e, name, max(n, -1))


def _set_room(name: str) -> Callable[[room_direction_data, int], None]:
    return lambda e, n: setattr(e, name, None if n < 0 else room_vnum(n))


def _set_key(e: room_direction_data, n: int) -> None:
    e.key = None if n < 0 else obj_vnum(n)


@dataclass(frozen=True, slots=True)
class _exit_field:
    """A number of the exit menu's, any negative one meaning none"""

    key: str
    prompt: str
    set: Callable[[room_direction_data, int], None]
    context: ContextHelp | None  # its help, if it has one


_EXIT_FIELDS = (
    _exit_field("4", "Enter key number : ", _set_key, ContextHelp.REDIT_EXIT_KEY),
    _exit_field("7", "Enter lock DC number : ", _set_int("dclock"), None),
    _exit_field("8", "Enter door search DC number : ", _set_int("dchide"), None),
    _exit_field("a", "Enter DC for skill required to pass through exit : ", _set_int("dcmove"), None),
    _exit_field("b", "Enter the SAVE TYPE for failed skill checks : ", _set_int("failsavetype"), None),
    _exit_field("c", "Enter the DC to beat for SAVE from failed skill checks : ", _set_int("dcfailsave"), None),
    _exit_field("d", "Enter the room to send play to for minor save failure : ", _set_room("failroom"), None),
    _exit_field("e", "Enter the room to send play to for major save failure : ", _set_room("totalfailroom"), None),
)

# The main menu's choices only builders have: a mortal remodeling with a droid has the others
_BUILDERS_ONLY = "3456789abcdefgwxsz"


def _show_extra_desc(d: descriptor_data, desc: extra_descr_data, has_next: bool) -> None:
    clear_screen(d)
    shown = (desc.keyword or "<NONE>", desc.description or "<NONE>")
    write_to_output(
        d, str_format("@g1@n) Keyword: @y{}\r\n@g2@n) Description:\r\n@y{}\r\n@g3@n) Goto next description: ", *shown)
    )
    write_to_output(d, "Set.\r\n" if has_next else "Not Set.\r\n")
    write_to_output(d, "Enter choice (0 to quit) : ")


_EXTRA_DESCS = extra_desc_style(
    show=_show_extra_desc,
    keyword_prompt="Enter keywords, separated by spaces : ",
    description_prompt="Enter extra description:\r\n\r\n",
    says_unfinished=True,
    others_leave=True,
    contexts=(
        ContextHelp.REDIT_EXTRADESC_MENU,
        ContextHelp.REDIT_EXTRADESC_KEY,
        ContextHelp.REDIT_EXTRADESC_DESCRIPTION,
    ),
)


fields(
    Room,
    Field("name", FieldKind.TEXT, "Name", ContextHelp.REDIT_NAME, limit=MAX_ROOM_NAME),
    Field("description", FieldKind.TEXT_BLOCK, "Description", ContextHelp.REDIT_DESC, limit=MAX_ROOM_DESC),
    Field("room_flags", FieldKind.FLAGS, "Room flags", ContextHelp.REDIT_FLAGS, choices=RoomFlag),
    Field("sector_type", FieldKind.CHOICE, "Sector type", ContextHelp.REDIT_SECTOR, choices=Sector),
    Field("exits", FieldKind.LIST, "Exits", ContextHelp.REDIT_EXIT_MENU),
    Field("ex_description", FieldKind.LIST, "Extra descriptions", ContextHelp.REDIT_EXTRADESC_MENU),
    Field("proto_script", FieldKind.LIST, "Script", ContextHelp.SCRIPT_MAIN_MENU),
)
fields(
    room_direction_data,
    Field("to_room", FieldKind.VNUM, "Exit to", ContextHelp.REDIT_EXIT_NUMBER),
    Field(
        "general_description",
        FieldKind.TEXT_BLOCK,
        "Description",
        ContextHelp.REDIT_EXIT_DESCRIPTION,
        limit=MAX_EXIT_DESC,
    ),
    Field("keyword", FieldKind.TEXT, "Door name", ContextHelp.REDIT_EXIT_KEYWORD),
    Field("key", FieldKind.VNUM, "Key", ContextHelp.REDIT_EXIT_KEY),
    Field("exit_info", FieldKind.FLAGS, "Door flags", ContextHelp.REDIT_EXIT_DOORFLAGS, choices=ExitFlag),
    Field("dclock", FieldKind.NUMBER, "DC Lock", low=-1),
    Field("dchide", FieldKind.NUMBER, "DC Hide", low=-1),
    Field("dcskill", FieldKind.CHOICE, "DC Skill", choices=Skill),
    Field("dcmove", FieldKind.NUMBER, "DC Move", low=-1),
    Field("failsavetype", FieldKind.NUMBER, "Skill Fail Save Type", low=-1),
    Field("dcfailsave", FieldKind.NUMBER, "DC Skill Save", low=-1),
    Field("failroom", FieldKind.VNUM, "Minor Fail Dest. Room"),
    Field("totalfailroom", FieldKind.VNUM, "Major Fail Dest. Room"),
)


class RoomEditor(Editor):
    """The room editor: a copy of one room, its exits, extra descriptions and triggers, put into the world on saving"""

    def __init__(self, d: descriptor_data) -> None:
        super().__init__(d)
        self.vnum = room_vnum(0)
        self.zone: Zone | None = None
        self.room = Room(d.world)
        self.changed = False
        self.exit_dir = Direction.NORTH  # the exit being edited
        self.extra_descs = ExtraDescs(self, _EXTRA_DESCS)
        self.script = ScriptList(self, ScriptType.ROOM)
        self.flags = FlagMenu(
            self, RoomFlag.labels(), RoomFlag.count(), 2,
            footer=lambda: str_format("\r\nRoom flags: @c{}@n\r\nEnter room flags, 0 to quit : ",
                                      (self.room.room_flags.label_list() or "None ")),
            toggle=self.toggle_room_flag, then=self.done, invalid="That is not a valid choice!\r\n",
            help=ContextHelp.REDIT_FLAGS,
        )  # fmt: skip
        self.sector = ChoiceMenu(
            self, Sector.labels(), len(Sector), 3, "\r\nEnter sector type : ", choose=self.set_sector,
            then=self.done, invalid="Invalid choice!", help=ContextHelp.REDIT_SECTOR,
        )  # fmt: skip
        self.exit_flags = FlagMenu(
            self, ExitFlag.labels(), ExitFlag.count(), 2,
            footer=lambda: str_format("\r\nExit flags: @c{}@n\r\nEnter exit flags, 0 to quit : ",
                                      (self.exit().exit_info.mask_label_list() or "None ")),
            toggle=self.toggle_exit_flag, then=self.exit_menu, invalid="That's not a valid choice!\r\n",
            help=ContextHelp.REDIT_EXIT_DOORFLAGS,
        )  # fmt: skip

    def mortal(self) -> bool:
        """A mortal remodeling with a droid, rather than a builder"""
        return self.ch.admlevel < AdminLevel.IMMORTAL

    def log_leave(self) -> None:
        log_stops_editing(self.d, nn(self.zone).number)

    def done(self) -> None:
        """Something was changed: back to the main menu"""
        self.changed = True
        self.menu()

    def exit(self) -> room_direction_data:
        return nn(self.room.exit(self.exit_dir))

    def menu(self) -> None:
        self.clear_screen()
        room = self.room
        zone = nn(self.zone)
        if self.mortal():
            self.send(
                "-- Room number : [@c{:d}@n]    Room zone: [@c{:d}@n]\r\n"
                "@g1@n) Location Designation (Room Name)        : @y{}\r\n"
                "@g2@n) Remodeling Routine (Room Description)   :\r\n@y{}"
                "@gH@n) Extra descriptions menu\r\n@gQ@n) Quit\r\nEnter choice : ",
                self.vnum, zone.number, room.name, room.description,
            )  # fmt: skip
        else:
            half = len(_EXITS) // 2
            exits = ""

            def to(e: _exit_choice) -> room_vnum | None:
                ex = room.exit(e.dir)
                return ex.to_room if ex is not None else None

            for left, right in zip(_EXITS[:half], _EXITS[half:], strict=True):
                exits += str_format("@g{}@n) Exit {:<6} : [@c{:>6d}@n],  @g{}@n) Exit {:<9} : [@c{:>6d}@n]\r\n",
                                    left.key.upper(), left.label, raw_or_none(to(left)), right.key.upper(),
                                    right.label, raw_or_none(to(right)))  # fmt: skip
            self.send(
                "-- Room number : [@c{:d}@n]  \tRoom zone: [@c{:d}@n]\r\n"
                "@g1@n) Name        : @y{}\r\n"
                "@g2@n) Description :\r\n@y{}"
                "@g3@n) Room flags  : @c{}\r\n"
                "@g4@n) Sector type : @c{}\r\n"
                "{}@gH@n) Extra descriptions menu\r\n@gW@n) Copy Room\r\n@gX@n) Delete Room\r\n"
                "@gS@n) Script      : @c{}\r\n@gZ@n) Wiznet      :\r\n@gQ@n) Quit\r\nEnter choice : ",
                self.vnum, zone.number, room.name, room.description, (room.room_flags.label_list() or "None "),
                room.sector_type.label, exits, "Set." if self.script.triggers else "Not Set.",
            )  # fmt: skip
        self.ask(self.main_choice, help=ContextHelp.REDIT_MAIN_MENU)

    def exit_menu(self) -> None:
        """The exit being edited: made, if there wasn't one"""
        if self.room.exit(self.exit_dir) is None:
            self.room.set_exit(self.exit_dir, room_direction_data())
        e = self.exit()
        self.clear_screen()
        self.send(
            "@g1@n) Exit to     \t\t: @c{:d}\r\n"
            "@g2@n) Description \t\t:-\r\n@y{}\r\n"
            "@g3@n) Door name   \t\t: @y{}\r\n"
            "@g4@n) Key         \t\t: @c{:d}\r\n"
            "@g5@n) Door flags  \t\t: @c{}\r\n"
            "@g6@n) Purge exit.\r\n"
            "@g7@n) DC Lock\t\t: @c{:d}\r\n"
            "@g8@n) DC Hide     \t\t: @c{:d}\r\n"
            "@g9@n) DC Skill\t\t: @c{}\r\n"
            "@gA@n) DC Move\t\t: @c{:d}\r\n"
            "@gB@n) Skill Fail Save Type\t\t: @c{:d}\r\n"
            "@gC@n) DC Skill Save\t\t: @c{:d}\r\n"
            "@gD@n) Minor Fail Dest. Room\t: @c{:d}\r\n"
            "@gE@n) Major Fail Dest. Room\t: @c{:d}@n\r\n"
            "Enter choice, 0 to quit : ",
            raw_or_none(e.to_room), e.general_description or "<NONE>", e.keyword or "<NONE>", raw_or_none(e.key),
            (e.exit_info.mask_label_list() or "None "), e.dclock, e.dchide, e.dcskill.label if e.dcskill else "<NONE>",
            e.dcmove, e.failsavetype, e.dcfailsave, raw_or_none(e.failroom), raw_or_none(e.totalfailroom),
        )  # fmt: skip
        self.ask(self.exit_choice, help=ContextHelp.REDIT_EXIT_MENU)

    def toggle_room_flag(self, n: int) -> None:
        flag = RoomFlag.from_bit(n - 1)
        if flag is not None:
            toggle_flag(self.room, flag)

    def set_sector(self, n: int) -> bool:
        sector = Sector.by_id(n)
        if sector is None:
            return False
        self.room.sector_type = sector
        return True

    def toggle_exit_flag(self, n: int) -> None:
        self.exit().exit_info = self.exit().exit_info.toggled_bit(n - 1)  # 1 to ExitFlag.count()

    def save_answer(self, line: str) -> None:
        g = self.world
        save = yes_or_no(line)
        if save is None:
            self.send("Invalid choice!\r\nDo you wish to save your changes ? : ")
            return
        ch = self.ch
        if not save:
            self.leave()
            if ch.admlevel < AdminLevel.IMMORTAL:
                self.send("@GYou close the droids interface and put it back among the rest of your things.@n\r\n")
                act("@g$n@G stops typing information into the droid in $s hands and closes it back up.@n\r\n", True,
                    ch, None, None, act_target(act_to.room))  # fmt: skip
                ch.inventory.add(g.read_object(REMODEL_DROID))
            return

        redit_save_internally(self.room, self.vnum, nn(self.zone), self.script.triggers)
        mudlog(g, LogLevel.COMPLETE, max(AdminLevel.BUILDER, ch.invis_level), True, "OLC: {} edits room {:d}.",
               ch.display_name(), self.vnum)  # fmt: skip
        if g.config_info.operation.auto_save_olc:
            save_rooms(g, g.zone_holding(self.vnum.value))
            update_space(g)
            if self.mortal():
                self.send("@GThe remodeling droid quickly launches about with remodeling the room to your "
                          "specifications. It seems to finish in no time at all...@n\r\n")  # fmt: skip
                act("@GThe remodeling droid quickly launches about with remodeling the room as to @g$n's@G "
                    "specifications. It seems to finish in no time at all...@n", True, ch, None, None,
                    act_target(act_to.room))  # fmt: skip
            else:
                self.send("Room saved to disk.\r\n")
        else:
            self.send("Room saved to memory.\r\n")
        self.leave()

    def main_choice(self, line: str) -> None:
        key = line[:1].lower()
        if key and self.mortal() and key in _BUILDERS_ONLY:
            self.send("That options isn't available to non-builders.\r\n")
            return
        e = next((e for e in _EXITS if e.key == key), None)
        if key and e is not None:
            self.exit_dir = e.dir
            self.exit_menu()
            return
        match key:
            case "q":
                if self.changed:
                    self.ask(
                        self.save_answer, "Do you wish to save your changes? : ", ContextHelp.REDIT_CONFIRM_SAVESTRING
                    )
                else:
                    self.leave()
            case "1":
                self.ask(self.set_name, "Enter Location Name:\r\n" if self.mortal() else "Enter Room Name:-\r\n] ",
                         ContextHelp.REDIT_NAME)  # fmt: skip
            case "2":
                self.clear_screen()
                send_editor_help(self.d)
                self.send("Set Remodel Parameters (Enter Room Description):-\r\n] " if self.mortal()
                          else "Enter room description:\r\n\r\n")  # fmt: skip
                if self.room.description:
                    self.send(self.room.description)
                self.edit_text(TextSlot(self.room, "description"), MAX_ROOM_DESC, lambda _: self.menu(),
                               ContextHelp.REDIT_DESC)  # fmt: skip
                self.changed = True
            case "3":
                self.flags.show()
            case "4":
                self.sector.show()
            case "h":
                self.extra_descs.open(self.room.ex_description, then=self.done)
            case "w":
                self.send("Disabled for the time being!")
            case "x":
                self.ask(self.confirm_delete, "Are you sure you want to delete this room? ")
            case "s":
                self.script.open(then=self.done)
            case "z":
                message = search_replace(line, "z ", "")  # quirk: every "z " in it, and not "Z "
                CmdWiznet.run(self.ch, message)
            case _:
                self.send("Invalid choice!")
                self.menu()

    def set_name(self, line: str) -> None:
        self.room.name = text_or_undefined(smash_tilde(line)[:MAX_ROOM_NAME])
        self.done()

    def confirm_delete(self, line: str) -> None:
        sure = yes_or_no(line)
        if sure is True:
            self.send(
                "Room deleted.\r\n" if delete_room(self.world, self.room.number) else "Couldn't delete the room!\r\n"
            )
            self.leave()
        elif sure is False:
            self.menu()
        else:
            self.send("Please answer 'Y' or 'N': ")
            self.done()  # quirk: and the main menu, as though something had changed

    def exit_choice(self, line: str) -> None:
        key = line[:1].lower()
        f = next((f for f in _EXIT_FIELDS if f.key == key), None)
        if key and f is not None:
            self.ask(lambda typed: self.set_exit_number(f, typed), f.prompt, f.context)
            return
        match key:
            case "0":
                self.done()
            case "1":
                self.ask(self.set_exit_to, "Exit to room number : ", ContextHelp.REDIT_EXIT_NUMBER)
            case "2":
                send_editor_help(self.d)
                self.send("Enter exit description:\r\n\r\n")
                if self.exit().general_description:
                    self.send(self.exit().general_description)
                self.edit_text(TextSlot(self.exit(), "general_description"), MAX_EXIT_DESC, lambda _: self.exit_menu(),
                               ContextHelp.REDIT_EXIT_DESCRIPTION)  # fmt: skip
            case "3":
                self.ask(self.set_exit_keyword, "Enter keywords : ", ContextHelp.REDIT_EXIT_KEYWORD)
            case "5":
                self.exit_flags.show()
            case "6":
                self.room.set_exit(self.exit_dir, None)
                self.done()
            case "9":
                self.ask(self.set_exit_skill, "Enter skill to be checked to pass through exit : ")
            case _:
                self.send("Try again : ")

    def set_exit_to(self, line: str) -> None:
        number = parse_int(line)
        if number != -1 and self.world.room(room_vnum(number)) is None:
            self.send("That room does not exist, try again : ")
            return
        self.exit().to_room = vnum_or_none(room_vnum, number)
        self.exit_menu()

    def set_exit_keyword(self, line: str) -> None:
        self.exit().keyword = text_or_undefined(line)
        self.exit_menu()

    def set_exit_number(self, f: _exit_field, line: str) -> None:
        f.set(self.exit(), parse_int(line))
        self.exit_menu()

    def set_exit_skill(self, line: str) -> None:
        self.exit().dcskill = Skill.find(line)
        self.exit_menu()


def redit_save_internally(room: Room, vnum: room_vnum, zone: Zone, triggers: list[trig_vnum]) -> None:
    g = room.world
    room.number = vnum
    room.zone = zone
    add_room(room)
    there = nn(g.room(vnum))
    there.proto_script = list(triggers)
    there.scripts.assign_from_prototype()


def start_room_editor(d: descriptor_data, editor: RoomEditor, number: int) -> None:
    """The end of do_oasis_redit(): the room (or a new one) copied into the editor, and its menu."""
    g = d.world
    ch = nn(d.character)
    editor.vnum = room_vnum(number)
    existing = g.room(room_vnum(number))
    if existing is not None:
        editor.room = copy_room_value(existing)
        # quirk: a room without a name or description gets "undefined"
        editor.room.name = text_or_undefined(editor.room.name)
        editor.room.description = text_or_undefined(editor.room.description)
        editor.script.triggers = list(editor.room.proto_script)
        editor.room.proto_script.clear()
        editor.room.script = None  # the room's own, which stays with it
    else:
        editor.room.name = "An unfinished room"
        editor.room.description = "You are in an unfinished room.\r\n"
        # none until it is saved, which numbers it; delete_room refuses 0, as it did -1
        editor.room.number = room_vnum(0)

    editor.menu()
    editor.open(ConnectionState.REDIT)
    mudlog(g, LogLevel.BRIEF, AdminLevel.IMMORTAL, True, "OLC: {} starts editing zone {:d} allowed zone {:d}",
           ch.display_name(), nn(editor.zone).number, raw_or_none(ch.olc_zone))  # fmt: skip

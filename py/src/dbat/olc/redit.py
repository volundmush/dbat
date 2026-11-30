"""OasisOLC, rooms, as libs/dbat/src/olc/redit.cpp: the room editor, a copy of one room, its exits, extra descriptions
and triggers, put into the world on saving. A mortal remodeling a room with a droid has the name, the description and
the extra descriptions. (Original author: Levork; Harvey Gilpin, George Greer.)"""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dbat.commands.command import acmd
from dbat.consts import (
    ADMLVL_BUILDER,
    ADMLVL_IMMORT,
    CON_REDIT,
    CONTEXT_REDIT_CONFIRM_SAVESTRING,
    CONTEXT_REDIT_DESC,
    CONTEXT_REDIT_EXIT_DESCRIPTION,
    CONTEXT_REDIT_EXIT_DOORFLAGS,
    CONTEXT_REDIT_EXIT_KEY,
    CONTEXT_REDIT_EXIT_KEYWORD,
    CONTEXT_REDIT_EXIT_MENU,
    CONTEXT_REDIT_EXIT_NUMBER,
    CONTEXT_REDIT_EXTRADESC_DESCRIPTION,
    CONTEXT_REDIT_EXTRADESC_KEY,
    CONTEXT_REDIT_EXTRADESC_MENU,
    CONTEXT_REDIT_FLAGS,
    CONTEXT_REDIT_MAIN_MENU,
    CONTEXT_REDIT_NAME,
    CONTEXT_REDIT_SECTOR,
    DOWN,
    EAST,
    INDIR,
    LOG_BRF,
    LOG_CMP,
    NORTH,
    NORTHEAST,
    NORTHWEST,
    NUM_ROOM_SECTORS,
    OUTDIR,
    SOUTH,
    SOUTHEAST,
    SOUTHWEST,
    UP,
    WEST,
    WLD_TRIGGER,
    ExitFlag,
    RoomFlag,
    SkillKind,
    act_to,
    sector_types,
)
from dbat.db.world.rooms import save_rooms
from dbat.dg.dg_db_scripts import assign_triggers
from dbat.entities.accessors import char_get_admlevel, char_get_invis_level, char_get_olc_zone
from dbat.entities.character_utils import char_get_name
from dbat.entities.flags import toggle_flag
from dbat.entities.objects import read_object
from dbat.entities.relocate import obj_to_char
from dbat.entities.room_utils import room_of
from dbat.name_table import type_name
from dbat.net.messages import act, act_target
from dbat.net.output import write_to_output
from dbat.olc.extra_desc import extra_desc_editor, extra_desc_style
from dbat.olc.genolc import olc_list_columns, text_or_undefined
from dbat.olc.genwld import add_room, copy_room_value, delete_room
from dbat.olc.genzon import find_zone_by_thing
from dbat.olc.improved_edit import send_editor_help
from dbat.olc.limits import MAX_EXIT_DESC, MAX_ROOM_DESC, MAX_ROOM_NAME
from dbat.olc.modify import smash_tilde, string_write, text_slot
from dbat.olc.oasis import clear_screen
from dbat.olc.script_editor import script_editor
from dbat.olc.session import begin_editing, leave_olc, log_stops_editing, olc_session, yes_or_no
from dbat.structs import (
    GameWorld,
    descriptor_data,
    extra_descr_data,
    obj_vnum,
    room_data,
    room_direction_data,
    room_vnum,
    trig_vnum,
    zone_data,
)
from dbat.systems.maputils import update_space
from dbat.systems.spell_parser import find_skill_num
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mudlog
from dbat.util.stringutils import parse_int, search_replace
from dbat.vnum import raw_or_none, vnum_or_none

__all__ = ["REMODEL_DROID", "redit_save_internally", "room_editor", "start_room_editor"]

REMODEL_DROID = obj_vnum(19094)  # the R.A.D. a mortal remodels a room with


@dataclass(frozen=True, slots=True)
class _exit_choice:
    """An exit of the main menu: the key choosing it, and how the menu names it"""

    key: str
    dir: int
    label: str


# In the menu's two columns: the first six on the left, the others beside them
_EXITS = (
    _exit_choice("5", NORTH, "north"), _exit_choice("6", EAST, "east"), _exit_choice("7", SOUTH, "south"),
    _exit_choice("8", WEST, "west"), _exit_choice("9", UP, "up"), _exit_choice("a", DOWN, "down"),
    _exit_choice("b", NORTHWEST, "northwest"), _exit_choice("c", NORTHEAST, "northeast"),
    _exit_choice("d", SOUTHEAST, "southeast"), _exit_choice("e", SOUTHWEST, "southwest"), _exit_choice("f", INDIR, "in"),
    _exit_choice("g", OUTDIR, "out"),
)  # fmt: skip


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
    context: int | None  # its help, if it has one


_EXIT_FIELDS = (
    _exit_field("4", "Enter key number : ", _set_key, CONTEXT_REDIT_EXIT_KEY),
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


def _show_extra_desc(g: GameWorld, d: descriptor_data, desc: extra_descr_data, has_next: bool) -> None:
    clear_screen(g, d)
    write_to_output(g, d, str_format("@g1@n) Keyword: @y{}\r\n@g2@n) Description:\r\n@y{}\r\n@g3@n) Goto next description: ",
                                     desc.keyword or "<NONE>", desc.description or "<NONE>"))  # fmt: skip
    write_to_output(g, d, "Set.\r\n" if has_next else "Not Set.\r\n")
    write_to_output(g, d, "Enter choice (0 to quit) : ")


_EXTRA_DESCS = extra_desc_style(
    show=_show_extra_desc,
    keyword_prompt="Enter keywords, separated by spaces : ",
    description_prompt="Enter extra description:\r\n\r\n",
    says_unfinished=True,
    others_leave=True,
    contexts=(CONTEXT_REDIT_EXTRADESC_MENU, CONTEXT_REDIT_EXTRADESC_KEY, CONTEXT_REDIT_EXTRADESC_DESCRIPTION),
)


def _is_mortal(d: descriptor_data) -> bool:
    return char_get_admlevel(nn(d.character)) < 1


# What the editor is asking
(_MAIN_MENU, _CONFIRM_SAVE, _NAME, _DESCRIPTION, _FLAGS, _SECTOR, _EXIT_MENU, _EXIT_NUMBER, _EXIT_DESCRIPTION,
 _EXIT_KEYWORD, _EXIT_FLAGS, _EXIT_NUMBER_FIELD, _EXIT_SKILL, _EXTRA_DESCS_MODE, _SCRIPT, _CONFIRM_DELETE) = range(16)  # fmt: skip


class room_editor(olc_session):
    """The room editor: a copy of one room, its exits, extra descriptions and triggers, put into the world on saving"""

    def __init__(self) -> None:
        self.asking = _MAIN_MENU
        self.vnum = room_vnum(0)
        self.zone: zone_data | None = None
        self.room = room_data()
        self.changed = False
        self.exit_dir = 0  # the exit being edited
        self.field: _exit_field | None = None  # the number of it being asked for
        self.extra_descs = extra_desc_editor(_EXTRA_DESCS)
        self.script = script_editor(WLD_TRIGGER)

    def log_leaving(self, g: GameWorld, d: descriptor_data) -> None:
        log_stops_editing(g, d, nn(self.zone).number)

    def done(self, g: GameWorld, d: descriptor_data) -> None:
        """something was changed: back to the main menu"""
        self.changed = True
        self.menu(g, d)

    def exit(self) -> room_direction_data:
        return nn(self.room.dir_option[self.exit_dir])

    def menu(self, g: GameWorld, d: descriptor_data) -> None:
        clear_screen(g, d)
        room = self.room
        zone = nn(self.zone)
        if _is_mortal(d):
            write_to_output(g, d, str_format(
                "-- Room number : [@c{:d}@n]    Room zone: [@c{:d}@n]\r\n@g1@n) Location Designation (Room Name)        : @y{}\r\n@g2@n) Remodeling Routine (Room Description)   :\r\n@y{}@gH@n) Extra descriptions menu\r\n@gQ@n) Quit\r\nEnter choice : ",
                self.vnum, zone.number, room.name, room.description))  # fmt: skip
        else:
            half = len(_EXITS) // 2
            exits = ""

            def to(e: _exit_choice) -> room_vnum | None:
                ex = room.dir_option[e.dir]
                return ex.to_room if ex is not None else None

            for i in range(half):
                left, right = _EXITS[i], _EXITS[i + half]
                exits += str_format("@g{}@n) Exit {:<6} : [@c{:>6d}@n],  @g{}@n) Exit {:<9} : [@c{:>6d}@n]\r\n", left.key.upper(), left.label,
                                    raw_or_none(to(left)), right.key.upper(), right.label, raw_or_none(to(right)))  # fmt: skip
            write_to_output(g, d, str_format(
                "-- Room number : [@c{:d}@n]  \tRoom zone: [@c{:d}@n]\r\n@g1@n) Name        : @y{}\r\n@g2@n) Description :\r\n@y{}@g3@n) Room flags  : @c{}\r\n@g4@n) Sector type : @c{}\r\n{}@gH@n) Extra descriptions menu\r\n@gW@n) Copy Room\r\n@gX@n) Delete Room\r\n@gS@n) Script      : @c{}\r\n@gZ@n) Wiznet      :\r\n@gQ@n) Quit\r\nEnter choice : ",
                self.vnum, zone.number, room.name, room.description, (room.room_flags.label_list() or "None "), type_name(sector_types, room.sector_type),
                exits, "Set." if self.script.triggers else "Not Set."))  # fmt: skip
        self.asking = _MAIN_MENU

    def flag_menu(self, g: GameWorld, d: descriptor_data) -> None:
        clear_screen(g, d)
        olc_list_columns(g, d, RoomFlag.labels(), RoomFlag.count(), 1, "", 2)
        write_to_output(
            g,
            d,
            str_format(
                "\r\nRoom flags: @c{}@n\r\nEnter room flags, 0 to quit : ",
                (self.room.room_flags.label_list() or "None "),
            ),
        )
        self.asking = _FLAGS

    def sector_menu(self, g: GameWorld, d: descriptor_data) -> None:
        clear_screen(g, d)
        olc_list_columns(g, d, sector_types, NUM_ROOM_SECTORS, 0, "", 3)
        write_to_output(g, d, "\r\nEnter sector type : ")
        self.asking = _SECTOR

    def exit_menu(self, g: GameWorld, d: descriptor_data) -> None:
        """The exit being edited: made, if there wasn't one"""
        if self.room.dir_option[self.exit_dir] is None:
            self.room.dir_option[self.exit_dir] = room_direction_data()
        e = self.exit()
        clear_screen(g, d)
        write_to_output(g, d, str_format(
            "@g1@n) Exit to     \t\t: @c{:d}\r\n@g2@n) Description \t\t:-\r\n@y{}\r\n@g3@n) Door name   \t\t: @y{}\r\n@g4@n) Key         \t\t: @c{:d}\r\n@g5@n) Door flags  \t\t: @c{}\r\n@g6@n) Purge exit.\r\n@g7@n) DC Lock\t\t: @c{:d}\r\n@g8@n) DC Hide     \t\t: @c{:d}\r\n@g9@n) DC Skill\t\t: @c{}\r\n@gA@n) DC Move\t\t: @c{:d}\r\n@gB@n) Skill Fail Save Type\t\t: @c{:d}\r\n@gC@n) DC Skill Save\t\t: @c{:d}\r\n@gD@n) Minor Fail Dest. Room\t: @c{:d}\r\n@gE@n) Major Fail Dest. Room\t: @c{:d}@n\r\nEnter choice, 0 to quit : ",
            raw_or_none(e.to_room), e.general_description or "<NONE>", e.keyword or "<NONE>", raw_or_none(e.key),
            (e.exit_info.mask_label_list() or "None "), e.dclock, e.dchide, g.spell_info[e.dcskill].name if e.dcskill != 0 else "<NONE>", e.dcmove,
            e.failsavetype, e.dcfailsave, raw_or_none(e.failroom), raw_or_none(e.totalfailroom)))  # fmt: skip
        self.asking = _EXIT_MENU

    def exit_flag_menu(self, g: GameWorld, d: descriptor_data) -> None:
        clear_screen(g, d)
        olc_list_columns(g, d, ExitFlag.labels(), ExitFlag.count(), 1, "", 2)
        write_to_output(
            g,
            d,
            str_format(
                "\r\nExit flags: @c{}@n\r\nEnter exit flags, 0 to quit : ",
                (self.exit().exit_info.mask_label_list() or "None "),
            ),
        )
        self.asking = _EXIT_FLAGS

    def parse(self, g: GameWorld, d: descriptor_data, line: str) -> None:
        number = parse_int(line)
        a = self.asking
        if a == _CONFIRM_SAVE:
            self.save_answer(g, d, line)
        elif a == _MAIN_MENU:
            self.main_menu_choice(g, d, line)
        elif a == _SCRIPT:
            if not self.script.parse(g, d, line):
                self.done(g, d)
        elif a == _EXTRA_DESCS_MODE:
            if not self.extra_descs.parse(g, d, line):
                self.done(g, d)
        elif a == _NAME:
            self.room.name = text_or_undefined(smash_tilde(line)[:MAX_ROOM_NAME])
            self.done(g, d)
        elif a in (_DESCRIPTION, _EXIT_DESCRIPTION):  # the text editor has the lines while these are asked
            self.done(g, d)
        elif a == _FLAGS:
            if number < 0 or number > RoomFlag.count():
                write_to_output(g, d, "That is not a valid choice!\r\n")
                self.flag_menu(g, d)
            elif number == 0:
                self.done(g, d)
            else:
                flag = RoomFlag.from_bit(number - 1)
                if flag is not None:
                    toggle_flag(self.room, flag)
                self.flag_menu(g, d)
        elif a == _SECTOR:
            if number < 0 or number >= NUM_ROOM_SECTORS:
                write_to_output(g, d, "Invalid choice!")
                self.sector_menu(g, d)
                return
            self.room.sector_type = number
            self.done(g, d)
        elif a == _EXIT_MENU:
            self.exit_menu_choice(g, d, line)
        elif a == _EXIT_NUMBER:
            if number != -1 and room_of(g, room_vnum(number)) is None:
                write_to_output(g, d, "That room does not exist, try again : ")
                return
            self.exit().to_room = vnum_or_none(room_vnum, number)
            self.exit_menu(g, d)
        elif a == _EXIT_KEYWORD:
            self.exit().keyword = text_or_undefined(line)
            self.exit_menu(g, d)
        elif a == _EXIT_FLAGS:
            if number < 0 or number > ExitFlag.count():
                write_to_output(g, d, "That's not a valid choice!\r\n")
                self.exit_flag_menu(g, d)
            elif number == 0:
                self.exit_menu(g, d)
            else:
                self.exit().exit_info = self.exit().exit_info.toggled_bit(number - 1)  # 1 to ExitFlag.count()
                self.exit_flag_menu(g, d)
        elif a == _EXIT_NUMBER_FIELD:
            nn(self.field).set(self.exit(), number)
            self.exit_menu(g, d)
        elif a == _EXIT_SKILL:
            self.exit().dcskill = max(find_skill_num(g, line, SkillKind.SKILL), 0)
            self.exit_menu(g, d)
        elif a == _CONFIRM_DELETE:
            sure = yes_or_no(line)
            if sure is True:
                write_to_output(
                    g, d, "Room deleted.\r\n" if delete_room(g, self.room.number) else "Couldn't delete the room!\r\n"
                )
                leave_olc(g, d)
            elif sure is False:
                self.menu(g, d)
            else:
                write_to_output(g, d, "Please answer 'Y' or 'N': ")
                self.done(g, d)  # quirk: and the main menu, as though something had changed

    def save_answer(self, g: GameWorld, d: descriptor_data, line: str) -> None:
        save = yes_or_no(line)
        if save is None:
            write_to_output(g, d, "Invalid choice!\r\nDo you wish to save your changes ? : ")
            return
        ch = nn(d.character)
        if not save:
            leave_olc(g, d)
            if char_get_admlevel(ch) < 1:
                write_to_output(
                    g, d, "@GYou close the droids interface and put it back among the rest of your things.@n\r\n"
                )
                act(
                    g,
                    "@g$n@G stops typing information into the droid in $s hands and closes it back up.@n\r\n",
                    True,
                    ch,
                    None,
                    None,
                    act_target(act_to.room),
                )
                obj_to_char(g, read_object(g, REMODEL_DROID), ch)
            return

        redit_save_internally(g, self.room, self.vnum, nn(self.zone), self.script.triggers)
        mudlog(
            g,
            LOG_CMP,
            max(ADMLVL_BUILDER, char_get_invis_level(g, ch)),
            True,
            "OLC: {} edits room {:d}.",
            char_get_name(ch),
            self.vnum,
        )
        if g.config_info.operation.auto_save_olc:
            save_rooms(g, find_zone_by_thing(g, self.vnum.value))
            update_space(g)
            if _is_mortal(d):
                write_to_output(
                    g,
                    d,
                    "@GThe remodeling droid quickly launches about with remodeling the room to your specifications. It seems to finish in no time at all...@n\r\n",
                )
                act(g, "@GThe remodeling droid quickly launches about with remodeling the room as to @g$n's@G specifications. It seems to finish in no time at all...@n", True, ch, None,
                    None, act_target(act_to.room))  # fmt: skip
            else:
                write_to_output(g, d, "Room saved to disk.\r\n")
        else:
            write_to_output(g, d, "Room saved to memory.\r\n")
        leave_olc(g, d)

    def main_menu_choice(self, g: GameWorld, d: descriptor_data, line: str) -> None:
        key = line[:1].lower()
        if key and _is_mortal(d) and key in _BUILDERS_ONLY:
            write_to_output(g, d, "That options isn't available to non-builders.\r\n")
            return
        e = next((e for e in _EXITS if e.key == key), None)
        if key and e is not None:
            self.exit_dir = e.dir
            self.exit_menu(g, d)
            return
        if key == "q":
            if self.changed:
                write_to_output(g, d, "Do you wish to save your changes? : ")
                self.asking = _CONFIRM_SAVE
            else:
                leave_olc(g, d)
        elif key == "1":
            write_to_output(g, d, "Enter Location Name:\r\n" if _is_mortal(d) else "Enter Room Name:-\r\n] ")
            self.asking = _NAME
        elif key == "2":
            self.asking = _DESCRIPTION
            clear_screen(g, d)
            send_editor_help(g, d)
            write_to_output(
                g,
                d,
                "Set Remodel Parameters (Enter Room Description):-\r\n] "
                if _is_mortal(d)
                else "Enter room description:\r\n\r\n",
            )
            if self.room.description:
                write_to_output(g, d, self.room.description)
            string_write(d, text_slot(self.room, "description"), MAX_ROOM_DESC, 0)
            self.changed = True
        elif key == "3":
            self.flag_menu(g, d)
        elif key == "4":
            self.sector_menu(g, d)
        elif key == "h":
            self.asking = _EXTRA_DESCS_MODE
            self.extra_descs.open(g, d, self.room.ex_description)
        elif key == "w":
            write_to_output(g, d, "Disabled for the time being!")
        elif key == "x":
            write_to_output(g, d, "Are you sure you want to delete this room? ")
            self.asking = _CONFIRM_DELETE
        elif key == "s":
            self.asking = _SCRIPT
            self.script.menu(g, d)
        elif key == "z":
            message = search_replace(line, "z ", "")  # quirk: every "z " in it, and not "Z "
            acmd("do_wiznet")(g, nn(d.character), message, 0, 0)
        else:
            write_to_output(g, d, "Invalid choice!")
            self.menu(g, d)

    def exit_menu_choice(self, g: GameWorld, d: descriptor_data, line: str) -> None:
        key = line[:1].lower()
        f = next((f for f in _EXIT_FIELDS if f.key == key), None)
        if key and f is not None:
            self.field = f
            self.asking = _EXIT_NUMBER_FIELD
            write_to_output(g, d, f.prompt)
            return
        if key == "0":
            self.done(g, d)
        elif key == "1":
            self.asking = _EXIT_NUMBER
            write_to_output(g, d, "Exit to room number : ")
        elif key == "2":
            self.asking = _EXIT_DESCRIPTION
            send_editor_help(g, d)
            write_to_output(g, d, "Enter exit description:\r\n\r\n")
            if self.exit().general_description:
                write_to_output(g, d, self.exit().general_description)
            string_write(d, text_slot(self.exit(), "general_description"), MAX_EXIT_DESC, 0)
        elif key == "3":
            self.asking = _EXIT_KEYWORD
            write_to_output(g, d, "Enter keywords : ")
        elif key == "5":
            self.exit_flag_menu(g, d)
        elif key == "6":
            self.room.dir_option[self.exit_dir] = None
            self.done(g, d)
        elif key == "9":
            self.asking = _EXIT_SKILL
            write_to_output(g, d, "Enter skill to be checked to pass through exit : ")
        else:
            write_to_output(g, d, "Try again : ")

    def text_done(self, g: GameWorld, d: descriptor_data, action: int) -> None:
        if self.asking == _DESCRIPTION:
            self.menu(g, d)
        elif self.asking == _EXIT_DESCRIPTION:
            self.exit_menu(g, d)
        elif self.asking == _EXTRA_DESCS_MODE:
            self.extra_descs.text_done(g, d)

    def help_context(self, d: descriptor_data) -> int | None:
        a = self.asking
        if a == _EXIT_NUMBER_FIELD:
            return nn(self.field).context
        if a == _EXTRA_DESCS_MODE:
            return self.extra_descs.help_context()
        if a == _SCRIPT:
            return self.script.help_context()
        return _CONTEXTS.get(a)


_CONTEXTS = {
    _MAIN_MENU: CONTEXT_REDIT_MAIN_MENU, _CONFIRM_SAVE: CONTEXT_REDIT_CONFIRM_SAVESTRING, _NAME: CONTEXT_REDIT_NAME,
    _DESCRIPTION: CONTEXT_REDIT_DESC, _FLAGS: CONTEXT_REDIT_FLAGS, _SECTOR: CONTEXT_REDIT_SECTOR,
    _EXIT_MENU: CONTEXT_REDIT_EXIT_MENU, _EXIT_NUMBER: CONTEXT_REDIT_EXIT_NUMBER,
    _EXIT_DESCRIPTION: CONTEXT_REDIT_EXIT_DESCRIPTION, _EXIT_KEYWORD: CONTEXT_REDIT_EXIT_KEYWORD,
    _EXIT_FLAGS: CONTEXT_REDIT_EXIT_DOORFLAGS,
}  # fmt: skip


def redit_save_internally(
    g: GameWorld, room: room_data, vnum: room_vnum, zone: zone_data, triggers: list[trig_vnum]
) -> None:
    room.number = vnum
    room.zone = zone
    add_room(g, room)
    there = nn(room_of(g, vnum))
    there.proto_script = list(triggers)
    assign_triggers(g, there)


def start_room_editor(g: GameWorld, d: descriptor_data, editor: room_editor, number: int) -> None:
    """The end of do_oasis_redit(): the room (or a new one) copied into the editor, and its menu."""
    ch = nn(d.character)
    editor.vnum = room_vnum(number)
    existing = room_of(g, room_vnum(number))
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
        editor.room.number = room_vnum(
            0
        )  # none until it is saved, which numbers it; delete_room refuses 0, as it did -1

    editor.menu(g, d)
    begin_editing(g, d, CON_REDIT)
    mudlog(g, LOG_BRF, ADMLVL_IMMORT, True, "OLC: {} starts editing zone {:d} allowed zone {:d}", char_get_name(ch), nn(editor.zone).number,
           raw_or_none(char_get_olc_zone(g, ch)))  # fmt: skip

"""OasisOLC, zones, as libs/dbat/src/olc/zedit.cpp: the zone editor, the reset commands of one room of a zone and the
zone's own settings, and making a new zone. (Original author: Levork; Harvey Gilpin, George Greer.)"""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dbat.commands.command import acmd
from dbat.consts import (
    ADMLVL_BUILDER,
    ADMLVL_IMMORT,
    ADMLVL_IMPL,
    CON_ZEDIT,
    CONTEXT_ZEDIT_ARG1,
    CONTEXT_ZEDIT_ARG2,
    CONTEXT_ZEDIT_ARG3,
    CONTEXT_ZEDIT_CHANGE_ENTRY,
    CONTEXT_ZEDIT_COMMAND_TYPE,
    CONTEXT_ZEDIT_CONFIRM_SAVESTRING,
    CONTEXT_ZEDIT_DELETE_ENTRY,
    CONTEXT_ZEDIT_IF_FLAG,
    CONTEXT_ZEDIT_MAIN_MENU,
    CONTEXT_ZEDIT_NEW_ENTRY,
    CONTEXT_ZEDIT_SARG1,
    CONTEXT_ZEDIT_SARG2,
    CONTEXT_ZEDIT_ZONE_BOT,
    CONTEXT_ZEDIT_ZONE_LIFE,
    CONTEXT_ZEDIT_ZONE_NAME,
    CONTEXT_ZEDIT_ZONE_RESET,
    CONTEXT_ZEDIT_ZONE_TOP,
    LOG_BRF,
    LOG_CMP,
    MOB_TRIGGER,
    NUM_OF_DIRS,
    NUM_WEARS,
    OBJ_TRIGGER,
    SL_ZON,
    WLD_TRIGGER,
    BodyPart,
    ZoneFlag,
    dirs,
)
from dbat.db.world.zones import save_zone
from dbat.dg.dg_scripts import find_trigger
from dbat.entities import Character, Zone
from dbat.entities.accessors import (
    char_get_admlevel,
    char_get_desc,
    char_get_invis_level,
    char_get_olc_zone,
    char_get_sdesc,
)
from dbat.entities.character_utils import char_get_name, mob_index_of, mob_proto_of, send_to_char
from dbat.entities.flags import toggle_flag
from dbat.entities.objects import obj_index_of, obj_proto_of
from dbat.entities.room_utils import room_of
from dbat.entities.zone_utils import zone_get_cmd
from dbat.net.output import write_to_output
from dbat.olc.gengld import find_guild
from dbat.olc.genolc import add_to_save_list, olc_list_columns
from dbat.olc.genshp import find_shop
from dbat.olc.genzon import (
    add_cmd_to_list,
    count_commands,
    create_new_zone,
    delete_zone_command,
    empty_cmd_list,
    new_command,
    remove_room_zone_commands,
)
from dbat.olc.limits import MAX_DUPLICATES, MAX_FROM_ROOM
from dbat.olc.modify import smash_tilde
from dbat.olc.oasis import clear_screen
from dbat.olc.session import begin_editing, leave_olc, log_stops_editing, olc_session, yes_or_no
from dbat.structs import (
    Char,
    GameWorld,
    descriptor_data,
    guild_vnum,
    mob_vnum,
    obj_vnum,
    reset_com,
    room_vnum,
    shop_vnum,
    trig_vnum,
    zone_vnum,
)
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log, mudlog
from dbat.util.stringutils import parse_int, search_replace
from dbat.vnum import raw_or_none

__all__ = ["new_zone", "start_zone_editor", "zone_editor"]


def _limit(n: int, lo: int, hi: int) -> int:
    return lo if n < lo else hi if n > hi else n


# ---- the arguments of a reset command, as zedit asks for them ----


@dataclass(frozen=True, slots=True)
class _arg_kind:
    """One kind of argument: how it's asked for, why a number won't do, and what of it is kept"""

    ask: Callable[[GameWorld, descriptor_data], None]
    refuse: Callable[[GameWorld, int], str] | None = None  # the refusal, empty for none
    keep: Callable[[int], int] | None = None  # None to keep it as it is


def _say(text: str) -> Callable[[GameWorld, descriptor_data], None]:
    def ask(g: GameWorld, d: descriptor_data) -> None:
        write_to_output(g, d, text)

    return ask


def _ask_door(g: GameWorld, d: descriptor_data) -> None:
    for i in range(NUM_OF_DIRS):
        write_to_output(g, d, str_format("{:d}) Exit {}.\r\n", i, dirs[i]))
    write_to_output(g, d, "Enter exit number for door : ")


def _ask_wear(g: GameWorld, d: descriptor_data) -> None:
    for i in range(0, NUM_WEARS, 2):
        pair = i + 1 < NUM_WEARS
        write_to_output(
            g,
            d,
            str_format(
                "{:>2d}) {:>26.26} {:>2d}) {:>26.26}\r\n",
                i,
                BodyPart.labels()[i],
                i + 1,
                BodyPart.labels()[i + 1] if pair else "",
            ),
        )
        if not pair:
            break
    write_to_output(g, d, "Location to equip : ")


def _obj_exists(g: GameWorld, n: int) -> str:
    return "" if obj_proto_of(g, obj_vnum(n)) is not None else "That object does not exist, try again : "


_MOB_VNUM = _arg_kind(
    _say("Input mob's vnum : "),
    lambda g, n: "" if mob_proto_of(g, mob_vnum(n)) is not None else "That mobile does not exist, try again : ",
)
_OBJ_VNUM = _arg_kind(_say("Input object vnum : "), _obj_exists)
_TRIGGER_TYPE = _arg_kind(
    _say("Input trigger type (0:mob, 1:obj, 2:room) :"),
    lambda g, n: "Invalid input." if n < MOB_TRIGGER or n > WLD_TRIGGER else "",
)
_MAX_LOADED = _arg_kind(
    _say("Input the maximum number that can exist on the mud : "), None, lambda n: min(MAX_DUPLICATES, n)
)
_DOOR = _arg_kind(
    _ask_door, lambda g, n: "Try again : " if n < 0 or n > NUM_OF_DIRS else ""
)  # quirk: one past the last
_REMOVED_VNUM = _arg_kind(_say("Input object's vnum : "), _obj_exists)
_TRIGGER_VNUM = _arg_kind(
    _say("Enter the trigger VNum : "),
    lambda g, n: "" if find_trigger(g, trig_vnum(n)) is not None else "That trigger does not exist, try again : ",
)
_CONTEXT = _arg_kind(_say("Global's context (0 for none) : "))
_WEAR_POSITION = _arg_kind(
    _ask_wear, lambda g, n: "Try again : " if n < 0 or n > NUM_WEARS else ""
)  # quirk: one past the last
_CONTAINER = _arg_kind(_say("Virtual number of the container : "), _obj_exists)
_DOOR_STATE = _arg_kind(
    _say("0)  Door open\r\n1)  Door closed\r\n2)  Door locked\r\nEnter state of the door : "),
    lambda g, n: "Try again : " if n < 0 or n > 2 else "",
)
_ROOM_MAX = _arg_kind(
    _say("Input the max allowed to load from this room (Pressing enter == 0(ignore)) : "),
    None,
    lambda n: min(MAX_FROM_ROOM, n),
)
_CHANCE = _arg_kind(
    _say("Input the percentage chance of the load NOT occurring : "),
    lambda g, n: "Value must be from 0 to 100" if n < 0 or n > 100 else "",
)


@dataclass(frozen=True, slots=True)
class _command_kind:
    """A reset command zedit can make: what it asks for, in order (which of its five arguments, and of what kind),
    and where the room goes"""

    letter: str
    steps: tuple[tuple[int, _arg_kind], ...]
    room_first: bool  # arg1 is the room, not asked for
    room_third: bool  # arg3 is the room, once arg2 is in
    names_global: bool  # then the global's name and value (V)


_COMMANDS = (
    _command_kind("M", ((1, _MOB_VNUM), (2, _MAX_LOADED), (4, _ROOM_MAX), (5, _CHANCE)), False, True, False),
    _command_kind("O", ((1, _OBJ_VNUM), (2, _MAX_LOADED), (4, _ROOM_MAX), (5, _CHANCE)), False, True, False),
    _command_kind("P", ((1, _OBJ_VNUM), (2, _MAX_LOADED), (3, _CONTAINER), (5, _CHANCE)), False, False, False),
    _command_kind("E", ((1, _OBJ_VNUM), (2, _MAX_LOADED), (3, _WEAR_POSITION), (5, _CHANCE)), False, False, False),
    _command_kind("D", ((2, _DOOR), (3, _DOOR_STATE)), True, False, False),
    _command_kind("G", ((1, _OBJ_VNUM), (2, _MAX_LOADED), (5, _CHANCE)), False, False, False),
    _command_kind("R", ((2, _REMOVED_VNUM),), True, False, False),
    _command_kind("T", ((1, _TRIGGER_TYPE), (2, _TRIGGER_VNUM)), False, True, False),
    _command_kind("V", ((1, _TRIGGER_TYPE), (2, _CONTEXT)), False, True, True),
)


def _attached_to(type_: int) -> str:
    """What a reset command's arg1 says the thing is: a mobile, object or room"""
    return (
        "mobile"
        if type_ == MOB_TRIGGER
        else "object"
        if type_ == OBJ_TRIGGER
        else "room"
        if type_ == WLD_TRIGGER
        else "????"
    )


def _letter(c: reset_com) -> str:
    return chr(c.command.code)


def _describe(g: GameWorld, d: descriptor_data, c: reset_com) -> None:
    """One of the room's reset commands, as the menu lists it"""
    then = " then " if c.if_flag else ""
    k = _letter(c)

    def obj_name(n: int) -> str:
        return nn(obj_proto_of(g, obj_vnum(n))).short_description

    def obj_num(n: int) -> obj_vnum:
        return nn(obj_index_of(g, obj_vnum(n))).vnum

    if k == "M":
        text = str_format("{}Load {}@y [@c{:d}@y], Max : {:d}, MaxR {:d}, Chance {:d}", then, char_get_sdesc(nn(mob_proto_of(g, mob_vnum(c.arg1)))),
                          nn(mob_index_of(g, mob_vnum(c.arg1))).vnum, c.arg2, c.arg4, c.arg5)  # fmt: skip
    elif k == "G":
        text = str_format(
            "{}Give it {}@y [@c{:d}@y], Max : {:d}, Chance {:d}",
            then,
            obj_name(c.arg1),
            obj_num(c.arg1),
            c.arg2,
            c.arg5,
        )
    elif k == "O":
        text = str_format(
            "{}Load {}@y [@c{:d}@y], Max : {:d}, MaxR {:d}, Chance {:d}",
            then,
            obj_name(c.arg1),
            obj_num(c.arg1),
            c.arg2,
            c.arg4,
            c.arg5,
        )
    elif k == "E":
        text = str_format("{}Equip with {}@y [@c{:d}@n], {}, Max : {:d}, Chance {:d}", then, obj_name(c.arg1), obj_num(c.arg1),
                          BodyPart.labels()[c.arg3], c.arg2, c.arg5)  # fmt: skip
    elif k == "P":
        text = str_format("{}Put {}@y [@c{:d}@n] in {} [@c{:d}@n], Max : {:d}, % Chance {:d}", then, obj_name(c.arg1), obj_num(c.arg1),
                          obj_name(c.arg3), obj_num(c.arg3), c.arg2, c.arg5)  # fmt: skip
    elif k == "R":
        text = str_format("{}Remove {}@y [@c{:d}@n] from room.", then, obj_name(c.arg2), obj_num(c.arg2))
    elif k == "D":
        text = str_format(
            "{}Set door {}@y as {}.", then, dirs[c.arg2], ("closed" if c.arg3 == 1 else "locked") if c.arg3 else "open"
        )
    elif k == "T":
        text = str_format("{}Attach trigger @c{}@y [@c{:d}@y] to {}, % Chance {:d}", then, nn(nn(find_trigger(g, trig_vnum(c.arg2))).proto).name, c.arg2,
                          _attached_to(c.arg1), c.arg5)  # fmt: skip
    elif k == "V":
        text = str_format(
            "{}Assign global {}:{:d} to {} = {}, % Chance {:d}",
            then,
            c.sarg1,
            c.arg2,
            _attached_to(c.arg1),
            c.sarg2,
            c.arg5,
        )
    else:
        text = "<Unknown Command>"
    write_to_output(g, d, text)


def _command_room(c: reset_com, before: room_vnum | None) -> room_vnum | None:
    """The room a zone command acts on, or before (G, E, P) the one of the command before it"""
    k = _letter(c)
    if k in "MOTV":
        return room_vnum(c.arg3)
    if k in "DR":
        return room_vnum(c.arg1)
    return before


# What the editor is asking
(_MAIN_MENU, _CONFIRM_SAVE, _NEW_ENTRY, _DELETE_ENTRY, _CHANGE_ENTRY, _COMMAND_TYPE, _IF_FLAG, _ARGUMENT, _GLOBAL_NAME,
 _GLOBAL_VALUE, _ZONE_NAME, _ZONE_BUILDERS, _ZONE_RESET, _ZONE_LIFE, _ZONE_BOT, _ZONE_TOP, _ZONE_FLAGS, _MIN_LEVEL,
 _MAX_LEVEL) = range(19)  # fmt: skip

_CONTEXTS = {
    _MAIN_MENU: CONTEXT_ZEDIT_MAIN_MENU, _DELETE_ENTRY: CONTEXT_ZEDIT_DELETE_ENTRY, _NEW_ENTRY: CONTEXT_ZEDIT_NEW_ENTRY,
    _CHANGE_ENTRY: CONTEXT_ZEDIT_CHANGE_ENTRY, _COMMAND_TYPE: CONTEXT_ZEDIT_COMMAND_TYPE, _IF_FLAG: CONTEXT_ZEDIT_IF_FLAG,
    _ZONE_NAME: CONTEXT_ZEDIT_ZONE_NAME, _ZONE_LIFE: CONTEXT_ZEDIT_ZONE_LIFE, _ZONE_BOT: CONTEXT_ZEDIT_ZONE_BOT,
    _ZONE_TOP: CONTEXT_ZEDIT_ZONE_TOP, _ZONE_RESET: CONTEXT_ZEDIT_ZONE_RESET, _CONFIRM_SAVE: CONTEXT_ZEDIT_CONFIRM_SAVESTRING,
    _GLOBAL_NAME: CONTEXT_ZEDIT_SARG1, _GLOBAL_VALUE: CONTEXT_ZEDIT_SARG2,
}  # fmt: skip


class zone_editor(olc_session):
    """The zone editor: the reset commands of one room of a zone, and the zone's own settings"""

    def __init__(self) -> None:
        self.asking = _MAIN_MENU
        self.room = room_vnum(0)
        self.zone: Zone | None = None  # the zone in the game
        self.edit = Zone()  # its settings, and the room's commands, as edited
        self.settings_changed = False
        self.commands_changed = False
        self.editing = 0  # the command being edited
        self.kind: _command_kind | None = None
        self.step = 0

    def log_leaving(self, g: GameWorld, d: descriptor_data) -> None:
        log_stops_editing(g, d, nn(self.zone).number)

    def command(self) -> reset_com:
        return self.edit.cmd[self.editing]

    def setup(self, g: GameWorld) -> None:
        """The zone's settings, and the commands acting on the room, unchanged so far"""
        zone, edit = nn(self.zone), self.edit
        edit.name = zone.name
        edit.builders = zone.builders
        edit.lifespan = zone.lifespan
        edit.bot = zone.bot
        edit.top = zone.top
        edit.reset_mode = zone.reset_mode
        edit.zone_flags = zone.zone_flags
        edit.min_level = zone.min_level
        edit.max_level = zone.max_level
        edit.cmd = empty_cmd_list()
        at: room_vnum | None = None
        count = 0
        subcmd = 0
        while _letter(c := zone_get_cmd(g, zone, subcmd)) != "S":
            at = _command_room(c, at)
            if at == self.room:
                add_cmd_to_list(edit.cmd, c, count)
                count += 1
            subcmd += 1

    def menu(self, g: GameWorld, d: descriptor_data) -> None:
        edit, zone = self.edit, nn(self.zone)
        clear_screen(g, d)
        send_to_char(g, nn(d.character),
                     "Room number: [@c{:d}@n]\t\tRoom zone: @c{:d}\r\n@g1@n) Builders       : @y{}\r\n@gA@n) Zone name      : @y{}\r\n@gL@n) Lifespan       : @y{:d} minutes\r\n@gB@n) Bottom of zone : @y{:d}\r\n@gT@n) Top of zone    : @y{:d}\r\n@gR@n) Reset Mode     : @y{}@n\r\n@gF@n) Zone Flags     : @y{}@n\r\n@gM@n) Min Level      : @y{:d}@n\r\n@gX@n) Max Level      : @y{:d}@n\r\n@gZ@n) Wiznet         :\r\n[Command list]\r\n",
                     self.room, zone.number, edit.builders, edit.name, edit.lifespan, edit.bot, edit.top,
                     ("Reset when no players are in zone." if edit.reset_mode == 1 else "Normal reset.") if edit.reset_mode else "Never reset",
                     (edit.zone_flags.label_list() or "None "), edit.min_level, edit.max_level)  # fmt: skip
        counter = 0
        for c in edit.cmd:
            if _letter(c) == "S":
                break
            write_to_output(g, d, str_format("@n{:d} - @y", counter))
            counter += 1
            _describe(g, d, c)
            write_to_output(g, d, "\r\n")
        write_to_output(g, d, str_format(
            "@n{:d} - <END OF LIST>\r\n@gN@n) Insert new command.\r\n@gE@n) Edit a command.\r\n@gD@n) Delete a command.\r\n@gQ@n) Quit\r\nEnter your choice : ",
            counter))  # fmt: skip
        self.asking = _MAIN_MENU

    def flag_menu(self, g: GameWorld, d: descriptor_data) -> None:
        clear_screen(g, d)
        olc_list_columns(g, d, ZoneFlag.labels(), ZoneFlag.count(), 1, " ", 2)
        write_to_output(
            g,
            d,
            str_format(
                "\r\nZone flags: @c{}@n\r\nEnter Zone flags, 0 to quit : ",
                (self.edit.zone_flags.label_list() or "None "),
            ),
        )
        self.asking = _ZONE_FLAGS

    def start_change(self, pos: int) -> bool:
        if pos < 0 or pos >= count_commands(self.edit.cmd):
            return False
        self.editing = pos
        return True

    def command_types(self, g: GameWorld, d: descriptor_data) -> None:
        clear_screen(g, d)
        write_to_output(
            g,
            d,
            "\r\n@gM@n) Load Mobile to room             @gO@n) Load Object to room\r\n@gE@n) Equip mobile with object        @gG@n) Give an object to a mobile\r\n@gP@n) Put object in another object    @gD@n) Open/Close/Lock a Door\r\n@gR@n) Remove an object from the room\r\n@gT@n) Assign a trigger                @gV@n) Set a global variable\r\n\r\nWhat sort of command will this be? : ",
        )
        self.asking = _COMMAND_TYPE
        self.commands_changed = True

    def command_type_answer(self, g: GameWorld, d: descriptor_data, line: str) -> None:
        letter = line[:1].upper()
        self.command().command = Char.of(letter) if letter else Char(0)  # quirk: kept even when refused
        self.kind = next((k for k in _COMMANDS if k.letter == letter), None)
        if not letter or self.kind is None:
            write_to_output(g, d, "Invalid choice, try again : ")
            return
        if self.editing == 0:  # 'if-flag' not appropriate.
            self.command().if_flag = False
            self.start_arguments(g, d)
        elif letter in ("T", "V"):
            self.command().if_flag = True
            self.start_arguments(g, d)
        else:
            write_to_output(g, d, "Is this command dependent on the success of the previous one? (y/n)\r\n")
            self.asking = _IF_FLAG

    def start_arguments(self, g: GameWorld, d: descriptor_data) -> None:
        write_to_output(g, d, "\r\n")
        if nn(self.kind).room_first:
            self.command().arg1 = self.room.value
        self.step = 0
        self.ask_step(g, d)

    def ask_step(self, g: GameWorld, d: descriptor_data) -> None:
        kind = nn(self.kind)
        if self.step == len(kind.steps):
            if kind.names_global:
                write_to_output(g, d, "Enter the global name : ")
                self.asking = _GLOBAL_NAME
            else:
                self.menu(g, d)
            return
        number, arg = kind.steps[self.step]
        if number > 2:  # arg1's blank line came before the first prompt; arg2 has none
            write_to_output(g, d, "\r\n")
        arg.ask(g, d)
        self.asking = _ARGUMENT

    def argument_answer(self, g: GameWorld, d: descriptor_data, line: str) -> None:
        kind = nn(self.kind)
        number, arg = kind.steps[self.step]
        if not line and number == 4:
            line = "0"
        if not line[:1].isdigit():
            write_to_output(g, d, "Must be a numeric value, try again : ")
            return
        n = parse_int(line)
        refused = arg.refuse(g, n) if arg.refuse is not None else ""
        if refused:
            write_to_output(g, d, refused)
            return
        setattr(self.command(), f"arg{number}", arg.keep(n) if arg.keep is not None else n)
        if number == 2 and kind.room_third:
            self.command().arg3 = self.room.value
        self.step += 1
        self.ask_step(g, d)

    def save(self, g: GameWorld, d: descriptor_data) -> None:
        """Puts the room's commands into the zone, in place of those it had, and the settings too if they were
        changed. A G, E or P with no M or O before it isn't kept: the commands are grouped by room, and it would latch
        onto whatever was loaded before it in the zone. C.Raehl 4/27/99"""
        zone, edit = nn(self.zone), self.edit
        if room_of(g, self.room) is None:
            mud_log("SYSERR: zedit_save_internally: OLC_NUM(d) room {:d} not found.", self.room)
            return
        remove_room_zone_commands(g, zone, self.room)
        mob_loaded = obj_loaded = False
        subcmd = 0
        while (k := _letter(c := edit.cmd[subcmd])) != "S":
            skip = False
            if k in "GE":
                if not mob_loaded:
                    write_to_output(g, d, "Equip/Give command not saved since no mob was loaded first.\r\n")
                    skip = True
            elif k == "P":
                if not obj_loaded:
                    write_to_output(g, d, "Put command not saved since another object was not loaded first.\r\n")
                    skip = True
            elif k == "M":
                mob_loaded = True
            elif k == "O":
                obj_loaded = True
            else:
                mob_loaded = obj_loaded = False
            if not skip:
                add_cmd_to_list(zone.cmd, c, subcmd)  # quirk: at its place among the room's, skipped ones and all
            subcmd += 1
        if self.settings_changed:
            zone.name = edit.name
            zone.builders = edit.builders
            zone.bot = edit.bot
            zone.top = edit.top
            zone.reset_mode = edit.reset_mode
            zone.lifespan = edit.lifespan
            zone.zone_flags = edit.zone_flags
            zone.min_level = edit.min_level
            zone.max_level = edit.max_level
        add_to_save_list(g, zone.number, SL_ZON)

    def range_loses_something(self, g: GameWorld, d: descriptor_data, bot: int, top: int) -> bool:
        """Saving a zone only writes what's inside its range, so anything left outside would be gone for good after
        the next save, along with every copy of it that players have. Says so if a new range would do that."""
        zone = nn(self.zone)
        for vnum in range(zone.bot, zone.top + 1):
            if bot <= vnum <= top:
                continue
            what = ("room" if room_of(g, room_vnum(vnum)) is not None
                    else "mob" if mob_proto_of(g, mob_vnum(vnum)) is not None
                    else "object" if obj_proto_of(g, obj_vnum(vnum)) is not None
                    else "trigger" if find_trigger(g, trig_vnum(vnum)) is not None
                    else "shop" if find_shop(g, shop_vnum(vnum)) is not None
                    else "guild" if find_guild(g, guild_vnum(vnum)) is not None
                    else "")  # fmt: skip
            if what:
                write_to_output(
                    g,
                    d,
                    str_format(
                        "That would leave {} {:d} outside the zone, and the next save would destroy it. Range not changed.\r\n",
                        what,
                        vnum,
                    ),
                )
                return True
        return False

    def main_menu_choice(self, g: GameWorld, d: descriptor_data, line: str) -> None:
        key = line[:1].lower()
        ch = nn(d.character)
        if key == "q":
            if self.commands_changed or self.settings_changed:
                write_to_output(g, d, "Do you wish to save your changes? : ")
                self.asking = _CONFIRM_SAVE
            else:
                write_to_output(g, d, "No changes made.\r\n")
                leave_olc(g, d)
        elif key == "n":
            if (
                _letter(self.edit.cmd[0]) == "S" and new_command(self.edit, 0) and self.start_change(0)
            ):  # the first command
                self.command_types(g, d)
                return
            write_to_output(g, d, "What number in the list should the new command be? : ")
            self.asking = _NEW_ENTRY
        elif key == "e":
            write_to_output(g, d, "Which command do you wish to change? : ")
            self.asking = _CHANGE_ENTRY
        elif key == "d":
            write_to_output(g, d, "Which command do you wish to delete? : ")
            self.asking = _DELETE_ENTRY
        elif key == "a":
            write_to_output(g, d, "Enter new zone name : ")
            self.asking = _ZONE_NAME
        elif key == "1":  # We do not want to allow baby builders to tweak this.
            if char_get_admlevel(ch) <= ADMLVL_BUILDER:
                write_to_output(g, d, "Access Denied.\r\n")
            else:
                write_to_output(g, d, "Enter new builders list : ")
                self.asking = _ZONE_BUILDERS
        elif key in ("b", "t"):
            if char_get_admlevel(ch) < ADMLVL_IMPL:
                self.menu(g, d)
            elif key == "b":
                write_to_output(g, d, "Enter new bottom of zone : ")
                self.asking = _ZONE_BOT
            else:
                write_to_output(g, d, "Enter new top of zone : ")
                self.asking = _ZONE_TOP
        elif key == "l":
            write_to_output(g, d, "Enter new zone lifespan : ")
            self.asking = _ZONE_LIFE
        elif key == "r":
            write_to_output(
                g,
                d,
                "\r\n0) Never reset\r\n1) Reset only when no players in zone\r\n2) Normal reset\r\nEnter new zone reset type : ",
            )
            self.asking = _ZONE_RESET
        elif key == "m":
            write_to_output(g, d, "Enter Minimum level to enter zone : \r\n")
            self.asking = _MIN_LEVEL
        elif key == "x":
            write_to_output(g, d, "Enter Maximum level to enter zone : \r\n")
            self.asking = _MAX_LEVEL
        elif key == "f":
            self.flag_menu(g, d)
        elif key == "z":
            message = search_replace(line, "z ", "")  # quirk: every "z " in it, and not "Z "
            acmd("do_wiznet")(g, ch, message, 0, 0)
        else:
            self.menu(g, d)

    def parse(self, g: GameWorld, d: descriptor_data, line: str) -> None:
        n = parse_int(line)
        a_number = line[:1].isdigit()
        a = self.asking
        edit = self.edit
        ch = nn(d.character)
        if a == _CONFIRM_SAVE:
            answer = yes_or_no(line)
            if answer is None:
                write_to_output(g, d, "Invalid choice!\r\n")
                write_to_output(g, d, "Do you wish to save your changes? : ")
            else:
                if answer:
                    self.save(g, d)
                    if g.config_info.operation.auto_save_olc:
                        write_to_output(g, d, "Saving zone info to disk.\r\n")
                        save_zone(g, self.zone)
                    else:
                        write_to_output(g, d, "Saving zone info in memory.\r\n")
                    mudlog(g, LOG_CMP, max(ADMLVL_BUILDER, char_get_invis_level(g, ch)), True, "OLC: {} edits zone info for room {:d}.",
                           char_get_name(ch), self.room)  # fmt: skip
                leave_olc(g, d)
        elif a == _MAIN_MENU:
            self.main_menu_choice(g, d, line)
        elif a == _NEW_ENTRY:
            if a_number and new_command(edit, n) and self.start_change(n):
                self.command_types(g, d)
            else:
                self.menu(g, d)
        elif a == _DELETE_ENTRY:
            if a_number:
                delete_zone_command(edit, n)
                self.commands_changed = True
            self.menu(g, d)
        elif a == _CHANGE_ENTRY:
            if line[:1].upper() == "A":  # Abort edit - idea from Mark Garringer zizazat@hotmail.com
                # the command last edited, if it's still there: deleting can have shortened the list since
                if self.editing < count_commands(edit.cmd) and _letter(self.command()) == "N":
                    self.command().command = Char.of("*")
                self.menu(g, d)
            elif a_number and self.start_change(n):
                self.command_types(g, d)
            else:
                self.menu(g, d)
        elif a == _COMMAND_TYPE:
            self.command_type_answer(g, d, line)
        elif a == _IF_FLAG:
            dependent = yes_or_no(line)
            if dependent is not None:
                self.command().if_flag = dependent
                self.start_arguments(g, d)
            else:
                write_to_output(g, d, "Try again : ")
        elif a == _ARGUMENT:
            self.argument_answer(g, d, line)
        elif a == _GLOBAL_NAME:
            if not line:
                write_to_output(g, d, "Must have some name to assign : ")
            else:
                self.command().sarg1 = line
                write_to_output(g, d, "Enter the global value : ")
                self.asking = _GLOBAL_VALUE
        elif a == _GLOBAL_VALUE:
            if not line:
                write_to_output(g, d, "Must have some value to set it to :")
            else:
                self.command().sarg2 = line
                self.menu(g, d)
        elif a in (_ZONE_NAME, _ZONE_BUILDERS):
            text = smash_tilde(line)
            if a == _ZONE_NAME:
                edit.name = text
            else:
                edit.builders = text
            self.settings_changed = True
            self.menu(g, d)
        elif a == _ZONE_RESET:
            if not a_number or n < 0 or n > 2:
                write_to_output(g, d, "Try again (0-2) : ")
            else:
                edit.reset_mode = n
                self.settings_changed = True
                self.menu(g, d)
        elif a == _ZONE_LIFE:
            if not a_number or n < 0 or n > 240:
                write_to_output(g, d, "Try again (0-240) : ")
            else:
                edit.lifespan = n
                self.settings_changed = True
                self.menu(g, d)
        elif a == _ZONE_BOT:
            previous = g.zones.before(nn(self.zone).number)
            bot = _limit(n, previous.top + 1 if previous is not None else 0, edit.top)
            if not self.range_loses_something(g, d, bot, edit.top):
                edit.bot = bot
                self.settings_changed = True
            self.menu(g, d)
        elif a == _ZONE_TOP:
            following = g.zones.after(nn(self.zone).number)
            top = _limit(n, edit.bot, following.bot - 1 if following is not None else 65000)
            if not self.range_loses_something(g, d, edit.bot, top):
                edit.top = top
                self.settings_changed = True
            self.menu(g, d)
        elif a == _ZONE_FLAGS:
            if n < 0 or n > ZoneFlag.count():
                write_to_output(g, d, "That is not a valid choice!\r\n")
                self.flag_menu(g, d)
            elif n == 0:
                self.menu(g, d)
            else:
                flag = ZoneFlag.from_bit(n - 1)
                if flag is not None:
                    toggle_flag(edit, flag)
                self.settings_changed = True
                self.flag_menu(g, d)
        elif a in (_MIN_LEVEL, _MAX_LEVEL):
            if not a_number or n < 0 or n > g.config_info.play.level_cap:
                write_to_output(g, d, "Try again (0 - CONFIG_LEVEL_CAP) : \r\n")
            elif a == _MAX_LEVEL and edit.min_level > n:
                write_to_output(g, d, "Max level can not be lower the Min level! :\r\n")
            else:
                if a == _MIN_LEVEL:
                    edit.min_level = n
                else:
                    edit.max_level = n
                self.settings_changed = True
                self.menu(g, d)

    def help_context(self, d: descriptor_data) -> int | None:
        if self.asking == _ARGUMENT:
            number = nn(self.kind).steps[self.step][0]
            return {1: CONTEXT_ZEDIT_ARG1, 2: CONTEXT_ZEDIT_ARG2, 3: CONTEXT_ZEDIT_ARG3}.get(number)
        return _CONTEXTS.get(self.asking)


def new_zone(g: GameWorld, ch: Character, vzone_num: zone_vnum, bottom: room_vnum, top: room_vnum) -> None:
    result = create_new_zone(g, vzone_num, bottom, top)
    d = nn(char_get_desc(ch))
    if isinstance(result, str):
        write_to_output(g, d, result)
        return
    save_zone(g, result)
    mudlog(
        g,
        LOG_BRF,
        max(ADMLVL_BUILDER, char_get_invis_level(g, ch)),
        True,
        "OLC: {} creates new zone #{:d}",
        char_get_name(ch),
        vzone_num,
    )
    write_to_output(g, d, "Zone created successfully.\r\n")


def start_zone_editor(g: GameWorld, d: descriptor_data, editor: zone_editor, number: int) -> None:
    """The end of do_oasis_zedit(): the room's commands and the zone's settings copied into the editor, and its menu."""
    ch = nn(d.character)
    editor.room = room_vnum(number)
    if room_of(g, room_vnum(number)) is None:
        write_to_output(g, d, "That room does not exist.\r\n")
        d.olc = None
        return
    editor.setup(g)
    editor.menu(g, d)
    begin_editing(g, d, CON_ZEDIT)
    mudlog(g, LOG_CMP, ADMLVL_IMMORT, True, "OLC: {} starts editing zone {:d} allowed zone {:d}", char_get_name(ch), nn(editor.zone).number,
           raw_or_none(char_get_olc_zone(g, ch)))  # fmt: skip

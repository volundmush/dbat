"""OasisOLC, zones, as libs/dbat/src/olc/zedit.cpp: the zone editor, the reset commands of one room of a zone and the
zone's own settings, and making a new zone. (Original author: Levork; Harvey Gilpin, George Greer.)"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dbat.consts import (
    AdminLevel,
    ConnectionState,
    ContextHelp,
    Direction,
    LogLevel,
    SaveKind,
    ScriptType,
    WearSlot,
    ZoneFlag,
)
from dbat.entities import Character, Zone
from dbat.entities.flags import toggle_flag
from dbat.olc.editor import Answer, Editor
from dbat.olc.fields import Field, FieldKind, fields
from dbat.olc.genolc import add_to_save_list
from dbat.olc.genzon import create_new_zone
from dbat.olc.limits import MAX_DUPLICATES, MAX_FROM_ROOM
from dbat.olc.session import log_stops_editing, yes_or_no
from dbat.olc.text_editor import smash_tilde
from dbat.olc.widgets import FlagMenu
from dbat.storage.world import save_zone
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
lazy from dbat.commands.wizard.comm import CmdWiznet

__all__ = ["ZoneEditor", "new_zone", "start_zone_editor"]


def _limit(n: int, lo: int, hi: int) -> int:
    return lo if n < lo else hi if n > hi else n


# ---- the arguments of a reset command, as zedit asks for them ----


@dataclass(frozen=True, slots=True)
class _arg_kind:
    """One kind of argument: how it's asked for, why a number won't do, and what of it is kept"""

    ask: Callable[[ZoneEditor], None]
    refuse: Callable[[GameWorld, int], str] | None = None  # the refusal, empty for none
    keep: Callable[[int], int] | None = None  # None to keep it as it is


def _say(text: str) -> Callable[[ZoneEditor], None]:
    def ask(e: ZoneEditor) -> None:
        e.send(text)

    return ask


def _ask_door(e: ZoneEditor) -> None:
    for i in Direction:
        e.send("{:d}) Exit {}.\r\n", i.id, i.label)
    e.send("Enter exit number for door : ")


def _ask_wear(e: ZoneEditor) -> None:
    labels = WearSlot.labels()
    for i in range(0, len(labels), 2):
        pair = i + 1 < len(labels)
        e.send("{:>2d}) {:>26.26} {:>2d}) {:>26.26}\r\n", i, labels[i], i + 1, labels[i + 1] if pair else "")
        if not pair:
            break
    e.send("Location to equip : ")


def _obj_exists(g: GameWorld, n: int) -> str:
    return "" if g.obj_proto(obj_vnum(n)) is not None else "That object does not exist, try again : "


_MOB_VNUM = _arg_kind(
    _say("Input mob's vnum : "),
    lambda g, n: "" if g.mob_proto(mob_vnum(n)) is not None else "That mobile does not exist, try again : ",
)
_OBJ_VNUM = _arg_kind(_say("Input object vnum : "), _obj_exists)
_TRIGGER_TYPE = _arg_kind(
    _say("Input trigger type (0:mob, 1:obj, 2:room) :"),
    lambda g, n: "Invalid input." if ScriptType.by_id(n) is None else "",
)
_MAX_LOADED = _arg_kind(
    _say("Input the maximum number that can exist on the mud : "), None, lambda n: min(MAX_DUPLICATES, n)
)
_DOOR = _arg_kind(
    _ask_door, lambda g, n: "Try again : " if n < 0 or n > len(Direction) else ""
)  # quirk: one past the last
_REMOVED_VNUM = _arg_kind(_say("Input object's vnum : "), _obj_exists)
_TRIGGER_VNUM = _arg_kind(
    _say("Enter the trigger VNum : "),
    lambda g, n: (
        "" if g.trigger_prototypes.find(trig_vnum(n)) is not None else "That trigger does not exist, try again : "
    ),
)
_CONTEXT = _arg_kind(_say("Global's context (0 for none) : "))
_WEAR_POSITION = _arg_kind(
    _ask_wear, lambda g, n: "Try again : " if n < 0 or n > len(WearSlot) else ""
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
        if type_ == ScriptType.MOB.id
        else "object"
        if type_ == ScriptType.OBJECT.id
        else "room"
        if type_ == ScriptType.ROOM.id
        else "????"
    )


def _letter(c: reset_com) -> str:
    return chr(c.command.code)


def _describe(g: GameWorld, c: reset_com) -> str:
    """One of the room's reset commands, as the menu lists it"""
    then = " then " if c.if_flag else ""

    def obj(n: int) -> tuple[str, obj_vnum]:
        proto = nn(g.obj_proto(obj_vnum(n)))
        return proto.short_description, proto.vnum

    match _letter(c):
        case "M":
            mob = nn(g.mob_proto(mob_vnum(c.arg1)))
            return str_format("{}Load {}@y [@c{:d}@y], Max : {:d}, MaxR {:d}, Chance {:d}", then, mob.short_descr,
                              mob.vnum, c.arg2, c.arg4, c.arg5)  # fmt: skip
        case "G":
            return str_format("{}Give it {}@y [@c{:d}@y], Max : {:d}, Chance {:d}", then, *obj(c.arg1), c.arg2, c.arg5)
        case "O":
            return str_format("{}Load {}@y [@c{:d}@y], Max : {:d}, MaxR {:d}, Chance {:d}", then, *obj(c.arg1), c.arg2,
                              c.arg4, c.arg5)  # fmt: skip
        case "E":
            return str_format("{}Equip with {}@y [@c{:d}@n], {}, Max : {:d}, Chance {:d}", then, *obj(c.arg1),
                              WearSlot.label_of(c.arg3), c.arg2, c.arg5)  # fmt: skip
        case "P":
            return str_format("{}Put {}@y [@c{:d}@n] in {} [@c{:d}@n], Max : {:d}, % Chance {:d}", then, *obj(c.arg1),
                              *obj(c.arg3), c.arg2, c.arg5)  # fmt: skip
        case "R":
            return str_format("{}Remove {}@y [@c{:d}@n] from room.", then, *obj(c.arg2))
        case "D":
            state = ("closed" if c.arg3 == 1 else "locked") if c.arg3 else "open"
            return str_format("{}Set door {}@y as {}.", then, Direction.label_of(c.arg2), state)
        case "T":
            trigger = nn(g.trigger_prototypes.find(trig_vnum(c.arg2)))
            return str_format("{}Attach trigger @c{}@y [@c{:d}@y] to {}, % Chance {:d}", then, trigger.name, c.arg2,
                              _attached_to(c.arg1), c.arg5)  # fmt: skip
        case "V":
            return str_format("{}Assign global {}:{:d} to {} = {}, % Chance {:d}", then, c.sarg1, c.arg2,
                              _attached_to(c.arg1), c.sarg2, c.arg5)  # fmt: skip
        case _:
            return "<Unknown Command>"


def _command_room(c: reset_com, before: room_vnum | None) -> room_vnum | None:
    """The room a zone command acts on, or before (G, E, P) the one of the command before it"""
    k = _letter(c)
    if k in "MOTV":
        return room_vnum(c.arg3)
    if k in "DR":
        return room_vnum(c.arg1)
    return before


_ARG_HELP = {1: ContextHelp.ZEDIT_ARG1, 2: ContextHelp.ZEDIT_ARG2, 3: ContextHelp.ZEDIT_ARG3}

fields(
    Zone,
    Field("builders", FieldKind.TEXT, "Builders"),
    Field("name", FieldKind.TEXT, "Zone name", ContextHelp.ZEDIT_ZONE_NAME),
    Field("lifespan", FieldKind.NUMBER, "Lifespan", ContextHelp.ZEDIT_ZONE_LIFE, low=0, high=240),
    Field("bot", FieldKind.NUMBER, "Bottom of zone", ContextHelp.ZEDIT_ZONE_BOT),
    Field("top", FieldKind.NUMBER, "Top of zone", ContextHelp.ZEDIT_ZONE_TOP),
    Field("reset_mode", FieldKind.NUMBER, "Reset Mode", ContextHelp.ZEDIT_ZONE_RESET, low=0, high=2),
    Field("zone_flags", FieldKind.FLAGS, "Zone Flags", choices=ZoneFlag),
    Field("min_level", FieldKind.NUMBER, "Min Level", low=0),
    Field("max_level", FieldKind.NUMBER, "Max Level", low=0),
    Field("cmd", FieldKind.LIST, "Command list", ContextHelp.ZEDIT_MAIN_MENU),
)


class ZoneEditor(Editor):
    """The zone editor: the reset commands of one room of a zone, and the zone's own settings"""

    def __init__(self, d: descriptor_data) -> None:
        super().__init__(d)
        self.room = room_vnum(0)
        self.zone: Zone | None = None  # the zone in the game
        self.edit = Zone(d.world)  # its settings, and the room's commands, as edited
        self.settings_changed = False
        self.commands_changed = False
        self.editing = 0  # the command being edited
        self.kind: _command_kind | None = None
        self.step = 0
        self.flags = FlagMenu(
            self, ZoneFlag.labels(), ZoneFlag.count(), 2, gap=" ",
            footer=lambda: str_format("\r\nZone flags: @c{}@n\r\nEnter Zone flags, 0 to quit : ",
                                      (self.edit.zone_flags.label_list() or "None ")),
            toggle=self.toggle_flag, then=self.menu, invalid="That is not a valid choice!\r\n",
        )  # fmt: skip

    def log_leave(self) -> None:
        log_stops_editing(self.d, nn(self.zone).number)

    def command(self) -> reset_com:
        return self.edit.cmd[self.editing]

    def setup(self) -> None:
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
        edit.cmd = Zone.no_commands()
        at: room_vnum | None = None
        count = 0
        subcmd = 0
        while _letter(c := zone.cmd[subcmd]) != "S":
            at = _command_room(c, at)
            if at == self.room:
                edit.insert_command(c, count)
                count += 1
            subcmd += 1

    def menu(self) -> None:
        edit, zone = self.edit, nn(self.zone)
        reset = {0: "Never reset", 1: "Reset when no players are in zone."}.get(edit.reset_mode, "Normal reset.")
        self.clear_screen()
        self.ch.send(
            "Room number: [@c{:d}@n]\t\tRoom zone: @c{:d}\r\n"
            "@g1@n) Builders       : @y{}\r\n"
            "@gA@n) Zone name      : @y{}\r\n"
            "@gL@n) Lifespan       : @y{:d} minutes\r\n"
            "@gB@n) Bottom of zone : @y{:d}\r\n"
            "@gT@n) Top of zone    : @y{:d}\r\n"
            "@gR@n) Reset Mode     : @y{}@n\r\n"
            "@gF@n) Zone Flags     : @y{}@n\r\n"
            "@gM@n) Min Level      : @y{:d}@n\r\n"
            "@gX@n) Max Level      : @y{:d}@n\r\n"
            "@gZ@n) Wiznet         :\r\n[Command list]\r\n",
            self.room, zone.number, edit.builders, edit.name, edit.lifespan, edit.bot, edit.top, reset,
            edit.zone_flags.label_list() or "None ", edit.min_level, edit.max_level,
        )  # fmt: skip
        counter = 0
        for c in edit.cmd:
            if _letter(c) == "S":
                break
            self.send("@n{:d} - @y", counter)
            counter += 1
            self.send(_describe(self.world, c))
            self.send("\r\n")
        self.send(
            "@n{:d} - <END OF LIST>\r\n@gN@n) Insert new command.\r\n@gE@n) Edit a command.\r\n"
            "@gD@n) Delete a command.\r\n@gQ@n) Quit\r\nEnter your choice : ",
            counter,
        )
        self.ask(self.main_choice, help=ContextHelp.ZEDIT_MAIN_MENU)

    def toggle_flag(self, n: int) -> None:
        flag = ZoneFlag.from_bit(n - 1)
        if flag is not None:
            toggle_flag(self.edit, flag)
        self.settings_changed = True

    def start_change(self, pos: int) -> bool:
        if pos < 0 or pos >= self.edit.command_count():
            return False
        self.editing = pos
        return True

    def command_types(self) -> None:
        self.clear_screen()
        self.send(
            "\r\n@gM@n) Load Mobile to room             @gO@n) Load Object to room\r\n"
            "@gE@n) Equip mobile with object        @gG@n) Give an object to a mobile\r\n"
            "@gP@n) Put object in another object    @gD@n) Open/Close/Lock a Door\r\n"
            "@gR@n) Remove an object from the room\r\n"
            "@gT@n) Assign a trigger                @gV@n) Set a global variable\r\n"
            "\r\nWhat sort of command will this be? : "
        )
        self.ask(self.command_type_answer, help=ContextHelp.ZEDIT_COMMAND_TYPE)
        self.commands_changed = True

    def command_type_answer(self, line: str) -> None:
        letter = line[:1].upper()
        self.command().command = Char.of(letter) if letter else Char(0)  # quirk: kept even when refused
        self.kind = next((k for k in _COMMANDS if k.letter == letter), None)
        if not letter or self.kind is None:
            self.send("Invalid choice, try again : ")
            return
        if self.editing == 0:  # 'if-flag' not appropriate.
            self.command().if_flag = False
            self.start_arguments()
        elif letter in ("T", "V"):
            self.command().if_flag = True
            self.start_arguments()
        else:
            self.ask(self.if_flag_answer, "Is this command dependent on the success of the previous one? (y/n)\r\n",
                     ContextHelp.ZEDIT_IF_FLAG)  # fmt: skip

    def if_flag_answer(self, line: str) -> None:
        dependent = yes_or_no(line)
        if dependent is not None:
            self.command().if_flag = dependent
            self.start_arguments()
        else:
            self.send("Try again : ")

    def start_arguments(self) -> None:
        self.send("\r\n")
        if nn(self.kind).room_first:
            self.command().arg1 = self.room.value
        self.step = 0
        self.ask_step()

    def ask_step(self) -> None:
        kind = nn(self.kind)
        if self.step == len(kind.steps):
            if kind.names_global:
                self.ask(self.global_name, "Enter the global name : ", ContextHelp.ZEDIT_SARG1)
            else:
                self.menu()
            return
        number, arg = kind.steps[self.step]
        if number > 2:  # arg1's blank line came before the first prompt; arg2 has none
            self.send("\r\n")
        arg.ask(self)
        self.ask(self.argument_answer, help=_ARG_HELP.get(number))

    def argument_answer(self, line: str) -> None:
        kind = nn(self.kind)
        number, arg = kind.steps[self.step]
        if not line and number == 4:
            line = "0"
        if not line[:1].isdigit():
            self.send("Must be a numeric value, try again : ")
            return
        n = parse_int(line)
        refused = arg.refuse(self.world, n) if arg.refuse is not None else ""
        if refused:
            self.send(refused)
            return
        setattr(self.command(), f"arg{number}", arg.keep(n) if arg.keep is not None else n)
        if number == 2 and kind.room_third:
            self.command().arg3 = self.room.value
        self.step += 1
        self.ask_step()

    def global_name(self, line: str) -> None:
        if not line:
            self.send("Must have some name to assign : ")
            return
        self.command().sarg1 = line
        self.ask(self.global_value, "Enter the global value : ", ContextHelp.ZEDIT_SARG2)

    def global_value(self, line: str) -> None:
        if not line:
            self.send("Must have some value to set it to :")
            return
        self.command().sarg2 = line
        self.menu()

    def save(self) -> None:
        """Puts the room's commands into the zone, in place of those it had, and the settings too if they were
        changed. A G, E or P with no M or O before it isn't kept: the commands are grouped by room, and it would latch
        onto whatever was loaded before it in the zone. C.Raehl 4/27/99"""
        g = self.world
        zone, edit = nn(self.zone), self.edit
        if g.room(self.room) is None:
            mud_log("SYSERR: zedit_save_internally: OLC_NUM(d) room {:d} not found.", self.room)
            return
        zone.remove_room_commands(self.room)
        mob_loaded = obj_loaded = False
        subcmd = 0
        while (k := _letter(c := edit.cmd[subcmd])) != "S":
            skip = False
            if k in "GE":
                if not mob_loaded:
                    self.send("Equip/Give command not saved since no mob was loaded first.\r\n")
                    skip = True
            elif k == "P":
                if not obj_loaded:
                    self.send("Put command not saved since another object was not loaded first.\r\n")
                    skip = True
            elif k == "M":
                mob_loaded = True
            elif k == "O":
                obj_loaded = True
            else:
                mob_loaded = obj_loaded = False
            if not skip:
                zone.insert_command(c, subcmd)  # quirk: at its place among the room's, skipped ones and all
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
        add_to_save_list(g, zone.number, SaveKind.ZON)

    def range_loses_something(self, bot: int, top: int) -> bool:
        """Saving a zone only writes what's inside its range, so anything left outside would be gone for good after
        the next save, along with every copy of it that players have. Says so if a new range would do that."""
        g = self.world
        zone = nn(self.zone)
        for vnum in range(zone.bot, zone.top + 1):
            if bot <= vnum <= top:
                continue
            what = ("room" if g.room(room_vnum(vnum)) is not None
                    else "mob" if g.mob_proto(mob_vnum(vnum)) is not None
                    else "object" if g.obj_proto(obj_vnum(vnum)) is not None
                    else "trigger" if g.trigger_prototypes.find(trig_vnum(vnum)) is not None
                    else "shop" if g.shop(shop_vnum(vnum)) is not None
                    else "guild" if g.guild(guild_vnum(vnum)) is not None
                    else "")  # fmt: skip
            if what:
                self.send("That would leave {} {:d} outside the zone, and the next save would destroy it. "
                          "Range not changed.\r\n", what, vnum)  # fmt: skip
                return True
        return False

    def main_choice(self, line: str) -> None:
        ch = self.ch
        match line[:1].lower():
            case "q":
                if self.commands_changed or self.settings_changed:
                    self.ask(
                        self.save_answer, "Do you wish to save your changes? : ", ContextHelp.ZEDIT_CONFIRM_SAVESTRING
                    )
                else:
                    self.send("No changes made.\r\n")
                    self.leave()
            case "n":
                # the first command
                if _letter(self.edit.cmd[0]) == "S" and self.edit.new_command(0) and self.start_change(0):
                    self.command_types()
                    return
                self.ask(self.new_entry, "What number in the list should the new command be? : ",
                         ContextHelp.ZEDIT_NEW_ENTRY)  # fmt: skip
            case "e":
                self.ask(self.change_entry, "Which command do you wish to change? : ", ContextHelp.ZEDIT_CHANGE_ENTRY)
            case "d":
                self.ask(self.delete_entry, "Which command do you wish to delete? : ", ContextHelp.ZEDIT_DELETE_ENTRY)
            case "a":
                self.ask(self.set_name, "Enter new zone name : ", ContextHelp.ZEDIT_ZONE_NAME)
            case "1":  # We do not want to allow baby builders to tweak this.
                if ch.admlevel <= AdminLevel.BUILDER:
                    self.send("Access Denied.\r\n")
                else:
                    self.ask(self.set_builders, "Enter new builders list : ")
            case "b" | "t" as key:
                if ch.admlevel < AdminLevel.IMPLEMENTOR:
                    self.menu()
                elif key == "b":
                    self.ask(self.set_bottom, "Enter new bottom of zone : ", ContextHelp.ZEDIT_ZONE_BOT)
                else:
                    self.ask(self.set_top, "Enter new top of zone : ", ContextHelp.ZEDIT_ZONE_TOP)
            case "l":
                self.ask(self.set_lifespan, "Enter new zone lifespan : ", ContextHelp.ZEDIT_ZONE_LIFE)
            case "r":
                self.ask(self.set_reset_mode, "\r\n0) Never reset\r\n1) Reset only when no players in zone\r\n"
                         "2) Normal reset\r\nEnter new zone reset type : ", ContextHelp.ZEDIT_ZONE_RESET)  # fmt: skip
            case "m":
                self.ask(self.set_level(maximum=False), "Enter Minimum level to enter zone : \r\n")
            case "x":
                self.ask(self.set_level(maximum=True), "Enter Maximum level to enter zone : \r\n")
            case "f":
                self.flags.show()
            case "z":
                message = search_replace(line, "z ", "")  # quirk: every "z " in it, and not "Z "
                CmdWiznet.run(ch, message)
            case _:
                self.menu()

    def save_answer(self, line: str) -> None:
        g = self.world
        ch = self.ch
        answer = yes_or_no(line)
        if answer is None:
            self.send("Invalid choice!\r\n")
            self.send("Do you wish to save your changes? : ")
            return
        if answer:
            self.save()
            if g.config_info.operation.auto_save_olc:
                self.send("Saving zone info to disk.\r\n")
                save_zone(g, self.zone)
            else:
                self.send("Saving zone info in memory.\r\n")
            mudlog(g, LogLevel.COMPLETE, max(AdminLevel.BUILDER, ch.invis_level), True,
                   "OLC: {} edits zone info for room {:d}.", ch.display_name(), self.room)  # fmt: skip
        self.leave()

    def new_entry(self, line: str) -> None:
        n = parse_int(line)
        if line[:1].isdigit() and self.edit.new_command(n) and self.start_change(n):
            self.command_types()
        else:
            self.menu()

    def delete_entry(self, line: str) -> None:
        if line[:1].isdigit():
            self.edit.delete_command(parse_int(line))
            self.commands_changed = True
        self.menu()

    def change_entry(self, line: str) -> None:
        if line[:1].upper() == "A":  # Abort edit - idea from Mark Garringer zizazat@hotmail.com
            # the command last edited, if it's still there: deleting can have shortened the list since
            if self.editing < self.edit.command_count() and _letter(self.command()) == "N":
                self.command().command = Char.of("*")
            self.menu()
        elif line[:1].isdigit() and self.start_change(parse_int(line)):
            self.command_types()
        else:
            self.menu()

    def set_name(self, line: str) -> None:
        self.edit.name = smash_tilde(line)
        self.settings_changed = True
        self.menu()

    def set_builders(self, line: str) -> None:
        self.edit.builders = smash_tilde(line)
        self.settings_changed = True
        self.menu()

    def set_reset_mode(self, line: str) -> None:
        n = parse_int(line)
        if not line[:1].isdigit() or n < 0 or n > 2:
            self.send("Try again (0-2) : ")
            return
        self.edit.reset_mode = n
        self.settings_changed = True
        self.menu()

    def set_lifespan(self, line: str) -> None:
        n = parse_int(line)
        if not line[:1].isdigit() or n < 0 or n > 240:
            self.send("Try again (0-240) : ")
            return
        self.edit.lifespan = n
        self.settings_changed = True
        self.menu()

    def set_bottom(self, line: str) -> None:
        previous = self.world.zones.before(nn(self.zone).number)
        bot = _limit(parse_int(line), previous.top + 1 if previous is not None else 0, self.edit.top)
        if not self.range_loses_something(bot, self.edit.top):
            self.edit.bot = bot
            self.settings_changed = True
        self.menu()

    def set_top(self, line: str) -> None:
        following = self.world.zones.after(nn(self.zone).number)
        top = _limit(parse_int(line), self.edit.bot, following.bot - 1 if following is not None else 65000)
        if not self.range_loses_something(self.edit.bot, top):
            self.edit.top = top
            self.settings_changed = True
        self.menu()

    def set_level(self, maximum: bool) -> Answer:
        def answer(line: str) -> None:
            n = parse_int(line)
            edit = self.edit
            if not line[:1].isdigit() or n < 0 or n > self.world.config_info.play.level_cap:
                self.send("Try again (0 - CONFIG_LEVEL_CAP) : \r\n")
            elif maximum and edit.min_level > n:
                self.send("Max level can not be lower the Min level! :\r\n")
            else:
                if maximum:
                    edit.max_level = n
                else:
                    edit.min_level = n
                self.settings_changed = True
                self.menu()

        return answer


def new_zone(ch: Character, vzone_num: zone_vnum, bottom: room_vnum, top: room_vnum) -> None:
    g = ch.world
    result = create_new_zone(g, vzone_num, bottom, top)
    if isinstance(result, str):
        ch.send("{}", result)
        return
    save_zone(g, result)
    mudlog(g, LogLevel.BRIEF, max(AdminLevel.BUILDER, ch.invis_level), True, "OLC: {} creates new zone #{:d}",
           ch.display_name(), vzone_num)  # fmt: skip
    ch.send("Zone created successfully.\r\n")


def start_zone_editor(d: descriptor_data, editor: ZoneEditor, number: int) -> None:
    """The end of do_oasis_zedit(): the room's commands and the zone's settings copied into the editor, and its menu."""
    g = d.world
    ch = editor.ch
    editor.room = room_vnum(number)
    if g.room(room_vnum(number)) is None:
        ch.send("That room does not exist.\r\n")
        d.olc = None
        return
    editor.setup()
    editor.menu()
    editor.open(ConnectionState.ZEDIT)
    mudlog(g, LogLevel.COMPLETE, AdminLevel.IMMORTAL, True, "OLC: {} starts editing zone {:d} allowed zone {:d}",
           ch.display_name(), nn(editor.zone).number, raw_or_none(ch.olc_zone))  # fmt: skip

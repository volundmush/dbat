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
from dbat.legacy.reset_commands import ResetCommand, to_commands, to_resets
from dbat.olc.editor import Answer, Editor, wiznet_text, yes_or_no
from dbat.olc.fields import Field, FieldKind, fields
from dbat.olc.limits import MAX_DUPLICATES, MAX_FROM_ROOM
from dbat.olc.text_editor import smash_tilde
from dbat.olc.widgets import FlagMenu
from dbat.storage import history
from dbat.storage.world import save_zone
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.util.log import mud_log, mudlog
from dbat.util.stringutils import parse_int
from dbat.vnum import (
    guild_vnum,
    mob_vnum,
    obj_vnum,
    raw_or_none,
    room_vnum,
    shop_vnum,
    trig_vnum,
    vnum_range,
    zone_vnum,
)
lazy from dbat.commands.wizard.comm import CmdWiznet
lazy from dbat.net.session import GameSession

__all__ = ["ZoneEditor", "left_outside", "new_zone", "start_zone_editor"]


def _limit(n: int, lo: int, hi: int) -> int:
    return lo if n < lo else hi if n > hi else n


# ---- the arguments of a reset command, as zedit asks for them ----


@dataclass(frozen=True, slots=True)
class _ArgKind:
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
        e.send(f"{i.id}) Exit {i.label}.\r\n")
    e.send("Enter exit number for door : ")


def _ask_wear(e: ZoneEditor) -> None:
    labels = WearSlot.labels()
    for i in range(0, len(labels), 2):
        pair = i + 1 < len(labels)
        e.send(f"{i:>2}) {labels[i]:>26.26} {i + 1:>2}) {labels[i + 1] if pair else '':>26.26}\r\n")
        if not pair:
            break
    e.send("Location to equip : ")


def _obj_exists(g: GameWorld, n: int) -> str:
    return "" if g.obj_proto(obj_vnum(n)) is not None else "That object does not exist, try again : "


_MOB_VNUM = _ArgKind(
    _say("Input mob's vnum : "),
    lambda g, n: "" if g.mob_proto(mob_vnum(n)) is not None else "That mobile does not exist, try again : ",
)
_OBJ_VNUM = _ArgKind(_say("Input object vnum : "), _obj_exists)
_TRIGGER_TYPE = _ArgKind(
    _say("Input trigger type (0:mob, 1:obj, 2:room) :"),
    lambda g, n: "Invalid input." if ScriptType.by_id(n) is None else "",
)
_MAX_LOADED = _ArgKind(
    _say("Input the maximum number that can exist on the mud : "), None, lambda n: min(MAX_DUPLICATES, n)
)
_DOOR = _ArgKind(_ask_door, lambda g, n: "Try again : " if n < 0 or n >= len(Direction) else "")
_REMOVED_VNUM = _ArgKind(_say("Input object's vnum : "), _obj_exists)
_TRIGGER_VNUM = _ArgKind(
    _say("Enter the trigger VNum : "),
    lambda g, n: (
        "" if g.trigger_prototypes.find(trig_vnum(n)) is not None else "That trigger does not exist, try again : "
    ),
)
_CONTEXT = _ArgKind(_say("Global's context (0 for none) : "))
_WEAR_POSITION = _ArgKind(_ask_wear, lambda g, n: "Try again : " if n < 0 or n >= len(WearSlot) else "")
_CONTAINER = _ArgKind(_say("Virtual number of the container : "), _obj_exists)
_DOOR_STATE = _ArgKind(
    _say("0)  Door open\r\n1)  Door closed\r\n2)  Door locked\r\nEnter state of the door : "),
    lambda g, n: "Try again : " if n < 0 or n > 2 else "",
)
_ROOM_MAX = _ArgKind(
    _say("Input the max allowed to load from this room (Pressing enter == 0(ignore)) : "),
    None,
    lambda n: min(MAX_FROM_ROOM, n),
)
_CHANCE = _ArgKind(
    _say("Input the percentage chance of the load NOT occurring : "),
    lambda g, n: "Value must be from 0 to 100" if n < 0 or n > 100 else "",
)


@dataclass(frozen=True, slots=True)
class _CommandKind:
    """A reset command zedit can make: what it asks for, in order (which of its five arguments, and of what kind),
    and where the room goes"""

    letter: str
    steps: tuple[tuple[int, _ArgKind], ...]
    room_first: bool  # arg1 is the room, not asked for
    room_third: bool  # arg3 is the room, once arg2 is in
    names_global: bool  # then the global's name and value (V)


_COMMANDS = (
    _CommandKind("M", ((1, _MOB_VNUM), (2, _MAX_LOADED), (4, _ROOM_MAX), (5, _CHANCE)), False, True, False),
    _CommandKind("O", ((1, _OBJ_VNUM), (2, _MAX_LOADED), (4, _ROOM_MAX), (5, _CHANCE)), False, True, False),
    _CommandKind("P", ((1, _OBJ_VNUM), (2, _MAX_LOADED), (3, _CONTAINER), (5, _CHANCE)), False, False, False),
    _CommandKind("E", ((1, _OBJ_VNUM), (2, _MAX_LOADED), (3, _WEAR_POSITION), (5, _CHANCE)), False, False, False),
    _CommandKind("D", ((2, _DOOR), (3, _DOOR_STATE)), True, False, False),
    _CommandKind("G", ((1, _OBJ_VNUM), (2, _MAX_LOADED), (5, _CHANCE)), False, False, False),
    _CommandKind("R", ((2, _REMOVED_VNUM),), True, False, False),
    _CommandKind("T", ((1, _TRIGGER_TYPE), (2, _TRIGGER_VNUM)), False, True, False),
    _CommandKind("V", ((1, _TRIGGER_TYPE), (2, _CONTEXT)), False, True, True),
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


def _describe(g: GameWorld, c: ResetCommand) -> str:
    """One of the room's reset commands, as the menu lists it"""
    then = " then " if c.if_flag else ""

    def obj(n: int) -> str:
        """The object's name and vnum, as the menu shows them"""
        proto = g.obj_proto(obj_vnum(n))
        return f"{proto.short_description if proto is not None else 'nothing there is'}@y [@c{n}"

    match c.command:
        case "M":
            mob = g.mob_proto(mob_vnum(c.arg1))
            name = mob.short_descr if mob is not None else "nobody there is"
            return f"{then}Load {name}@y [@c{c.arg1}@y], Max : {c.arg2}, MaxR {c.arg4}, Chance {c.arg5}"
        case "G":
            return f"{then}Give it {obj(c.arg1)}@y], Max : {c.arg2}, Chance {c.arg5}"
        case "O":
            return f"{then}Load {obj(c.arg1)}@y], Max : {c.arg2}, MaxR {c.arg4}, Chance {c.arg5}"
        case "E":
            return f"{then}Equip with {obj(c.arg1)}@n], {WearSlot.label_of(c.arg3)}, Max : {c.arg2}, Chance {c.arg5}"
        case "P":
            return f"{then}Put {obj(c.arg1)}@n] in {obj(c.arg3)}@n], Max : {c.arg2}, % Chance {c.arg5}"
        case "R":
            return f"{then}Remove {obj(c.arg2)}@n] from room."
        case "D":
            state = ("closed" if c.arg3 == 1 else "locked") if c.arg3 else "open"
            return f"{then}Set door {Direction.label_of(c.arg2)}@y as {state}."
        case "T":
            trigger = g.trigger_prototypes.find(trig_vnum(c.arg2))
            name = trigger.name if trigger is not None else "no trigger there is"
            return f"{then}Attach trigger @c{name}@y [@c{c.arg2}@y] to {_attached_to(c.arg1)}, % Chance {c.arg5}"
        case "V":
            return f"{then}Assign global {c.sarg1}:{c.arg2} to {_attached_to(c.arg1)} = {c.sarg2}, % Chance {c.arg5}"
        case _:
            return "<Unknown Command>"


_ARG_HELP = {1: ContextHelp.ZEDIT_ARG1, 2: ContextHelp.ZEDIT_ARG2, 3: ContextHelp.ZEDIT_ARG3}

fields(
    Zone,
    Field("builders", FieldKind.TEXT, "Builders"),
    Field("name", FieldKind.TEXT, "Zone name", ContextHelp.ZEDIT_ZONE_NAME),
    Field("lifespan", FieldKind.NUMBER, "Lifespan", ContextHelp.ZEDIT_ZONE_LIFE, low=0, high=240),
    Field("numbers.bot", FieldKind.NUMBER, "Lowest number", ContextHelp.ZEDIT_ZONE_BOT),
    Field("numbers.top", FieldKind.NUMBER, "Highest number", ContextHelp.ZEDIT_ZONE_TOP),
    Field("reset_mode", FieldKind.NUMBER, "Reset Mode", ContextHelp.ZEDIT_ZONE_RESET, low=0, high=2),
    Field("zone_flags", FieldKind.FLAGS, "Zone Flags", choices=ZoneFlag),
    Field("min_level", FieldKind.NUMBER, "Min Level", low=0),
    Field("max_level", FieldKind.NUMBER, "Max Level", low=0),
)


class ZoneEditor(Editor):
    """The zone editor: the reset commands of one room of a zone, and the zone's own settings"""

    def __init__(self, d: GameSession) -> None:
        super().__init__(d)
        self.room = room_vnum(0)
        self.zone: Zone | None = None  # the zone in the game
        self.edit = Zone(d.world)  # its settings, as edited
        self.commands: list[ResetCommand] = []  # the room's resets, as commands, as edited
        self.settings_changed = False
        self.commands_changed = False
        self.editing = 0  # the command being edited
        self.kind: _CommandKind | None = None
        self.step = 0
        self.flags = FlagMenu(
            self, ZoneFlag.labels(), ZoneFlag.count(), 2, gap=" ",
            footer=lambda: f"\r\nZone flags: @c{self.edit.zone_flags.label_list() or "None "}@n\r\nEnter Zone flags, 0 "
            "to quit : ",
            toggle=self.toggle_flag, then=self.menu, invalid="That is not a valid choice!\r\n",
        )  # fmt: skip

    def log_leave(self) -> None:
        self.log_stops_editing(nn(self.zone).number)

    def new_command(self, pos: int) -> bool:
        """A new, blank command put at pos; False if pos is past the end."""
        if pos > len(self.commands):
            return False
        self.commands.insert(pos, ResetCommand(command="N"))
        return True

    def command(self) -> ResetCommand:
        return self.commands[self.editing]

    def setup(self) -> bool:
        """The zone's settings, and the room's resets as commands, unchanged so far; False if the commands would make
        other resets of them (a mob given something after another that follows from it, say), which saving would do."""
        zone, edit = nn(self.zone), self.edit
        edit.name = zone.name
        edit.builders = zone.builders
        edit.lifespan = zone.lifespan
        edit.numbers = zone.numbers
        edit.reset_mode = zone.reset_mode
        edit.zone_flags = zone.zone_flags
        edit.min_level = zone.min_level
        edit.max_level = zone.max_level
        room = nn(self.world.room(self.room))
        self.commands = to_commands(room)
        return to_resets(self.commands, lambda _c, _why: None).get(self.room, []) == room.resets

    def room_zone(self) -> Zone | None:
        """The room's zone now: redit may have moved it since the editor was opened."""
        room = self.world.room(self.room)
        return room.zone if room is not None else self.zone

    def menu(self) -> None:
        edit, zone = self.edit, nn(self.zone)
        reset = {0: "Never reset", 1: "Reset when no players are in zone."}.get(edit.reset_mode, "Normal reset.")
        span = edit.numbers
        self.clear_screen()
        self.ch.send(
            f"Room number: [@c{self.room}@n]\t\tRoom zone: @c{zone.number}\r\n"
            f"@g1@n) Builders       : @y{edit.builders}\r\n"
            f"@gA@n) Zone name      : @y{edit.name}\r\n"
            f"@gL@n) Lifespan       : @y{edit.lifespan} minutes\r\n"
            f"@gB@n) Lowest number  : @y{span.bot if span else 'none'}@n (of its mobs, objects, triggers, shops, "
            "guilds and new rooms)\r\n"
            f"@gT@n) Highest number : @y{span.top if span else 'none'}\r\n"
            f"@gR@n) Reset Mode     : @y{reset}@n\r\n"
            f"@gF@n) Zone Flags     : @y{edit.zone_flags.label_list() or 'None '}@n\r\n"
            f"@gM@n) Min Level      : @y{edit.min_level}@n\r\n"
            f"@gX@n) Max Level      : @y{edit.max_level}@n\r\n"
            "@gZ@n) Wiznet         :\r\n[Command list]\r\n"
        )
        counter = 0
        for c in self.commands:
            self.send(f"@n{counter} - @y")
            counter += 1
            self.send(_describe(self.world, c))
            self.send("\r\n")
        self.send(
            f"@n{counter} - <END OF LIST>\r\n@gN@n) Insert new command.\r\n@gE@n) Edit a command.\r\n"
            "@gD@n) Delete a command.\r\n@gQ@n) Quit\r\nEnter your choice : "
        )
        self.ask(self.main_choice, help=ContextHelp.ZEDIT_MAIN_MENU)

    def toggle_flag(self, n: int) -> None:
        flag = ZoneFlag.from_bit(n - 1)
        if flag is not None:
            toggle_flag(self.edit, flag)
        self.settings_changed = True

    def start_change(self, pos: int) -> bool:
        if pos < 0 or pos >= len(self.commands):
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
        self.kind = next((k for k in _COMMANDS if k.letter == letter), None)
        if not letter or self.kind is None:
            self.send("Invalid choice, try again : ")
            return
        self.command().command = letter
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
        """Makes the commands the room's resets, in place of those it had (those that couldn't work left out, saying
        why), and puts the settings into the zone if they were changed."""
        g = self.world
        zone, edit = nn(self.zone), self.edit
        room = g.room(self.room)
        if room is None:
            mud_log(f"SYSERR: zedit_save_internally: OLC_NUM(d) room {self.room} not found.")
            return
        made = to_resets(self.commands, lambda c, why: self.send(f"{_describe(g, c)}@n {why}.\r\n"))
        room.resets = made.get(self.room, [])
        if self.settings_changed:
            zone.name = edit.name
            zone.builders = edit.builders
            zone.numbers = edit.numbers
            zone.reset_mode = edit.reset_mode
            zone.lifespan = edit.lifespan
            zone.zone_flags = edit.zone_flags
            zone.min_level = edit.min_level
            zone.max_level = edit.max_level
            g.mark_unsaved(zone.number, SaveKind.ZON)
        g.mark_unsaved(nn(room.zone).number, SaveKind.ZON)  # it may have been moved to another since

    def range_loses_something(self, bot: int, top: int) -> bool:
        """Says so if a new range would leave something outside the zone (left_outside)."""
        what = left_outside(nn(self.zone), bot, top)
        if what:
            self.send(f"That would leave {what} outside the zone, and the next save would destroy it. "
                      "Range not changed.\r\n")  # fmt: skip
        return bool(what)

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
                if not self.commands and self.new_command(0) and self.start_change(0):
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
                    self.ask(self.set_bottom, "Enter the lowest number : ", ContextHelp.ZEDIT_ZONE_BOT)
                else:
                    self.ask(self.set_top, "Enter the highest number : ", ContextHelp.ZEDIT_ZONE_TOP)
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
                message = wiznet_text(line)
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
            zone = nn(self.zone).number.value
            before = history.snapshot(g, "room", self.room.value), history.snapshot(g, "zone", zone)
            self.save()
            history.record(g, self.who(), "room", self.room.value, before[0])
            history.record(g, self.who(), "zone", zone, before[1])
            if g.config_info.operation.auto_save_olc:
                self.send("Saving zone info to disk.\r\n")
                save_zone(g, self.zone)
                if self.room_zone() is not self.zone:
                    save_zone(g, self.room_zone())
            else:
                self.send("Saving zone info in memory.\r\n")
            mudlog(
                g,
                LogLevel.COMPLETE,
                max(AdminLevel.BUILDER, ch.invis_level),
                True,
                f"OLC: {ch.display_name()} edits zone info for room {self.room}.",
            )
        self.leave()

    def new_entry(self, line: str) -> None:
        n = parse_int(line)
        if line[:1].isdigit() and self.new_command(n) and self.start_change(n):
            self.command_types()
        else:
            self.menu()

    def delete_entry(self, line: str) -> None:
        if line[:1].isdigit():
            n = parse_int(line)
            if n < len(self.commands):
                del self.commands[n]
            self.commands_changed = True
        self.menu()

    def change_entry(self, line: str) -> None:
        if line[:1].upper() == "A":  # Abort edit - idea from Mark Garringer zizazat@hotmail.com
            # the command last edited, if it's still there: deleting can have shortened the list since
            if self.editing < len(self.commands) and self.command().command == "N":
                self.command().command = "*"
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
        previous, following = nn(self.zone).numbered_neighbours()
        span = self.edit.numbers
        ceiling = (
            span.top if span is not None else following.numbers.bot - 1 if following and following.numbers else 65000
        )
        bot = _limit(parse_int(line), nn(previous.numbers).top + 1 if previous is not None else 0, ceiling)
        top = span.top if span is not None else bot  # (a zone of no numbers is given just this one)
        if not self.range_loses_something(bot, top):
            self.edit.numbers = vnum_range(bot, top)
            self.settings_changed = True
        self.menu()

    def set_top(self, line: str) -> None:
        previous, following = nn(self.zone).numbered_neighbours()
        span = self.edit.numbers
        floor = span.bot if span is not None else nn(previous.numbers).top + 1 if previous is not None else 0
        top = _limit(parse_int(line), floor, nn(following.numbers).bot - 1 if following is not None else 65000)
        bot = span.bot if span is not None else top
        if not self.range_loses_something(bot, top):
            self.edit.numbers = vnum_range(bot, top)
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


def left_outside(zone: Zone, bot: int, top: int) -> str:
    """Saving a zone writes its rooms wherever their numbers are, but only the mobs, objects and the rest that are
    inside its range, so one left outside would be gone for good after the next save, along with every copy of it that
    players have. The first a new range would leave outside ("mob 405"); empty if none."""
    g = zone.world
    if zone.numbers is None:
        return ""
    for vnum in range(zone.numbers.bot, zone.numbers.top + 1):
        if bot <= vnum <= top:
            continue
        what = ("mob" if g.mob_proto(mob_vnum(vnum)) is not None
                else "object" if g.obj_proto(obj_vnum(vnum)) is not None
                else "trigger" if g.trigger_prototypes.find(trig_vnum(vnum)) is not None
                else "shop" if g.shop(shop_vnum(vnum)) is not None
                else "guild" if g.guild(guild_vnum(vnum)) is not None
                else "")  # fmt: skip
        if what:
            return f"{what} {vnum}"
    return ""


def new_zone(ch: Character, vzone_num: zone_vnum, bottom: room_vnum, top: room_vnum) -> None:
    g = ch.world
    result = g.create_zone(vzone_num, bottom, top)
    if isinstance(result, str):
        ch.send(f"{result}")
        return
    save_zone(g, result)
    history.record(g, history.who(ch), "zone", vzone_num.value, None)
    mudlog(
        g,
        LogLevel.BRIEF,
        max(AdminLevel.BUILDER, ch.invis_level),
        True,
        f"OLC: {ch.display_name()} creates new zone #{vzone_num}",
    )
    ch.send("Zone created successfully.\r\n")


def start_zone_editor(d: GameSession, editor: ZoneEditor, number: int) -> None:
    """The end of do_oasis_zedit(): the room's commands and the zone's settings copied into the editor, and its menu."""
    g = d.world
    ch = editor.ch
    editor.room = room_vnum(number)
    if g.room(room_vnum(number)) is None:
        ch.send("That room does not exist.\r\n")
        d.olc = None
        return
    if not editor.setup():
        ch.send("This room's resets hold what zedit can't show as commands, so it can't edit them.\r\n")
        d.olc = None
        return
    editor.menu()
    editor.open(ConnectionState.ZEDIT)
    mudlog(
        g,
        LogLevel.COMPLETE,
        AdminLevel.IMMORTAL,
        True,
        f"OLC: {ch.display_name()} starts editing zone {nn(editor.zone).number} allowed zone "
        f"{raw_or_none(ch.olc_zone)}",
    )

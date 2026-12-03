"""What runs a script: a mob, an object or a room (PYTHON_PORT.md §8.9). Each kind answers the same questions its own
way, as mixins the entity classes inherit (Character, ObjectTemplate, Room), so the script engine asks the owner
instead of testing which kind it is.

A mixin's methods annotate self as the class it serves, which pyright allows only with reportGeneralTypeIssues off
here (as for the Character mixins)."""

# pyright: reportGeneralTypeIssues=false

from __future__ import annotations

from typing import TYPE_CHECKING, Any, ClassVar, Protocol

from dbat.consts import AdminLevel, LogLevel, ScriptType
lazy from dbat.util.log import mud_log, mudlog
lazy from dbat.vnum import raw_or_none

if TYPE_CHECKING:
    from dbat.dg.fields import FieldReader, FieldTable
    from dbat.dg.scripts import Scripts
    from dbat.dg.triggers import TriggerPrototype
    from dbat.dg.uids import OwnerKind
    from dbat.entities import Character, Object, ObjectTemplate, Room
    from dbat.structs import GameWorld
    from dbat.vnum import room_vnum, trig_vnum

__all__ = ["CharacterOwner", "ObjectOwner", "RoomOwner", "ScriptOwner"]


class ScriptOwner(Protocol):
    """What the script engine asks of whatever runs a script."""

    __slots__ = ()

    def trigger_kind(self) -> ScriptType: ...
    def owner_kind(self) -> OwnerKind: ...
    def script_room(self) -> room_vnum | None: ...
    def script_label(self) -> tuple[str, int]: ...
    def execute_command(self, line: str) -> None: ...
    def find_for_script(self, name: str) -> Character | Object | Room | None: ...
    def script_field(self, name: str, arg: str, reader: FieldReader) -> str: ...


class _HasScripts:
    """What every owner kind shares: its scripts, and its script fields."""

    __slots__ = ()

    SCRIPT_FIELDS: ClassVar[FieldTable[Any]]  # filled by dbat.dg.fields.character, object and room

    def script_field(self, name: str, arg: str, reader: FieldReader) -> str:
        """%x.name(arg)%: the field name of this character, object or room, given arg ("" for none), as reader's
        script reads it. A field with an argument may change it (%actor.gold(10)%). Not a field: one of its global
        variables, or "" (logged)."""
        from dbat.dg.fields import read_field

        return read_field(self, name, arg, reader)

    @property
    def scripts(self: Character | Object | Room) -> Scripts:
        """Its triggers (a view: see dbat.dg.scripts.Scripts)."""
        from dbat.dg.scripts import Scripts

        return Scripts(self)


class CharacterOwner(_HasScripts):
    """A mob running a script."""

    __slots__ = ()

    def take_prototype_trigger(self: Character, trigger: TriggerPrototype) -> None:
        """A "T" line read: nothing more (its triggers come with each copy made of the prototype)."""

    def trigger_kind(self: Character) -> ScriptType:
        return ScriptType.MOB

    def owner_kind(self: Character) -> OwnerKind:
        from dbat.dg.uids import OwnerKind

        return OwnerKind.mob

    def script_room(self: Character) -> room_vnum | None:
        """The room the script is in."""
        return self.in_room

    def script_label(self: Character) -> tuple[str, int]:
        """The name and number a log gives the owner by."""
        return self.display_name(), raw_or_none(self.mob_vnum())

    def script_description(self: Character) -> str:
        """What a builder is told the script is on."""
        from dbat.util.formatting import str_format

        return str_format("mob '{}' #{:d} uid {:d} in room {:d}", self.display_name(), raw_or_none(self.mob_vnum()),
                          self.id, raw_or_none(self.in_room))  # fmt: skip

    def execute_command(self: Character, line: str) -> None:
        """Runs a line as the character's command, as if typed: command triggers, specials and the checks first.
        (Objects and rooms have the same method, for the script commands they run.)"""
        from dbat.commands.interpreter import command_interpreter

        command_interpreter(self.world, self, line)

    def find_for_script(self: Character, name: str) -> Character | Object | Room | None:
        """What a script of this mob finds by name: worn, carried, in the room, then anywhere."""
        from dbat.dg import uids as F

        g = self.world
        room = g.rooms.find(self.in_room) if self.in_room is not None else None
        for found in (
            lambda: F.get_object_in_equip(g, self, name),
            lambda: F.find_in_list(g, name, self.carrying),
            lambda: F.get_char_in_room(g, room, name) if self.in_room is not None else None,
            lambda: F.find_in_list(g, name, room.contents) if room is not None else None,
            lambda: F.find_character_anywhere(g, name),
            lambda: F.find_object_anywhere(g, name),
            lambda: F.find_room(g, name),
        ):
            what = found()
            if what is not None:
                return what
        return None

    def makeuid_character(self: Character, name: str) -> Character | None:
        """makeuid mob: someone the mob sees in its room."""
        from dbat.systems.search import get_char_room_vis, search_target

        return get_char_room_vis(self.world, self, search_target(name))

    def makeuid_object(self: Character, name: str) -> Object | None:
        """makeuid obj: something the mob carries, then in its room (the second search reads the name as the first
        left it)."""
        from dbat.systems.search import get_obj_in_list_vis, search_target

        g = self.world
        t = search_target(name)
        o = get_obj_in_list_vis(g, self, t, self.carrying)
        if o is None:
            room = g.rooms.find(self.in_room) if self.in_room is not None else None
            if room is not None:
                o = get_obj_in_list_vis(g, self, search_target(t.name), room.contents)
        return o

    def may_pick_randomly(self: Character, who: Character) -> bool:
        """%random.char%: someone else the mob sees."""
        from dbat.dg.dispatch import Gods, is_valid_target

        return who is not self and is_valid_target(self.world, who, Gods.allow) and self.can_see(who)

    def log_missing_trigger(self: Character, vnum: trig_vnum) -> None:
        """A trigger of its prototype's that no longer exists."""
        g = self.world
        index = g.mob_prototypes.find(self.nr) if self.nr is not None else None
        assert index is not None
        mudlog(
            g,
            LogLevel.BRIEF,
            AdminLevel.BUILDER,
            True,
            "SYSERR: trigger #{:d} non-existant, for mob #{:d}",
            vnum,
            index.vnum,
        )

    def log_missing_prototype_trigger(self: Character, vnum: trig_vnum) -> None:
        """A "T <vnum>" line of the mob file naming no trigger."""
        mudlog(self.world, LogLevel.BRIEF, AdminLevel.BUILDER, True,
               "SYSERR: dg_read_trigger: Trigger vnum #{:d} asked for but non-existant! (mob: {} - {:d})",
               vnum, self.name, raw_or_none(self.nr))  # fmt: skip

    def cast_origin(self: Character, g: GameWorld) -> tuple[Character | None, Room | None]:
        """dg_cast's caster, or the room a stand-in caster is made in: the mob itself."""
        return self, None

    def stand_in_caster_name(self: Character) -> str | None:
        return None


class ObjectOwner(_HasScripts):
    """An object running a script (and, as a world file is read, a prototype taking its "T" lines)."""

    __slots__ = ()

    def take_prototype_trigger(self: ObjectTemplate, trigger: TriggerPrototype) -> None:
        """A "T" line read: nothing more (its triggers come with each copy made of the prototype)."""

    def trigger_kind(self: ObjectTemplate) -> ScriptType:
        return ScriptType.OBJECT

    def owner_kind(self: Object) -> OwnerKind:
        from dbat.dg.uids import OwnerKind

        return OwnerKind.obj

    def script_room(self: Object) -> room_vnum | None:
        """The room it's in, or the room of whoever has it, or of what holds it."""
        from dbat.dg.diagnostics import obj_room

        return obj_room(self)

    def script_label(self: Object) -> tuple[str, int]:
        return self.short_description, raw_or_none(self.item_number)

    def script_description(self: Object) -> str:
        from dbat.dg.diagnostics import obj_room
        from dbat.entities.objects import obj_get_vnum
        from dbat.util.formatting import str_format

        vnum = raw_or_none(obj_get_vnum(self.world, self))
        return str_format("obj '{}' #{:d} uid {:d} in room {:d}", self.short_description, vnum, self.id,
                          raw_or_none(obj_room(self)))  # fmt: skip

    def execute_command(self: Object, line: str) -> None:
        """Runs a line as the object's script command (oecho, oforce, ...)."""
        from dbat.dg.commands.tables import obj_command_interpreter

        obj_command_interpreter(self.world, self, line)

    def find_for_script(self: Object, name: str) -> Character | Object | Room | None:
        from dbat.dg import uids as F

        g = self.world
        return F.get_char_by_obj(g, self, name) or F.get_obj_by_obj(g, self, name) or F.find_room(g, name)

    def makeuid_character(self: Object, name: str) -> Character | None:
        from dbat.dg import uids as F

        return F.get_char_near_obj(self.world, self, name)

    def makeuid_object(self: Object, name: str) -> Object | None:
        from dbat.dg import uids as F

        return F.get_obj_near_obj(self.world, self, name)

    def may_pick_randomly(self: Object, who: Character) -> bool:
        from dbat.dg.dispatch import Gods, is_valid_target

        return is_valid_target(self.world, who, Gods.allow)

    def log_missing_trigger(self: Object, vnum: trig_vnum) -> None:
        g = self.world
        oindex = g.object_prototypes.find(self.item_number) if self.item_number is not None else None
        assert oindex is not None
        mud_log("SYSERR: trigger #{:d} non-existant, for obj #{:d}", vnum, oindex.vnum)

    def log_missing_prototype_trigger(self: ObjectTemplate, vnum: trig_vnum) -> None:
        mudlog(self.world, LogLevel.BRIEF, AdminLevel.BUILDER, True,
               "SYSERR: Trigger vnum #{:d} asked for but non-existant! (Object: {} - {:d})",
               vnum, self.short_description, raw_or_none(self.item_number))  # fmt: skip

    def cast_origin(self: Object, g: GameWorld) -> tuple[Character | None, Room | None]:
        """A stand-in caster, made in the object's room."""
        from dbat.dg.diagnostics import obj_room

        r = obj_room(self)
        return None, g.rooms.find(r) if r is not None else None

    def stand_in_caster_name(self: Object) -> str | None:
        """The stand-in caster takes the object's name."""
        return self.short_description


class RoomOwner(_HasScripts):
    """A room running a script."""

    __slots__ = ()

    def take_prototype_trigger(self: Room, trigger: TriggerPrototype) -> None:
        """A "T" line read: the trigger attaches now (a room is its own instance)."""
        self.scripts.attach(trigger.spawn())

    def trigger_kind(self: Room) -> ScriptType:
        return ScriptType.ROOM

    def owner_kind(self: Room) -> OwnerKind:
        from dbat.dg.uids import OwnerKind

        return OwnerKind.room

    def script_room(self: Room) -> room_vnum | None:
        return self.number

    def script_label(self: Room) -> tuple[str, int]:
        return self.name, self.number.value

    def script_description(self: Room) -> str:
        from dbat.util.formatting import str_format

        return str_format("room '{}' #{:d}", self.name, self.number)

    def execute_command(self: Room, line: str) -> None:
        """Runs a line as the room's script command (wecho, wforce, ...)."""
        from dbat.dg.commands.tables import wld_command_interpreter

        wld_command_interpreter(self.world, self, line)

    def find_for_script(self: Room, name: str) -> Character | Object | Room | None:
        from dbat.dg import uids as F

        g = self.world
        return F.get_char_by_room(g, self, name) or F.get_obj_by_room(g, self, name) or F.find_room(g, name)

    def makeuid_character(self: Room, name: str) -> Character | None:
        from dbat.dg import uids as F

        return F.get_char_in_room(self.world, self, name)

    def makeuid_object(self: Room, name: str) -> Object | None:
        from dbat.dg import uids as F

        return F.get_obj_in_room(self.world, self, name)

    def may_pick_randomly(self: Room, who: Character) -> bool:
        from dbat.dg.dispatch import Gods, is_valid_target

        return is_valid_target(self.world, who, Gods.allow)

    def log_missing_trigger(self: Room, vnum: trig_vnum) -> None:
        mudlog(
            self.world,
            LogLevel.BRIEF,
            AdminLevel.BUILDER,
            True,
            "SYSERR: trigger #{:d} non-existant, for room #{:d}",
            vnum,
            self.number,
        )

    def log_missing_prototype_trigger(self: Room, vnum: trig_vnum) -> None:
        mudlog(self.world, LogLevel.BRIEF, AdminLevel.BUILDER, True,
               "SYSERR: dg_read_trigger: Trigger vnum #{:d} asked for but non-existant! (room:{:d})",
               vnum, self.number)  # fmt: skip

    def cast_origin(self: Room, g: GameWorld) -> tuple[Character | None, Room | None]:
        """A stand-in caster, made here."""
        return None, self

    def stand_in_caster_name(self: Room) -> str | None:
        return "The gods"

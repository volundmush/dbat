"""What runs a script: a mob, an object or a room (PORT_HISTORY.md §8.9). Each kind answers the same questions its own
way, as mixins the entity classes inherit (Character, ObjectTemplate, Room), so the script engine asks the owner
instead of testing which kind it is.

A mixin's methods annotate self as the class it serves, which pyright allows only with reportGeneralTypeIssues off
here (as for the Character mixins)."""

# pyright: reportGeneralTypeIssues=false

from __future__ import annotations

from typing import TYPE_CHECKING, Any, ClassVar, Protocol

from dbat.consts import AdminLevel, LogLevel, ScriptType
from dbat.entities.location import Location
lazy from dbat.util.log import mud_log, mudlog
lazy from dbat.vnum import raw_or_none

if TYPE_CHECKING:
    from dbat.dg.fields import FieldReader, FieldTable
    from dbat.dg.scripts import Scripts
    from dbat.dg.triggers import TriggerPrototype
    from dbat.dg.uids import OwnerKind
    from dbat.entities import Character, Object, ObjectTemplate, Room
    from dbat.entities.areas import Tile
    from dbat.entities.place import Place
    from dbat.vnum import trig_vnum

__all__ = ["CharacterOwner", "ObjectOwner", "PlaceOwner", "RoomOwner", "ScriptOwner", "TileOwner"]


class ScriptOwner(Protocol):
    """What the script engine asks of whatever runs a script."""

    __slots__ = ()

    def trigger_kind(self) -> ScriptType: ...
    def owner_kind(self) -> OwnerKind: ...
    def owner_uid(self) -> int | str: ...
    def script_room(self) -> Location: ...
    def script_label(self) -> tuple[str, int]: ...
    def execute_command(self, line: str) -> None: ...
    def find_for_script(self, name: str) -> Character | Object | Place | None: ...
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

    def owner_uid(self: Character | Object | Room) -> int | str:
        """Its UID, as a script's error context names it."""
        return self.uid

    @property
    def scripts(self: Character | Object | Place) -> Scripts:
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

    def script_room(self: Character) -> Location:
        """Where the script is."""
        return self.location

    def script_label(self: Character) -> tuple[str, int]:
        """The name and number a log gives the owner by."""
        return self.display_name(), raw_or_none(self.mob_vnum())

    def script_description(self: Character) -> str:
        """What a builder is told the script is on."""

        return (
            f"mob '{self.display_name()}' #{raw_or_none(self.mob_vnum())} uid {self.id} in room {self.location.shown}"
        )

    def execute_command(self: Character, line: str) -> None:
        """Runs a line as the character's command, as if typed: command triggers, specials and the checks first.
        (Objects and rooms have the same method, for the script commands they run.)"""
        from dbat.commands.interpreter import command_interpreter

        command_interpreter(self, line)

    def find_for_script(self: Character, name: str) -> Character | Object | Place | None:
        """What a script of this mob finds by name: worn, carried, in the room, then anywhere."""
        from dbat.dg import uids as F

        g = self.world
        room = self.location.place
        for found in (
            lambda: F.get_object_in_equip(self, name),
            lambda: F.find_in_list(g, name, self.carrying),
            lambda: F.get_char_in_room(g, room, name) if self.location else None,
            lambda: F.find_in_list(g, name, self.location.contents_ids),
            lambda: g.find_character(name),
            lambda: g.find_object(name),
            lambda: g.find_script_place(name),
        ):
            what = found()
            if what is not None:
                return what
        return None

    def makeuid_character(self: Character, name: str) -> Character | None:
        """makeuid mob: someone the mob sees in its room."""
        from dbat.systems.search import SearchTarget, get_char_room_vis

        return get_char_room_vis(self, SearchTarget(name))

    def makeuid_object(self: Character, name: str) -> Object | None:
        """makeuid obj: something the mob carries, then in its room (the second search reads the name as the first
        left it)."""
        from dbat.systems.search import SearchTarget, get_obj_in_list_vis

        t = SearchTarget(name)
        o = get_obj_in_list_vis(self, t, self.carrying)
        if o is None:
            o = get_obj_in_list_vis(self, SearchTarget(t.name), self.location.contents_ids)
        return o

    def may_pick_randomly(self: Character, who: Character) -> bool:
        """%random.char%: someone else the mob sees."""
        from dbat.dg.dispatch import Gods, is_valid_target

        return who is not self and is_valid_target(who, Gods.allow) and self.can_see(who)

    def log_missing_trigger(self: Character, vnum: trig_vnum) -> None:
        """A trigger of its prototype's that no longer exists."""
        g = self.world
        index = g.mob_prototypes.find(self.nr) if self.nr is not None else None
        assert index is not None
        mudlog(
            g, LogLevel.BRIEF, AdminLevel.BUILDER, True, f"SYSERR: trigger #{vnum} non-existent, for mob #{index.vnum}"
        )

    def log_missing_prototype_trigger(self: Character, vnum: trig_vnum) -> None:
        """A "T <vnum>" line of the mob file naming no trigger."""
        mudlog(
            self.world,
            LogLevel.BRIEF,
            AdminLevel.BUILDER,
            True,
            f"SYSERR: dg_read_trigger: Trigger vnum #{vnum} asked for but non-existent! (mob: {self.name} - "
            f"{raw_or_none(self.nr)})",
        )

    def cast_origin(self: Character) -> tuple[Character | None, Place | None]:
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

    def script_room(self: Object) -> Location:
        """Where it is, or where whoever has it is, or what holds it."""
        from dbat.dg.diagnostics import obj_room

        return obj_room(self)

    def script_label(self: Object) -> tuple[str, int]:
        return self.short_description, raw_or_none(self.item_number)

    def script_description(self: Object) -> str:
        from dbat.dg.diagnostics import obj_room

        vnum = raw_or_none(self.item_number)
        return f"obj '{self.short_description}' #{vnum} uid {self.id} in room {raw_or_none(obj_room(self).vnum)}"

    def execute_command(self: Object, line: str) -> None:
        """Runs a line as the object's script command (oecho, oforce, ...)."""
        from dbat.dg.commands.tables import obj_command_interpreter

        obj_command_interpreter(self, line)

    def find_for_script(self: Object, name: str) -> Character | Object | Place | None:
        from dbat.dg import uids as F

        g = self.world
        return F.get_char_by_obj(self, name) or F.get_obj_by_obj(self, name) or g.find_script_place(name)

    def makeuid_character(self: Object, name: str) -> Character | None:
        from dbat.dg import uids as F

        return F.get_char_near_obj(self, name)

    def makeuid_object(self: Object, name: str) -> Object | None:
        from dbat.dg import uids as F

        return F.get_obj_near_obj(self, name)

    def may_pick_randomly(self: Object, who: Character) -> bool:
        from dbat.dg.dispatch import Gods, is_valid_target

        return is_valid_target(who, Gods.allow)

    def log_missing_trigger(self: Object, vnum: trig_vnum) -> None:
        g = self.world
        oindex = g.object_prototypes.find(self.item_number) if self.item_number is not None else None
        assert oindex is not None
        mud_log(f"SYSERR: trigger #{vnum} non-existent, for obj #{oindex.vnum}")

    def log_missing_prototype_trigger(self: ObjectTemplate, vnum: trig_vnum) -> None:
        mudlog(
            self.world,
            LogLevel.BRIEF,
            AdminLevel.BUILDER,
            True,
            f"SYSERR: Trigger vnum #{vnum} asked for but non-existent! (Object: {self.short_description} - "
            f"{raw_or_none(self.item_number)})",
        )

    def cast_origin(self: Object) -> tuple[Character | None, Place | None]:
        """A stand-in caster, made in the object's room (or on its tile)."""
        from dbat.dg.diagnostics import obj_room

        return None, obj_room(self).place

    def stand_in_caster_name(self: Object) -> str | None:
        """The stand-in caster takes the object's name."""
        return self.short_description


class PlaceOwner(_HasScripts):
    """A room or a tile running a script: what they do alike (RoomOwner and TileOwner have the rest)."""

    __slots__ = ()

    def trigger_kind(self: Place) -> ScriptType:
        return ScriptType.ROOM

    def script_room(self: Place) -> Location:
        return self.location

    def execute_command(self: Place, line: str) -> None:
        """Runs a line as the place's script command (wecho, wforce, ...)."""
        from dbat.dg.commands.tables import wld_command_interpreter

        wld_command_interpreter(self, line)

    def find_for_script(self: Place, name: str) -> Character | Object | Place | None:
        from dbat.dg import uids as F

        g = self.world
        return F.get_char_by_room(self, name) or F.get_obj_by_room(self, name) or g.find_script_place(name)

    def makeuid_character(self: Place, name: str) -> Character | None:
        from dbat.dg import uids as F

        return F.get_char_in_room(self.world, self, name)

    def makeuid_object(self: Place, name: str) -> Object | None:
        from dbat.dg import uids as F

        return F.get_obj_in_room(self, name)

    def may_pick_randomly(self: Place, who: Character) -> bool:
        from dbat.dg.dispatch import Gods, is_valid_target

        return is_valid_target(who, Gods.allow)

    def stand_in_caster_name(self: Place) -> str | None:
        return "The gods"


class RoomOwner(PlaceOwner):
    """A room running a script."""

    __slots__ = ()

    def take_prototype_trigger(self: Room, trigger: TriggerPrototype) -> None:
        """A "T" line read: the trigger attaches now (a room is its own instance)."""
        self.scripts.attach(trigger.spawn())

    def owner_kind(self: Room) -> OwnerKind:
        from dbat.dg.uids import OwnerKind

        return OwnerKind.room

    def script_label(self: Room) -> tuple[str, int]:
        return self.name, self.number.value

    def script_description(self: Room) -> str:

        return f"room '{self.name}' #{self.number}"

    def log_missing_trigger(self: Room, vnum: trig_vnum) -> None:
        mudlog(
            self.world,
            LogLevel.BRIEF,
            AdminLevel.BUILDER,
            True,
            f"SYSERR: trigger #{vnum} non-existent, for room #{self.number}",
        )

    def log_missing_prototype_trigger(self: Room, vnum: trig_vnum) -> None:
        mudlog(
            self.world,
            LogLevel.BRIEF,
            AdminLevel.BUILDER,
            True,
            f"SYSERR: dg_read_trigger: Trigger vnum #{vnum} asked for but non-existent! (room:{self.number})",
        )

    def cast_origin(self: Room) -> tuple[Character | None, Place | None]:
        """A stand-in caster, made here."""
        return None, self


class TileOwner(PlaceOwner):
    """A tile running a script (its triggers are its override's: see TileOverride)."""

    __slots__ = ()

    def owner_kind(self: Tile) -> OwnerKind:
        from dbat.dg.uids import OwnerKind

        return OwnerKind.place

    def owner_uid(self: Tile) -> int | str:
        return str(self.location)

    def script_label(self: Tile) -> tuple[str, int]:
        """(-1: the number of no room.)"""
        return self.name, -1

    def script_description(self: Tile) -> str:
        return f"tile '{self.name}' {self.location}"

    def log_missing_trigger(self: Tile, vnum: trig_vnum) -> None:
        mudlog(
            self.world,
            LogLevel.BRIEF,
            AdminLevel.BUILDER,
            True,
            f"SYSERR: trigger #{vnum} non-existent, for tile {self.location}",
        )

    def cast_origin(self: Tile) -> tuple[Character | None, Place | None]:
        """A stand-in caster, made here."""
        return None, self

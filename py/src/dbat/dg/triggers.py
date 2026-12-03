"""Triggers: the prototypes the world files define (TriggerPrototype, in world.trigger_prototypes), the instances
spawned from them onto mobs, objects and rooms (Trigger), and a prototype's "T <vnum>" lines."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from dbat.consts import AdminLevel, LogLevel, ScriptType
from dbat.dg.program import Program
from dbat.dg.variables import Variables
from dbat.vnum import trig_vnum
lazy from dbat.io.reader import fields
lazy from dbat.util.log import mud_log, mudlog

if TYPE_CHECKING:
    from dbat.dg.scheduler import Event
    from dbat.entities import Character, Object, ObjectTemplate, Room
    from dbat.structs import GameWorld

__all__ = ["Trigger", "TriggerPrototype", "TriggerTemplate", "owner_type", "read_trigger_line"]

type owner_ptr = Character | Object | Room


@dataclass(slots=True, eq=False)
class TriggerTemplate:
    """What a trigger prototype and its instances share: its name, types and compiled script."""

    attach_type: ScriptType = ScriptType.MOB
    data_type: int = 0
    name: str = ""
    trigger_type: int = 0
    program: Program | None = None
    narg: int = 0
    arglist: str = ""
    # its script's errors logged, as it was asked to run (on the prototype, once for all its instances)
    refusal_logged: bool = False

    def counted_as(self) -> TriggerPrototype | None:
        """The prototype whose instance this counts as (and whose vnum it reports)."""
        raise NotImplementedError

    def copy_from(self, source: TriggerTemplate) -> None:
        """source's name, types and script (shared: the program is never changed in place, as the C++'s shared_ptr
        isn't), and the prototype it counts as. A source with no name gives "unnamed trigger", logged."""
        self.attach_type = source.attach_type
        self.data_type = source.data_type
        if source.name:
            self.name = source.name
        else:
            self.name = "unnamed trigger"
            counted = source.counted_as()
            mud_log("Trigger with no name! ({:d})", counted.vnum.value if counted is not None else -1)
        self.trigger_type = source.trigger_type
        self.program = source.program
        self.narg = source.narg
        self.arglist = source.arglist
        self._count_as(source.counted_as())

    def _count_as(self, proto: TriggerPrototype | None) -> None:
        raise NotImplementedError


@dataclass(slots=True, eq=False)
class TriggerPrototype(TriggerTemplate):
    """A trigger as the world files (or trigedit) define it: world.trigger_prototypes[vnum]."""

    vnum: trig_vnum = trig_vnum(0)
    number: int = 0  # how many of its instances are in the game
    # quirk: once trigedit saves this trigger from a copy of trigger Y (its "copy" menu item), its new instances count
    # as Y's and report Y's vnum, as the C++'s copied index made them; None for itself
    instances_of: TriggerPrototype | None = None

    def counted_as(self) -> TriggerPrototype | None:
        return self.instances_of if self.instances_of is not None else self

    def _count_as(self, proto: TriggerPrototype | None) -> None:
        self.instances_of = proto if proto is not self else None

    def spawn(self) -> Trigger:
        """A new instance, not yet attached to anything."""
        trig = Trigger()
        trig.copy_from(self)
        self.number += 1
        return trig


@dataclass(slots=True, eq=False)
class Trigger(TriggerTemplate):
    """A trigger on a mob, object or room: its prototype's script, run with its own state and variables."""

    prototype: TriggerPrototype | None = None  # (trigedit's working copy has none until it is first saved)
    run: object | None = None  # dg::run_state
    wait_event: Event | None = None
    purged: bool = False
    var_list: Variables = field(default_factory=lambda: Variables())
    # what followed it when it left its script: a walk of the triggers in progress goes on from there (quirk: as
    # the C++'s linked list did, where a removed trigger kept its next pointer, into triggers removed with it)
    removed_next: Trigger | None = None
    id: int = 0
    extracted: bool = False
    owner_gone: bool = False

    def counted_as(self) -> TriggerPrototype | None:
        return self.prototype

    def _count_as(self, proto: TriggerPrototype | None) -> None:
        self.prototype = proto

    def vnum(self) -> trig_vnum:
        """Its prototype's vnum."""
        assert self.prototype is not None
        return self.prototype.vnum


def owner_type(owner: owner_ptr | ObjectTemplate) -> ScriptType:
    """owner.trigger_kind()."""
    return owner.trigger_kind()


def read_trigger_line(g: GameWorld, line: str, proto: Character | ObjectTemplate | Room) -> None:
    """A prototype's "T <vnum>" line: the trigger added to its proto_script, and a room's attached at once."""
    type_ = owner_type(proto)
    f = fields(line)
    f.word("", 7)
    vnum = f.number_vnum(trig_vnum, trig_vnum(0))
    if f.count != 2:
        if type_ == ScriptType.OBJECT:
            mudlog(
                g,
                LogLevel.BRIEF,
                AdminLevel.BUILDER,
                True,
                "SYSERR: dg_obj_trigger() : Error assigning trigger! - Line was:\n  {}",
                line,
            )
        else:
            mudlog(
                g, LogLevel.BRIEF, AdminLevel.BUILDER, True, "SYSERR: Error assigning trigger! - Line was\n  {}", line
            )
        return

    trigger = g.trigger_prototypes.find(vnum)
    if trigger is None:
        proto.log_missing_prototype_trigger(vnum)
        return

    proto.proto_script.append(vnum)
    proto.take_prototype_trigger(trigger)

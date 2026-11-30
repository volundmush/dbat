"""Triggers on the world's prototypes, as libs/dbat/src/dg/dg_db_scripts.cpp: so far what loading uses."""

from __future__ import annotations

from dbat.consts import ADMLVL_BUILDER, LOG_BRF, MOB_TRIGGER, OBJ_TRIGGER, WLD_TRIGGER
from dbat.dg.dg_handler import dg_ensure_script
from dbat.dg.dg_scripts import find_trigger
from dbat.dg.dg_wizcmd import add_trigger
from dbat.entities import Character, Object, ObjectTemplate, Room
from dbat.io.reader import fields
from dbat.structs import GameWorld, Trigger, trig_index_data
from dbat.util.log import mud_log, mudlog
from dbat.vnum import raw_or_none, trig_vnum

__all__ = ["assign_triggers", "dg_attach_proto_trigger", "owner_type", "read_trigger", "trig_data_copy"]

type owner_ptr = Character | Object | Room


def owner_type(owner: owner_ptr | ObjectTemplate) -> int:
    """MOB_TRIGGER, OBJ_TRIGGER or WLD_TRIGGER, as the owner is a character, an object or a room."""
    if isinstance(owner, Character):
        return MOB_TRIGGER
    if isinstance(owner, ObjectTemplate):  # an object, or (as a world file is read) a prototype
        return OBJ_TRIGGER
    return WLD_TRIGGER


def trig_data_copy(this: Trigger, trg: Trigger) -> None:
    """this made a fresh copy of trg (its run state, variables and links left empty)."""
    this.index = trg.index
    this.attach_type = trg.attach_type
    this.data_type = trg.data_type
    if trg.name:
        this.name = trg.name
    else:
        this.name = "unnamed trigger"
        mud_log("Trigger with no name! ({:d})", trg.index.vnum.value if trg.index is not None else -1)
    this.trigger_type = trg.trigger_type
    this.program = trg.program  # shared with the prototype, as the C++'s shared_ptr is
    this.narg = trg.narg
    this.arglist = trg.arglist


def read_trigger(g: GameWorld, nr: trig_index_data | None) -> Trigger | None:
    """A new instance of the trigger nr is the index entry of."""
    if nr is None or nr.proto is None:
        return None
    trig = Trigger()
    trig_data_copy(trig, nr.proto)
    nr.number += 1
    return trig


def dg_attach_proto_trigger(g: GameWorld, line: str, proto: Character | ObjectTemplate | Room) -> None:
    """A prototype's "T <vnum>" line: the trigger added to its proto_script, and a room's attached at once."""
    type_ = owner_type(proto)
    f = fields(line)
    f.word("", 7)
    vnum = f.number_vnum(trig_vnum, trig_vnum(0))
    if f.count != 2:
        if type_ == OBJ_TRIGGER:
            mudlog(
                g,
                LOG_BRF,
                ADMLVL_BUILDER,
                True,
                "SYSERR: dg_obj_trigger() : Error assigning trigger! - Line was:\n  {}",
                line,
            )
        else:
            mudlog(g, LOG_BRF, ADMLVL_BUILDER, True, "SYSERR: Error assigning trigger! - Line was\n  {}", line)
        return

    rnum = find_trigger(g, vnum)
    if rnum is None:
        if isinstance(proto, Character):
            mudlog(g, LOG_BRF, ADMLVL_BUILDER, True,
                   "SYSERR: dg_read_trigger: Trigger vnum #{:d} asked for but non-existant! (mob: {} - {:d})",
                   vnum, proto.name, raw_or_none(proto.nr))  # fmt: skip
        elif isinstance(proto, Room):
            mudlog(g, LOG_BRF, ADMLVL_BUILDER, True,
                   "SYSERR: dg_read_trigger: Trigger vnum #{:d} asked for but non-existant! (room:{:d})",
                   vnum, proto.number)  # fmt: skip
        else:
            mudlog(g, LOG_BRF, ADMLVL_BUILDER, True,
                   "SYSERR: Trigger vnum #{:d} asked for but non-existant! (Object: {} - {:d})",
                   vnum, proto.short_description, raw_or_none(proto.item_number))  # fmt: skip
        return

    proto.proto_script.append(vnum)
    if isinstance(proto, Room):
        trig = read_trigger(g, rnum)
        assert trig is not None
        proto.script = dg_ensure_script(proto.script)
        add_trigger(g, proto.script, trig, -1)


def assign_triggers(g: GameWorld, i: owner_ptr) -> None:
    """A new instance's triggers, from its proto_script: each attached, or logged if it no longer exists."""
    for vnum in i.proto_script:
        rnum = find_trigger(g, vnum)
        if rnum is not None:
            trig = read_trigger(g, rnum)
            assert trig is not None
            i.script = dg_ensure_script(i.script)
            add_trigger(g, i.script, trig, -1)
            continue
        if isinstance(i, Character):
            index = g.mob_prototypes.find(i.nr) if i.nr is not None else None
            assert index is not None
            mudlog(g, LOG_BRF, ADMLVL_BUILDER, True, "SYSERR: trigger #{:d} non-existant, for mob #{:d}",
                   vnum, index.vnum)  # fmt: skip
        elif isinstance(i, Object):
            oindex = g.object_prototypes.find(i.item_number) if i.item_number is not None else None
            assert oindex is not None
            mud_log("SYSERR: trigger #{:d} non-existant, for obj #{:d}", vnum, oindex.vnum)
        else:
            mudlog(g, LOG_BRF, ADMLVL_BUILDER, True, "SYSERR: trigger #{:d} non-existant, for room #{:d}",
                   vnum, i.number)  # fmt: skip

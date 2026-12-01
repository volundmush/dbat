"""Triggers on the world's prototypes, as libs/dbat/src/dg/dg_db_scripts.cpp: so far what loading uses."""

from __future__ import annotations

from dbat.consts import ADMLVL_BUILDER, LOG_BRF, OBJ_TRIGGER
from dbat.dg.language import find_trigger
from dbat.entities import Character, Object, ObjectTemplate, Room
from dbat.io.reader import fields
from dbat.structs import GameWorld, Trigger, trig_index_data
from dbat.util.log import mud_log, mudlog
from dbat.vnum import trig_vnum

__all__ = ["owner_type", "read_trigger", "read_trigger_line", "trig_data_copy"]

type owner_ptr = Character | Object | Room


def owner_type(owner: owner_ptr | ObjectTemplate) -> int:
    """MOB_TRIGGER, OBJ_TRIGGER or WLD_TRIGGER: owner.trigger_kind()."""
    return owner.trigger_kind()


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


def read_trigger_line(g: GameWorld, line: str, proto: Character | ObjectTemplate | Room) -> None:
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
        proto.log_missing_prototype_trigger(vnum)
        return

    proto.proto_script.append(vnum)
    proto.take_prototype_trigger(rnum)

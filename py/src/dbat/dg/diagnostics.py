"""Script errors, as libs/dbat/src/dg/errors.cpp: what a running trigger logs, with where it was. Every message ends
with the context, as

  [trig #vnum 'name' instance #id, line N: text; on mob 'name' #vnum uid U in room R; actor 'name' uid A]

where the line is the one running, numbered as the script is written.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dbat.consts import AdminLevel
from dbat.net.output import write_to_output
from dbat.structs import descriptor_data
from dbat.util.formatting import Formattable, str_format
from dbat.util.log import mud_log

if TYPE_CHECKING:
    from dbat.dg.program import Line
    from dbat.dg.triggers import Trigger, TriggerTemplate
    from dbat.entities import Character, Object, Room
    from dbat.structs import GameWorld
    from dbat.vnum import room_vnum

__all__ = ["at_line", "begin", "context_text", "obj_room", "report_compile_errors", "script_log"]


def obj_room(obj: Object) -> room_vnum | None:
    """(dg_objcmd.cpp) The room obj is in, or the room of whoever has it, or of what holds it."""
    if obj.in_room is not None:
        return obj.in_room
    if obj.carried_by is not None:
        return obj.carried_by.in_room
    if obj.worn_by is not None:
        return obj.worn_by.in_room
    if obj.in_obj is not None:
        return obj_room(obj.in_obj)
    return None


def _find_actor(g: GameWorld, trig: Trigger) -> None:
    """The name of the trigger's actor, from its variable."""
    from dbat.dg.uids import Uid, UidKind

    actor = trig.var_list.find("actor")
    uid = Uid.parse(actor.value) if actor is not None and len(actor.value) >= 2 else None
    if uid is None:
        return
    ctx = g.dg_ctx
    ch = g.characters.find(uid.id) if uid.kind is UidKind.CHARACTER else None
    if ch is not None:
        ctx.actor = ch.display_name()
    else:
        obj = g.objects.find(uid.id) if uid.kind is UidKind.OBJECT else None
        if obj is None:
            return
        ctx.actor = obj.short_description
    ctx.actor_uid = uid.id


def begin(g: GameWorld, go: Character | Object | Room, trig: Trigger) -> None:
    """Starts g.dg_ctx describing trig's run on go."""
    from dbat.consts import WLD_TRIGGER
    from dbat.dg.triggers import owner_type
    from dbat.entities.room_utils import room_of
    from dbat.structs import dg_run_ctx

    ctx = g.dg_ctx = dg_run_ctx()
    ctx.active = True
    ctx.owner_type = owner_type(go)
    ctx.trig_vnum = trig.vnum().value
    ctx.trig_name = trig.name
    ctx.instance_id = trig.id
    ctx.room_vnum = -1
    _find_actor(g, trig)

    ctx.owner_name, ctx.owner_vnum = go.script_label()
    ctx.owner_uid = go.uid
    room = go.script_room()

    if ctx.owner_type == WLD_TRIGGER:
        ctx.room_vnum = ctx.owner_vnum
    elif room_of(g, room) is not None:
        assert room is not None
        ctx.room_vnum = room.value


def at_line(g: GameWorld, ln: Line) -> None:
    """The line the run is at, for the context."""
    g.dg_ctx.line_number = ln.number
    g.dg_ctx.line = ln.body()


_OWNER_TYPES = ("mob", "obj", "room")


def context_text(g: GameWorld) -> str:
    """ " [trig ... ]" describing the running trigger, or "" when none is."""
    ctx = g.dg_ctx
    if not ctx.active:
        return ""
    where = str_format(", line {:d}: {}", ctx.line_number, ctx.line) if ctx.line_number else ""
    actor = str_format("; actor '{}' uid {:d}", ctx.actor, ctx.actor_uid) if ctx.actor_uid else ""
    return str_format(
        " [trig #{:d} '{}' instance #{:d}{}; on {} '{}' #{:d} uid {:d} in room {:d}{}]",
        ctx.trig_vnum,
        ctx.trig_name,
        ctx.instance_id,
        where,
        _OWNER_TYPES[ctx.owner_type] if 0 <= ctx.owner_type <= 2 else "?",
        ctx.owner_name,
        ctx.owner_vnum,
        ctx.owner_uid,
        ctx.room_vnum,
        actor,
    )


def script_log(g: GameWorld, text: str, *args: Formattable) -> None:
    """Logs an error caused by a script to the system log, and tells the builders who are listening."""
    from dbat.consts import CON_PLAYING, LOG_NRM, PlayerFlag, PrefFlag

    if args:
        text = str_format(text, *args)
    ctx = context_text(g)
    mud_log("SCRIPT ERR: {}{}", text, ctx)
    for _, i in g.descriptors.visit():
        ch = i.character
        if i.connected != CON_PLAYING or ch is None or ch.player_specials is None:  # switch
            continue
        ps = ch.player_specials
        if ch.admlevel < AdminLevel.BUILDER or PlayerFlag.WRITING in ps.player_flags:
            continue
        if (1 if PrefFlag.LOG1 in ps.pref else 0) + (2 if PrefFlag.LOG2 in ps.pref else 0) < LOG_NRM:
            continue
        ch.send("@g[ {}{} ]\r\n@n", text, ctx)


def report_compile_errors(g: GameWorld, trig: TriggerTemplate, d: descriptor_data | None = None) -> None:
    """Logs why trig's script doesn't compile, a line per error, and tells d too if there is one (trigedit's
    builder)."""
    from dbat.dg.program import Program

    prog = trig.program
    assert isinstance(prog, Program)
    counted = trig.counted_as()
    vnum = counted.vnum.value if counted is not None else -1
    for e in prog.errors:
        ln = prog.lines[e.line]
        mud_log("SCRIPT ERR: {} [trig #{:d} '{}', line {:d}: {}]", e.message, vnum, trig.name, ln.number, ln.body())
        if d is not None:
            write_to_output(g, d, str_format("Error: line {:d}: {}\r\n", ln.number, e.message))
    if d is not None and not prog.runs():
        write_to_output(g, d, "This trigger will not run until its errors are fixed.\r\n")

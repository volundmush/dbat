"""Script errors, as libs/dbat/src/dg/errors.cpp: what a running trigger logs, with where it was. Every message ends
with the context, as

  [trig #vnum 'name' instance #id, line N: text; on mob 'name' #vnum uid U in room R; actor 'name' uid A]

where the line is the one running, numbered as the script is written.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dbat.consts import AdminLevel, ConnectionState, LogLevel, ScriptType
from dbat.entities.location import NOWHERE, Location
from dbat.util.log import log_level_of, mud_log
lazy from dbat.net.session import GameSession

if TYPE_CHECKING:
    from dbat.dg.program import Line
    from dbat.dg.triggers import Trigger, TriggerTemplate
    from dbat.entities import Character, Object
    from dbat.entities.place import Place
    from dbat.structs import GameWorld

__all__ = ["at_line", "begin", "context_text", "obj_room", "report_compile_errors", "script_log"]


def obj_room(obj: Object) -> Location:
    """(dg_objcmd.cpp) Where obj is, or where whoever has it is, or what holds it."""
    if obj.location:
        return obj.location
    if obj.carried_by is not None:
        return obj.carried_by.location
    if obj.worn_by is not None:
        return obj.worn_by.location
    if obj.in_obj is not None:
        return obj_room(obj.in_obj)
    return NOWHERE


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


def begin(go: Character | Object | Place, trig: Trigger) -> None:
    """Starts g.dg_ctx describing trig's run on go."""
    g = go.world
    from dbat.dg.triggers import owner_type
    from dbat.structs import RunContext

    ctx = g.dg_ctx = RunContext()
    ctx.active = True
    ctx.owner_type = owner_type(go)
    ctx.trig_vnum = trig.vnum().value
    ctx.trig_name = trig.name
    ctx.instance_id = trig.id
    ctx.room_vnum = -1
    _find_actor(g, trig)

    ctx.owner_name, ctx.owner_vnum = go.script_label()
    ctx.owner_uid = go.owner_uid()

    if ctx.owner_type == ScriptType.ROOM:
        ctx.room_vnum = ctx.owner_vnum
    elif (room := go.script_room().room) is not None:
        ctx.room_vnum = room.number.value


def at_line(g: GameWorld, ln: Line) -> None:
    """The line the run is at, for the context."""
    g.dg_ctx.line_number = ln.number
    g.dg_ctx.line = ln.body()


def context_text(g: GameWorld) -> str:
    """ " [trig ... ]" describing the running trigger, or "" when none is."""
    ctx = g.dg_ctx
    if not ctx.active:
        return ""
    where = f", line {ctx.line_number}: {ctx.line}" if ctx.line_number else ""
    actor = f"; actor '{ctx.actor}' uid {ctx.actor_uid}" if ctx.actor_uid else ""
    return (
        f" [trig #{ctx.trig_vnum} '{ctx.trig_name}' instance #{ctx.instance_id}{where}; on {ctx.owner_type.label} "
        f"'{ctx.owner_name}' #{ctx.owner_vnum} uid {ctx.owner_uid} in room {ctx.room_vnum}{actor}]"
    )


def script_log(g: GameWorld, text: str) -> None:
    """Logs an error caused by a script to the system log, and tells the builders who are listening."""
    from dbat.consts import PlayerFlag

    ctx = context_text(g)
    mud_log(f"SCRIPT ERR: {text}{ctx}")
    for _, i in g.descriptors.visit():
        ch = i.character
        if i.state != ConnectionState.PLAYING or ch is None or ch.player_specials is None:  # switch
            continue
        ps = ch.player_specials
        if ch.admlevel < AdminLevel.BUILDER or PlayerFlag.WRITING in ps.player_flags:
            continue
        if log_level_of(ps.pref) < LogLevel.NORMAL:
            continue
        ch.send(f"@g[ {text}{ctx} ]\r\n@n")


def report_compile_errors(trig: TriggerTemplate, d: GameSession | None = None) -> None:
    """Logs why trig's script doesn't compile, a line per error, and tells d too if there is one (trigedit's
    builder)."""
    from dbat.dg.program import Program

    prog = trig.program
    assert isinstance(prog, Program)
    counted = trig.counted_as()
    vnum = counted.vnum.value if counted is not None else -1
    for e in prog.errors:
        ln = prog.lines[e.line]
        mud_log(f"SCRIPT ERR: {e.message} [trig #{vnum} '{trig.name}', line {ln.number}: {ln.body()}]")
        if d is not None:
            d.send(f"Error: line {ln.number}: {e.message}\r\n")
    if d is not None and not prog.runs():
        d.send("This trigger will not run until its errors are fixed.\r\n")

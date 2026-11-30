"""Script errors, as libs/dbat/src/dg/errors.cpp: what a running trigger logs, with where it was. Every message ends
with the context, as

  [trig #vnum 'name' instance #id, line N: text; on mob 'name' #vnum uid U in room R; actor 'name' uid A]

where the line is the one running, numbered as the script is written.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dbat.net.output import write_to_output
from dbat.structs import descriptor_data
from dbat.util.formatting import Formattable, str_format
from dbat.util.log import mud_log

if TYPE_CHECKING:
    from dbat.dg.program import line
    from dbat.entities import Character, Object, Room
    from dbat.structs import GameWorld, Trigger
    from dbat.vnum import room_vnum

__all__ = ["dg_context", "dg_ctx_begin", "dg_ctx_set_line", "obj_room", "report_compile_errors", "script_log"]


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
    from dbat.consts import UID_CHAR
    from dbat.entities.accessors import char_by_id, obj_by_id
    from dbat.entities.character_utils import char_get_name
    from dbat.io.reader import c_atol

    actor = trig.var_list.find("actor")
    if actor is None or len(actor.value) < 2 or actor.value[0] != chr(UID_CHAR):
        return
    uid = c_atol(actor.value[1:])
    ctx = g.dg_ctx
    ch = char_by_id(g, uid)
    if ch is not None:
        ctx.actor = char_get_name(ch)
    else:
        obj = obj_by_id(g, uid)
        if obj is None:
            return
        ctx.actor = obj.short_description
    ctx.actor_uid = uid


def dg_ctx_begin(g: GameWorld, go: Character | Object | Room, trig: Trigger) -> None:
    """Starts g.dg_ctx describing trig's run on go."""
    from dbat.consts import ROOM_ID_BASE, WLD_TRIGGER
    from dbat.dg.dg_db_scripts import owner_type
    from dbat.dg.dg_scripts import trig_get_vnum
    from dbat.entities import Character, Object
    from dbat.entities.character_utils import char_get_mob_vnum, char_get_name
    from dbat.entities.room_utils import room_of
    from dbat.structs import dg_run_ctx
    from dbat.vnum import raw_or_none

    ctx = g.dg_ctx = dg_run_ctx()
    ctx.active = True
    ctx.owner_type = owner_type(go)
    ctx.trig_vnum = trig_get_vnum(g, trig).value
    ctx.trig_name = trig.name
    ctx.instance_id = trig.id
    ctx.room_vnum = -1
    _find_actor(g, trig)

    room = None
    if isinstance(go, Character):
        ctx.owner_name = char_get_name(go)
        ctx.owner_vnum = raw_or_none(char_get_mob_vnum(g, go))
        ctx.owner_uid = go.id
        room = go.in_room
    elif isinstance(go, Object):
        ctx.owner_name = go.short_description
        ctx.owner_vnum = raw_or_none(go.item_number)
        ctx.owner_uid = go.id
        room = obj_room(go)
    else:
        ctx.owner_name = go.name
        ctx.owner_vnum = go.number.value
        ctx.owner_uid = go.number.value + ROOM_ID_BASE

    if ctx.owner_type == WLD_TRIGGER:
        ctx.room_vnum = ctx.owner_vnum
    elif room_of(g, room) is not None:
        assert room is not None
        ctx.room_vnum = room.value


def dg_ctx_set_line(g: GameWorld, ln: line) -> None:
    """The line the run is at, for the context."""
    g.dg_ctx.line_number = ln.number
    g.dg_ctx.line = ln.body()


_OWNER_TYPES = ("mob", "obj", "room")


def dg_context(g: GameWorld) -> str:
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
    from dbat.consts import ADMLVL_BUILDER, CON_PLAYING, LOG_NRM, PlayerFlag, PrefFlag
    from dbat.entities.character_utils import send_to_char

    if args:
        text = str_format(text, *args)
    ctx = dg_context(g)
    mud_log("SCRIPT ERR: {}{}", text, ctx)
    for _, i in g.descriptors.visit():
        ch = i.character
        if i.connected != CON_PLAYING or ch is None or ch.player_specials is None:  # switch
            continue
        ps = ch.player_specials
        if ch.admlevel < ADMLVL_BUILDER or PlayerFlag.WRITING in ps.player_flags:
            continue
        if (1 if PrefFlag.LOG1 in ps.pref else 0) + (2 if PrefFlag.LOG2 in ps.pref else 0) < LOG_NRM:
            continue
        send_to_char(g, ch, "@g[ {}{} ]\r\n@n", text, ctx)


def report_compile_errors(g: GameWorld, trig: Trigger, d: descriptor_data | None = None) -> None:
    """Logs why trig's script doesn't compile, a line per error, and tells d too if there is one (trigedit's
    builder)."""
    from dbat.dg.program import program

    prog = trig.program
    assert isinstance(prog, program)
    vnum = trig.index.vnum.value if trig.index is not None else -1
    for e in prog.errors:
        ln = prog.lines[e.line]
        mud_log("SCRIPT ERR: {} [trig #{:d} '{}', line {:d}: {}]", e.message, vnum, trig.name, ln.number, ln.body())
        if d is not None:
            write_to_output(g, d, str_format("Error: line {:d}: {}\r\n", ln.number, e.message))
    if d is not None and not prog.runs():
        write_to_output(g, d, "This trigger will not run until its errors are fixed.\r\n")

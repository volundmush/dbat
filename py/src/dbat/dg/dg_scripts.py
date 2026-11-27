"""The scripts' running parts, as libs/dbat/src/dg/dg_scripts.cpp: the DG commands a script line runs (set, eval,
wait and the rest), the owner's own commands for every other line, waits, and the pulses' random and time checks.

(The loaders use find_trigger() and trig_get_vnum() from here, so the rest imports what it needs where it is used.)
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING

from dbat.structs import GameWorld, trig_data, trig_index_data
from dbat.vnum import trig_vnum

if TYPE_CHECKING:
    from dbat.dg.dg_db_scripts import owner_ptr
    from dbat.dg.run import _runner  # pyright: ignore[reportPrivateUsage]
    from dbat.structs import char_data, obj_data, room_data, script_data

__all__ = [
    "check_time_triggers",
    "command_call",
    "command_result",
    "find_trigger",
    "process_eval",
    "run_command",
    "schedule_wait",
    "script_trigger_check",
    "trig_get_vnum",
]


def find_trigger(g: GameWorld, vnum: trig_vnum) -> trig_index_data | None:
    """The trigger index entry for vnum, or None."""
    return g.trig_index.find(vnum)


def trig_get_vnum(g: GameWorld, t: trig_data) -> trig_vnum:
    assert t.index is not None
    return t.index.vnum


class command_result(Enum):
    """What the run does after a command line."""

    next = 0  # goes on to the next line
    halt = 1  # ends, as at the end of the script
    stop = 2  # returns at once, keeping its place: it waits, or its owner was purged


@dataclass(slots=True)
class command_call:
    """A command line being run, after substitution; the runner holds the script's return value and whether its
    owner went."""

    g: GameWorld
    go: owner_ptr
    sc: script_data | None
    trig: trig_data
    cmd: str  # the line, substituted
    at: int  # its line, in trig.run's program
    runner: _runner


# ---- the pulses' checks ------------------------------------------------------------------------------------------


def _word_has(sc: script_data | None, bits: int) -> bool:
    return sc is not None and bool(sc.types & bits)


def _run_object_triggers(g: GameWorld, bits: int, run: Callable[[GameWorld, obj_data], None]) -> None:
    """By id, because a trigger can purge any object at all, including the next one in the list."""
    from dbat.dg.dg_find import find_obj

    ids = [id_ for id_, thing in g.objects.visit() if _word_has(thing.script, bits)]
    for id_ in ids:
        obj = find_obj(g, id_)
        if obj is not None and _word_has(obj.script, bits):
            run(g, obj)


def _check(
    g: GameWorld,
    kind: str,
    run_mob: Callable[[GameWorld, char_data], None],
    run_obj: Callable[[GameWorld, obj_data], None],
    run_room: Callable[[GameWorld, room_data], None],
) -> None:
    """script_trigger_check() and check_time_triggers(), which are the same but for the type (random or time). A
    mob's script is asked for them by the room types' names, which are the same bits."""
    from dbat.consts import mob_trig, obj_trig, wld_trig
    from dbat.db.reset import is_empty
    from dbat.entities.accessors import char_by_id
    from dbat.entities.room_utils import room_of
    from dbat.flag_set import flag_set

    mob_bits = flag_set(mob_trig, [mob_trig[kind]]).word(0)
    global_bits = flag_set(mob_trig, [mob_trig.global_]).word(0)
    obj_bits = flag_set(obj_trig, [obj_trig[kind]]).word(0)
    wld_bits = flag_set(wld_trig, [wld_trig[kind]]).word(0)

    for id_ in [id_ for id_, _ in g.characters.visit()]:  # each_char(): a snapshot by id
        ch = char_by_id(g, id_)
        if ch is None or ch.script is None:
            continue
        sc = ch.script
        if sc.types & mob_bits:
            room = room_of(g, ch.in_room)
            if not is_empty(g, room.zone if room is not None else None) or sc.types & global_bits:
                run_mob(g, ch)

    _run_object_triggers(g, obj_bits, run_obj)

    for nr in g.rooms.vnums():
        room = room_of(g, nr)
        if room is not None and room.script is not None:
            sc = room.script
            if sc.types & wld_bits and (not is_empty(g, room.zone) or sc.types & global_bits):
                run_room(g, room)


def script_trigger_check(g: GameWorld) -> None:
    """Every PULSE_SCRIPT, the random triggers: a mob's or room's only while its zone has someone in it, or if it is
    global."""
    from dbat.dg import dg_triggers as t

    _check(g, "random", t.random_mtrigger, t.random_otrigger, t.random_wtrigger)


def check_time_triggers(g: GameWorld) -> None:
    from dbat.dg import dg_triggers as t

    _check(g, "time", t.time_mtrigger, t.time_otrigger, t.time_wtrigger)


# ---- waits -------------------------------------------------------------------------------------------------------


@dataclass(slots=True)
class _wait_event_data:
    """The event data for the wait command: the trigger and what it runs on, found again when the wait is over."""

    trigger_id: int
    owner: object  # a script_owner


def _trig_wait_event(g: GameWorld, event_obj: object) -> int:
    from dbat.consts import TRIG_RESTART
    from dbat.dg.dg_find import owner_kind, script_owner
    from dbat.dg.errors import script_log
    from dbat.dg.run import script_driver
    from dbat.util.log import mud_log

    assert isinstance(event_obj, _wait_event_data)
    owner = event_obj.owner
    assert isinstance(owner, script_owner)
    trig = g.triggers.find(event_obj.trigger_id)
    if trig is None:  # extracting a trigger cancels its wait, so this can't be
        return 0
    trig.wait_event = None
    go = owner.resolve(g)
    if go is None:
        mud_log("Trigger restarted on unknown entity. Vnum: {:d}", trig_get_vnum(g, trig))
        mud_log("Type: {} trigger", "Mob" if owner.kind == owner_kind.mob else "Obj" if owner.kind == owner_kind.obj
                else "Room")  # fmt: skip
        assert trig.index is not None
        mud_log("attached {:d} places", trig.index.number)
        script_log(g, "Trigger restart attempt on unknown entity.")
        return 0
    script_driver(g, go, trig, TRIG_RESTART)
    return 0  # Do not reenqueue


_LONG_MAX = (1 << 63) - 1
MAX_WAIT_PULSES = _LONG_MAX // 4  # as good as forever, and far enough from overflowing once the pulse is added


def _wait_mul(a: int, b: int) -> int:
    """a * b, held to MAX_WAIT_PULSES (and as far the other way) instead of overflowing."""
    product = a * b
    if not (-(1 << 63) <= product < (1 << 63)) or product > MAX_WAIT_PULSES or product < -MAX_WAIT_PULSES:
        return -MAX_WAIT_PULSES if (a < 0) != (b < 0) else MAX_WAIT_PULSES
    return product


def schedule_wait(g: GameWorld, go: owner_ptr, trig: trig_data, when: int) -> None:
    """Waits when pulses from now, after which the run carries on where it is."""
    from dbat.dg.dg_event import event_create
    from dbat.dg.dg_find import script_owner

    trig.wait_event = event_create(g, _trig_wait_event, _wait_event_data(trig.id, script_owner.of(go)), None, when)


def _process_wait(g: GameWorld, go: owner_ptr, trig: trig_data, cmd: str, at: int) -> bool:
    """The wait command; at is its line. False if it can't read the time, which ends the run."""
    from dbat.consts import PASSES_PER_SEC, SECS_PER_MUD_DAY, SECS_PER_MUD_HOUR
    from dbat.dg.errors import script_log
    from dbat.dg.program import readable_wait
    from dbat.dg.run import run_state
    from dbat.io.reader import fields
    from dbat.util.args import skip_spaces, take_word
    from dbat.util.cint import cdiv, cmod
    from dbat.util.stringutils import compare_nocase_n

    assert isinstance(trig.run, run_state) and trig.run.prog is not None
    written = trig.run.prog.lines[at].text
    _, cmd = take_word(cmd)  # "wait"
    arg = skip_spaces(cmd)
    if not arg:
        script_log(g, "Trigger: {}, VNum {:d}. wait w/o an arg: '{}'", trig.name, trig_get_vnum(g, trig), written)
        return False
    arg = arg.split("\0", 1)[0]  # where the C string it was ended
    if not readable_wait(arg):
        script_log(g, "Trigger: {}, VNum {:d}. wait without a time it can read: '{}'", trig.name,
                   trig_get_vnum(g, trig), written)  # fmt: skip
        return False

    hour_pulses = SECS_PER_MUD_HOUR * PASSES_PER_SEC
    if not compare_nocase_n(arg, "until ", 6):
        # valid forms of time are 14:30 and 1430; readable_wait() has seen "until" and a number
        t = fields(arg[5:])
        hours = t.number64(0)
        minutes = 0
        if t.count == 1 and t.literal(":"):
            minutes = t.number64(0)
        hr = hours
        mins = _wait_mul(hr, 60) + minutes if t.count == 2 else cmod(hr, 100) + _wait_mul(cdiv(hr, 100), 60)
        # calculate the pulse of the day of "until" time
        ntime = cdiv(_wait_mul(mins, hour_pulses), 60)
        # calculate pulse of day of current time
        when = cmod(g.pulse, hour_pulses) + g.time_info.hours * hour_pulses
        # adjust for next day
        when = SECS_PER_MUD_DAY * PASSES_PER_SEC - when + ntime if when >= ntime else ntime - when
    else:
        # "<number> <unit>": readable_wait() has seen the number; with no unit, it is in pulses
        amount = fields(arg)
        when = amount.number64(0)
        unit = skip_spaces(amount.rest)
        if unit.startswith("t"):
            when = _wait_mul(when, hour_pulses)
        elif unit.startswith("s"):
            when = _wait_mul(when, PASSES_PER_SEC)
    schedule_wait(g, go, trig, max(-MAX_WAIT_PULSES, min(when, MAX_WAIT_PULSES)))
    return True


# ---- the DG commands ---------------------------------------------------------------------------------------------


def _context(sc: script_data | None) -> int:
    return sc.context if sc is not None else 0


def _log_arg(g: GameWorld, trig: trig_data, what: str, cmd: str) -> None:
    from dbat.dg.errors import script_log

    script_log(g, "Trigger: {}, VNum {:d}. " + what, trig.name, trig_get_vnum(g, trig), cmd)


def _process_set(g: GameWorld, sc: script_data | None, trig: trig_data, cmd: str) -> None:
    from dbat.dg.dg_variables import add_var
    from dbat.util.args import skip_spaces, take_arg

    _, value = take_arg(cmd)  # "set"
    name, value = take_arg(value)
    value = skip_spaces(value)
    if not name:
        _log_arg(g, trig, "set w/o an arg: '{}'", cmd)
        return
    add_var(trig.var_list, name, value, _context(sc))


def process_eval(g: GameWorld, go: owner_ptr, sc: script_data | None, trig: trig_data, cmd: str) -> None:
    """The eval command: the variable gets what its expression works out to."""
    from dbat.dg.dg_eval import eval_expr
    from dbat.dg.dg_variables import add_var
    from dbat.util.args import skip_spaces, take_arg

    _, expr = take_arg(cmd)  # "eval"
    name, expr = take_arg(expr)
    expr = skip_spaces(expr)
    if not name:
        _log_arg(g, trig, "eval w/o an arg: '{}'", cmd)
        return
    result = eval_expr(g, expr, go, sc, trig)
    add_var(trig.var_list, name, result, _context(sc))


def _find_target(g: GameWorld, go: owner_ptr, sc: script_data | None, trig: trig_data,
                 id_text: str) -> char_data | obj_data | room_data | None:  # fmt: skip
    """The thing an attach or detach id names, worked out as an expression."""
    from dbat.dg.dg_eval import eval_expr
    from dbat.dg.dg_find import find_char, find_obj, find_room
    from dbat.util.stringutils import parse_int

    if not id_text or parse_int(id_text) == 0:
        return None
    id_ = parse_int(eval_expr(g, id_text, go, sc, trig))  # parse and locate the id specified
    if not id_:
        return None
    return find_char(g, id_) or find_obj(g, id_) or find_room(g, id_)


def _process_attach(g: GameWorld, go: owner_ptr, sc: script_data | None, trig: trig_data, cmd: str) -> None:
    """A script attaching a trigger to something."""
    from dbat.dg.dg_db_scripts import read_trigger
    from dbat.dg.dg_handler import dg_ensure_script
    from dbat.dg.dg_wizcmd import add_trigger
    from dbat.dg.errors import script_log
    from dbat.entities.character_utils import char_get_name, char_is_npc
    from dbat.structs import char_data
    from dbat.util.args import skip_spaces, take_arg
    from dbat.util.stringutils import parse_int

    _, id_p = take_arg(cmd)  # "attach"
    trignum_s, id_p = take_arg(id_p)
    id_p = skip_spaces(id_p)
    if not trignum_s:
        _log_arg(g, trig, "attach w/o an arg: '{}'", cmd)
        return
    target = _find_target(g, go, sc, trig, id_p)
    if target is None:
        _log_arg(g, trig, "attach invalid id arg: '{}'", cmd)
        return
    # locate and load the trigger specified
    newtrig = read_trigger(g, find_trigger(g, trig_vnum(parse_int(trignum_s))))
    if newtrig is None:
        _log_arg(g, trig, "attach invalid trigger: '{}'", trignum_s)
        return
    if isinstance(target, char_data) and not char_is_npc(target):
        script_log(g, "Trigger: {}, VNum {:d}. attach invalid target: '{}'", trig.name, trig_get_vnum(g, trig),
                   char_get_name(target))  # fmt: skip
        return
    target.script = dg_ensure_script(target.script)
    add_trigger(g, target.script, newtrig, -1)


def _process_detach(g: GameWorld, go: owner_ptr, sc: script_data | None, trig: trig_data, cmd: str) -> None:
    """A script detaching a trigger from something: all of them, or the one named; a thing left with none loses its
    script."""
    from dbat.dg.dg_handler import extract_script
    from dbat.dg.dg_wizcmd import remove_trigger
    from dbat.util.args import skip_spaces, take_arg

    _, id_p = take_arg(cmd)  # "detach"
    trignum_s, id_p = take_arg(id_p)
    id_p = skip_spaces(id_p)
    if not trignum_s:
        _log_arg(g, trig, "detach w/o an arg: '{}'", cmd)
        return
    target = _find_target(g, go, sc, trig, id_p)
    if target is None:
        _log_arg(g, trig, "detach invalid id arg: '{}'", cmd)
        return
    script = target.script
    if script is None:
        return
    if trignum_s == "all":
        extract_script(g, target)
        return
    if remove_trigger(g, script, trignum_s) and script.trig_list is None:
        extract_script(g, target)


def _makeuid_var(g: GameWorld, go: owner_ptr, sc: script_data | None, trig: trig_data, cmd: str) -> None:
    """makeuid <variable> <id> | <mob|obj|room> <name>: the variable gets the UID."""
    from dbat.consts import MOB_TRIGGER, OBJ_TRIGGER, ROOM_ID_BASE, UID_CHAR, WLD_TRIGGER
    from dbat.dg import dg_find as F
    from dbat.dg.dg_db_scripts import owner_type
    from dbat.dg.dg_eval import eval_expr
    from dbat.dg.dg_variables import add_var
    from dbat.dg.errors import obj_room
    from dbat.structs import char_data, obj_data, room_data
    from dbat.systems.search import get_char_room_vis, get_obj_in_list_vis, search_target
    from dbat.util.args import skip_spaces, take_word
    from dbat.util.formatting import Char, str_format
    from dbat.util.stringutils import is_abbrev, parse_int

    type_ = owner_type(go)
    _, cmd = take_word(cmd)  # makeuid
    varname, cmd = take_word(cmd)  # variable name
    arg, cmd = take_word(cmd)  # numerical id or 'obj' 'mob' or 'room'
    name, cmd = take_word(cmd)  # if the above was obj, mob or room, this is the name
    cmd = skip_spaces(cmd)  # what is left, which the messages show
    uid = ""
    if not varname:
        _log_arg(g, trig, "makeuid w/o an arg: '{}'", cmd)
        return
    if not arg:
        _log_arg(g, trig, "makeuid invalid id arg: '{}'", cmd)
        return
    if parse_int(arg) != 0:  # easy, if you pass an id number
        uid = str_format("{:c}{}", Char(UID_CHAR), eval_expr(g, arg, go, sc, trig))
    else:  # a lot more work without it
        if not name:
            _log_arg(g, trig, "makeuid needs name: '{}'", cmd)
            return
        if is_abbrev(arg, "mob"):
            c = None
            if type_ == WLD_TRIGGER:
                assert isinstance(go, room_data)
                c = F.get_char_in_room(g, go, name)
            elif type_ == OBJ_TRIGGER:
                assert isinstance(go, obj_data)
                c = F.get_char_near_obj(g, go, name)
            elif type_ == MOB_TRIGGER:
                assert isinstance(go, char_data)
                c = get_char_room_vis(g, go, search_target(name))
            if c is not None:
                uid = F.uid_text(c.id)
        elif is_abbrev(arg, "obj"):
            o = None
            if type_ == WLD_TRIGGER:
                assert isinstance(go, room_data)
                o = F.get_obj_in_room(g, go, name)
            elif type_ == OBJ_TRIGGER:
                assert isinstance(go, obj_data)
                o = F.get_obj_near_obj(g, go, name)
            elif type_ == MOB_TRIGGER:  # the second search reads the name as the first left it
                assert isinstance(go, char_data)
                t = search_target(name)
                o = get_obj_in_list_vis(g, go, t, go.carrying)
                if o is None:
                    room = g.rooms.find(go.in_room) if go.in_room is not None else None
                    if room is not None:
                        o = get_obj_in_list_vis(g, go, search_target(t.name), room.contents)
            if o is not None:
                uid = F.uid_text(o.id)
        elif is_abbrev(arg, "room"):
            if type_ == WLD_TRIGGER:
                assert isinstance(go, room_data)
                r = go.number
            elif type_ == OBJ_TRIGGER:
                assert isinstance(go, obj_data)
                r = obj_room(go)
            else:
                assert isinstance(go, char_data)
                r = go.in_room
            if r is not None and g.rooms.find(r) is not None:
                uid = F.uid_text(r.value + ROOM_ID_BASE)
        else:
            _log_arg(g, trig, "makeuid syntax error: '{}'", cmd)
            return
    if uid:
        add_var(trig.var_list, varname, uid, _context(sc))


def _process_return(g: GameWorld, trig: trig_data, cmd: str) -> int:
    """The script's new return value."""
    from dbat.util.args import take_arg
    from dbat.util.stringutils import parse_int

    _, rest = take_arg(cmd)  # "return"
    value, _ = take_arg(rest)
    if not value:
        _log_arg(g, trig, "return w/o an arg: '{}'", cmd)
        return 1
    return parse_int(value)


def _process_unset(g: GameWorld, sc: script_data | None, trig: trig_data, cmd: str) -> None:
    """Removes a variable from the global vars of sc, or the local vars of trig if not found in global list."""
    from dbat.util.args import skip_spaces, take_word

    _, var = take_word(cmd)  # "unset"
    var = skip_spaces(var)
    if not var:
        _log_arg(g, trig, "unset w/o an arg: '{}'", cmd)
        return
    assert sc is not None
    if not sc.global_vars.erase(var):
        trig.var_list.erase(var)


def _find_remote_script(g: GameWorld, trig: trig_data, uid: int) -> tuple[bool, script_data | None, bool]:
    """The script of the thing uid names, as remote and rdelete find it: (found, the script, whether it is a
    player's). Not found is logged."""
    from dbat.dg.dg_find import find_char, find_obj, find_room
    from dbat.dg.errors import script_log
    from dbat.entities.character_utils import char_is_npc

    room = find_room(g, uid)
    if room is not None:
        return True, room.script, False
    mob = find_char(g, uid)
    if mob is not None:
        return True, mob.script, not char_is_npc(mob)
    obj = find_obj(g, uid)
    if obj is not None:
        return True, obj.script, False
    script_log(g, "Trigger: {}, VNum {:d}. remote: uid '{:d}' invalid", trig.name, trig_get_vnum(g, trig), uid)
    return False, None, False


def _process_remote(g: GameWorld, sc: script_data | None, trig: trig_data, cmd: str) -> None:
    """remote <variable_name> <uid>: copies a locally owned variable to the globals of another script."""
    from dbat.dg.dg_variables import add_var
    from dbat.util.args import take_arg, take_word
    from dbat.util.stringutils import parse_int

    _, rest = take_word(cmd)  # "remote"
    var, rest = take_arg(rest)
    uid_p, rest = take_arg(rest)
    if not var or not uid_p:
        _log_arg(g, trig, "remote: invalid arguments '{}'", cmd)
        return
    assert sc is not None
    vd = trig.var_list.find(var)  # find the locally owned variable
    if vd is None:
        vd = sc.global_vars.find_in(var, sc.context)
    if vd is None:
        _log_arg(g, trig, "local var '{}' not found in remote call", var)
        return
    uid = parse_int(uid_p)  # find the target script from the uid number
    if uid <= 0:
        _log_arg(g, trig, "remote: illegal uid '{}'", uid_p)
        return
    # for all but PC's, context comes from the existing context. for PC's, context is 0 (global)
    context = vd.context
    found, sc_remote, is_player = _find_remote_script(g, trig, uid)
    if not found:
        return
    if is_player:
        context = 0
    if sc_remote is None:
        return  # no script to assign
    add_var(sc_remote.global_vars, vd.name, vd.value, context)  # which may be sc's own


def _process_rdelete(g: GameWorld, sc: script_data | None, trig: trig_data, cmd: str) -> None:
    """rdelete <variable_name> <uid>: deletes a variable from the globals of another script."""
    from dbat.util.args import take_arg, take_word
    from dbat.util.stringutils import parse_int

    _, rest = take_word(cmd)  # "rdelete"
    var, rest = take_arg(rest)
    uid_p, rest = take_arg(rest)
    if not var or not uid_p:
        _log_arg(g, trig, "rdelete: invalid arguments '{}'", cmd)
        return
    uid = parse_int(uid_p)
    if uid <= 0:
        _log_arg(g, trig, "rdelete: illegal uid '{}'", uid_p)
        return
    found, sc_remote, _ = _find_remote_script(g, trig, uid)
    if not found or sc_remote is None:
        return  # no script to delete a trigger from
    assert sc is not None
    # the global, unless it doesn't exist or is of the wrong context
    vd = sc_remote.global_vars.find_in(var, sc.context)
    if vd is not None:
        sc_remote.global_vars.erase_variable(vd)


def _process_global(g: GameWorld, sc: script_data | None, trig: trig_data, cmd: str, id_: int) -> None:
    """Makes a local variable into a global variable."""
    from dbat.dg.dg_variables import add_var
    from dbat.util.args import skip_spaces, take_word

    _, var = take_word(cmd)  # "global"
    var = skip_spaces(var)
    if not var:
        _log_arg(g, trig, "global w/o an arg: '{}'", cmd)
        return
    vd = trig.var_list.find(var)
    if vd is None:
        _log_arg(g, trig, "local var '{}' not found in global call", var)
        return
    assert sc is not None
    add_var(sc.global_vars, vd.name, vd.value, id_)
    trig.var_list.erase_variable(vd)


def _process_context(g: GameWorld, sc: script_data | None, trig: trig_data, cmd: str) -> None:
    """Sets the current context for a script."""
    from dbat.io.reader import c_atol
    from dbat.util.args import skip_spaces, take_word

    _, var = take_word(cmd)  # "context"
    var = skip_spaces(var)
    if not var:
        _log_arg(g, trig, "context w/o an arg: '{}'", cmd)
        return
    assert sc is not None
    sc.context = c_atol(var)


def _extract_value(g: GameWorld, sc: script_data | None, trig: trig_data, cmd: str) -> None:
    """extract <variable> <n> <text>: the variable gets the text's nth word, or nothing."""
    from dbat.dg.dg_variables import add_var
    from dbat.dg.errors import script_log
    from dbat.util.args import skip_spaces, take_word
    from dbat.util.stringutils import parse_int

    longest_name = 127
    _, cmd = take_word(cmd)  # "extract"
    to, cmd = take_word(cmd)
    cmd = skip_spaces(cmd)
    if len(to) > longest_name:
        script_log(g, "extract: variable name is longer than {:d} characters", longest_name)
        return
    num = parse_int(cmd)
    if num < 1:
        script_log(g, "extract number < 1!")
        return
    _, cmd = take_word(cmd)  # the number
    word = ""
    while num > 0:
        word, cmd = take_word(cmd)
        num -= 1
    add_var(trig.var_list, to, word, _context(sc))


def _dg_letter_value(g: GameWorld, sc: script_data | None, trig: trig_data, cmd: str) -> None:
    """dg_letter <new varname> <letter position> <string to get from> (Jamie Nelson, 4 Dimensions); the index starts
    at 1. Deprecated."""
    from dbat.dg.dg_variables import add_var
    from dbat.dg.errors import script_log
    from dbat.util.args import skip_spaces, take_word
    from dbat.util.stringutils import parse_int

    _, cmd = take_word(cmd)  # "dg_letter"
    varname, cmd = take_word(cmd)
    num_s, cmd = take_word(cmd)
    text = skip_spaces(cmd)
    num = parse_int(num_s)
    script_log(g, "The use of dg_letter is deprecated")
    script_log(g, "- Use 'set <new variable> %<text/var>.charat(index)%' instead.")
    if num < 1:
        script_log(g, "Trigger #{:d} : dg_letter number < 1!", trig_get_vnum(g, trig))
        return
    if num > len(text):
        script_log(g, "Trigger #{:d} : dg_letter number > strlen!", trig_get_vnum(g, trig))
        return
    assert sc is not None
    add_var(trig.var_list, varname, text[num - 1], sc.context)


# The DG commands, which a command line runs after substitution, ahead of the owner's own. Each is found by the start
# of the line, in this order and without regard to case, so the command word can come from a variable.


def _eval(c: command_call) -> command_result:
    process_eval(c.g, c.go, c.sc, c.trig, c.cmd)
    return command_result.next


def _nop(_: command_call) -> command_result:
    return command_result.next


def _extract(c: command_call) -> command_result:
    _extract_value(c.g, c.sc, c.trig, c.cmd)
    return command_result.next


def _dg_letter(c: command_call) -> command_result:
    _dg_letter_value(c.g, c.sc, c.trig, c.cmd)
    return command_result.next


def _makeuid(c: command_call) -> command_result:
    _makeuid_var(c.g, c.go, c.sc, c.trig, c.cmd)
    return command_result.next


def _halt(_: command_call) -> command_result:
    return command_result.halt


def _dg_cast(c: command_call) -> command_result:
    from dbat.dg.dg_misc import do_dg_cast

    do_dg_cast(c.g, c.go, c.sc, c.trig, c.cmd)
    return command_result.next


def _dg_affect(c: command_call) -> command_result:
    from dbat.dg.dg_misc import do_dg_affect

    do_dg_affect(c.g, c.go, c.sc, c.trig, c.cmd)
    return command_result.next


def _global(c: command_call) -> command_result:
    assert c.sc is not None
    _process_global(c.g, c.sc, c.trig, c.cmd, c.sc.context)
    return command_result.next


def _context_cmd(c: command_call) -> command_result:
    _process_context(c.g, c.sc, c.trig, c.cmd)
    return command_result.next


def _remote(c: command_call) -> command_result:
    _process_remote(c.g, c.sc, c.trig, c.cmd)
    return command_result.next


def _rdelete(c: command_call) -> command_result:
    _process_rdelete(c.g, c.sc, c.trig, c.cmd)
    return command_result.next


def _return(c: command_call) -> command_result:
    c.runner.ret_val = _process_return(c.g, c.trig, c.cmd)
    return command_result.next


def _set(c: command_call) -> command_result:
    _process_set(c.g, c.sc, c.trig, c.cmd)
    return command_result.next


def _unset(c: command_call) -> command_result:
    _process_unset(c.g, c.sc, c.trig, c.cmd)
    return command_result.next


def _wait(c: command_call) -> command_result:
    return command_result.stop if _process_wait(c.g, c.go, c.trig, c.cmd, c.at) else command_result.halt


def _attach(c: command_call) -> command_result:
    _process_attach(c.g, c.go, c.sc, c.trig, c.cmd)
    return command_result.next


def _detach(c: command_call) -> command_result:
    _process_detach(c.g, c.go, c.sc, c.trig, c.cmd)
    return command_result.next


def _version(c: command_call) -> command_result:
    from dbat.consts import ADMLVL_GOD, DG_SCRIPT_VERSION, LOG_NRM
    from dbat.util.log import mudlog

    mudlog(c.g, LOG_NRM, ADMLVL_GOD, True, "{}", DG_SCRIPT_VERSION)
    return command_result.next


_DG_COMMANDS: tuple[tuple[str, Callable[[command_call], command_result]], ...] = (
    ("eval ", _eval),
    ("nop ", _nop),
    ("extract ", _extract),
    ("dg_letter ", _dg_letter),
    ("makeuid ", _makeuid),
    ("halt", _halt),
    ("dg_cast ", _dg_cast),
    ("dg_affect ", _dg_affect),
    ("global ", _global),
    ("context ", _context_cmd),
    ("remote ", _remote),
    ("rdelete ", _rdelete),
    ("return ", _return),
    ("set ", _set),
    ("unset ", _unset),
    ("wait ", _wait),
    ("attach ", _attach),
    ("detach ", _detach),
    ("version", _version),
)


def run_command(c: command_call) -> command_result:
    """Runs a DG command, or else the owner's own."""
    from dbat.commands.command_interpreter import command_interpreter
    from dbat.structs import char_data, obj_data
    from dbat.util.stringutils import str_eq_nocase

    for prefix, run in _DG_COMMANDS:
        if len(c.cmd) >= len(prefix) and str_eq_nocase(c.cmd[: len(prefix)], prefix):
            return run(c)

    if isinstance(c.go, char_data):
        command_interpreter(c.g, c.go, c.cmd)
    elif isinstance(c.go, obj_data):
        from dbat.dg.dg_objcmd import obj_command_interpreter

        obj_command_interpreter(c.g, c.go, c.cmd)
    else:
        from dbat.dg.dg_wldcmd import wld_command_interpreter

        wld_command_interpreter(c.g, c.go, c.cmd)
    if c.g.dg_owner_purged:
        c.runner.gone[0] = True
        return command_result.stop
    return command_result.next

"""The trigger dispatchers, as libs/dbat/src/dg/dg_triggers.cpp: so far those a zone reset fires. Every dispatcher
fires its owner's triggers of one type through fire(): it says which of them fire (the test), what variables each
gets before it runs, and whether to go on to the next after one has run."""

from __future__ import annotations

from collections.abc import Callable

from dbat.consts import SCRIPT_ERROR_CODE, TRIG_NEW, UID_CHAR, mob_trig, obj_trig, wld_trig
from dbat.dg.dg_db_scripts import owner_ptr
from dbat.dg.dg_variables import add_var
from dbat.dg.run import run_result, script_driver, trigger_ready
from dbat.flag_set import flag_set
from dbat.structs import GameWorld, char_data, obj_data, room_data, trig_data
from dbat.util.formatting import Char, str_format
from dbat.util.rng import rand_number

__all__ = ["add_char_uid_var", "load_mtrigger", "load_otrigger", "reset_wtrigger", "wear_otrigger"]


def _stop_at_first(_: run_result) -> bool:
    """Most dispatchers run only the first trigger that fires: True is "stop"."""
    return True


def _no_vars(_: trig_data) -> None:
    pass


def _ready(g: GameWorld, t: trig_data) -> bool:
    """Whether t can run now: it compiled and isn't running already."""
    return trigger_ready(g, t, t.trigger_type)


def _chance(g: GameWorld, t: trig_data) -> bool:
    """Whether t's chance comes up: the percentage in its number."""
    return rand_number(g, 1, 100) <= t.narg


def _ready_and_chance(g: GameWorld) -> Callable[[trig_data], bool]:
    """The usual test: ready, then its chance comes up."""
    return lambda t: _ready(g, t) and _chance(g, t)


def _ready_only(g: GameWorld) -> Callable[[trig_data], bool]:
    return lambda t: _ready(g, t)


def _fire(
    g: GameWorld,
    owner: owner_ptr,
    type_: mob_trig | obj_trig | wld_trig,
    test: Callable[[trig_data], bool],
    vars_: Callable[[trig_data], None],
    stop: Callable[[run_result], bool],
) -> run_result | None:
    """Fires owner's triggers of type_, in order: each that test(t) says fires (asked only of triggers of the type)
    gets its variables from vars_(t) and runs; stop(result) says whether to stop there. The last run's result, or None
    if none ran. (A trigger removed by an earlier one stays in the list until the pulse ends, and runs no more.)"""
    bit = flag_set(type(type_), [type_]).word(0)  # pyright: ignore[reportArgumentType]
    sc = owner.script
    if sc is None or not (sc.types & bit):
        return None
    last: run_result | None = None
    t = sc.trig_list
    while t is not None:
        if (t.trigger_type & bit) and test(t):
            vars_(t)
            last = script_driver(g, owner, t, TRIG_NEW)
            if stop(last):
                break
        t = t.next
    return last


def add_char_uid_var(trig: trig_data, name: str, c: char_data, context: int) -> None:
    """(dg_variables.cpp) Sets trigger variable name to c's UID, so the script can use %name% to refer to it."""
    add_var(trig.var_list, name, str_format("{:c}{:d}", Char(UID_CHAR), c.id), context)


def _run_unless_purged(r: run_result | None) -> bool:
    """Whether the first trigger, of wear, remove or consume, that runs lets the action go on (its script's return
    value not 0); no if it purged the object."""
    if r is None:
        return True
    return not r.owner_gone and r.value != 0


def load_mtrigger(g: GameWorld, ch: char_data) -> None:
    r = _fire(g, ch, mob_trig.load, _ready_and_chance(g), _no_vars, _stop_at_first)
    # recursed beyond reasonable depth: make sure this mob is the last one in the load chain
    if r is not None and r.value == SCRIPT_ERROR_CODE and ch.nr is not None:
        proto = g.mob_proto.find(ch.nr)
        assert proto is not None
        proto.proto_script.clear()


def load_otrigger(g: GameWorld, obj: obj_data) -> bool:
    """False if a load trigger purged obj."""
    r = _fire(g, obj, obj_trig.load, _ready_and_chance(g), _no_vars, _stop_at_first)
    if r is None:
        return True
    if r.owner_gone:
        return False
    # recursed beyond reasonable depth: make sure this object is the last one in the load chain
    if r.value == SCRIPT_ERROR_CODE and obj.item_number is not None:
        proto = g.obj_proto.find(obj.item_number)
        assert proto is not None
        proto.proto_script.clear()
    return True


def wear_otrigger(g: GameWorld, obj: obj_data, actor: char_data, where: int) -> bool:
    return _run_unless_purged(
        _fire(g, obj, obj_trig.wear, _ready_only(g), lambda t: add_char_uid_var(t, "actor", actor, 0), _stop_at_first)
    )


def reset_wtrigger(g: GameWorld, room: room_data) -> None:
    _fire(g, room, wld_trig.reset, _ready_and_chance(g), _no_vars, _stop_at_first)

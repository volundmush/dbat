"""Running triggers, as libs/dbat/src/dg/run.cpp: so far what decides whether one runs, and the driver around the
run. The script engine itself is P4: until then every trigger that fires runs as if its script were empty, as
tools/py_ref.sh makes the C++ do for the reference (its run_trigger() returns 1 at once)."""

from __future__ import annotations

from dataclasses import dataclass

from dbat.dg.dg_db_scripts import owner_ptr
from dbat.dg.dg_scripts import trig_get_vnum
from dbat.dg.program import program
from dbat.structs import GameWorld, trig_data
from dbat.util.log import mud_log

__all__ = ["run_result", "script_driver", "trigger_ready"]


@dataclass(slots=True)
class run_result:
    value: int = 0
    owner_gone: bool = False


def _run_trigger(g: GameWorld, go: owner_ptr, trig: trig_data, mode: int) -> tuple[int, bool]:
    """The script's value, and whether go went meanwhile. Until P4: 1, as an empty script returns, with nothing
    run (the trigger's variables are left as they were, as the reference's stub leaves them)."""
    return 1, False


def script_driver(g: GameWorld, go: owner_ptr, trig: trig_data, mode: int) -> run_result:
    """Runs trig on go, from the top (TRIG_NEW) or from where it waited (TRIG_RESTART). (The C++ also sets g->dg_ctx
    for its error messages while it runs, and restores it after.)"""
    result = run_result()
    if trig.extracted:  # an earlier trigger on the same thing removed this one
        return result
    result.value, result.owner_gone = _run_trigger(g, go, trig, mode)
    if trig.owner_gone:
        result.owner_gone = True
    return result


def trigger_ready(g: GameWorld, t: trig_data, word: int) -> bool:
    """Whether t has any of the types in word, isn't already running, and compiles (which it logs, once, if it
    doesn't). (No trigger is ever running until the engine, and its run state, come in P4.)"""
    if not (t.trigger_type & word) or t.run is not None:
        return False
    if isinstance(t.program, program) and t.program.runs():
        return True
    proto = t.index.proto if t.index is not None and t.index.proto is not None else t  # once for all its instances
    if not proto.refusal_logged:
        proto.refusal_logged = True
        mud_log(
            "SCRIPT ERR: trigger #{:d} '{}' does not run: its script has errors, logged when it was loaded or saved",
            trig_get_vnum(g, t),
            t.name,
        )
    return False

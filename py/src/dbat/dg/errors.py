"""Reporting a script's errors, as libs/dbat/src/dg/errors.cpp (what P2 needs of it so far)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dbat.util.log import mud_log

if TYPE_CHECKING:
    from dbat.structs import GameWorld, trig_data

__all__ = ["report_compile_errors"]


def report_compile_errors(g: GameWorld, trig: trig_data) -> None:
    """Logs why trig's script doesn't compile, a line per error. (The C++ also tells an editing descriptor; that
    comes with OLC, P7.)"""
    from dbat.dg.program import program

    prog = trig.program
    assert isinstance(prog, program)
    vnum = trig.index.vnum.value if trig.index is not None else -1
    for e in prog.errors:
        ln = prog.lines[e.line]
        mud_log("SCRIPT ERR: {} [trig #{:d} '{}', line {:d}: {}]", e.message, vnum, trig.name, ln.number, ln.body())

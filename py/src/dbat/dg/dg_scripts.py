"""The scripts' running parts, as libs/dbat/src/dg/dg_scripts.cpp: so far what loading uses."""

from __future__ import annotations

from dbat.structs import GameWorld, trig_index_data
from dbat.vnum import trig_vnum

__all__ = ["find_trigger"]


def find_trigger(g: GameWorld, vnum: trig_vnum) -> trig_index_data | None:
    """The trigger index entry for vnum, or None."""
    return g.trig_index.find(vnum)

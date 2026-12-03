"""First generated from dbat/genolc.hpp by tools/gen_py_consts.py, and maintained by hand since: the families are
dbat.game_enum classes (PYTHON_PORT.md §8.11)."""

from __future__ import annotations

from typing import Final

from dbat.game_enum import GameEnum
from dbat.vnum import zone_vnum

__all__ = [
    "AEDIT_PERMISSION",
    "HEDIT_PERMISSION",
    "SL_MAX",
    "STRING_TERMINATOR",
    "SaveKind",
]

STRING_TERMINATOR: Final = 126
AEDIT_PERMISSION: Final = zone_vnum(999)
HEDIT_PERMISSION: Final = zone_vnum(888)
SL_MAX: Final = 6


class SaveKind(GameEnum):
    """A kind of thing waiting to be saved."""

    MOB = 0, "mob"
    OBJ = 1, "obj"
    SHP = 2, "shp"
    WLD = 3, "wld"
    ZON = 4, "zon"
    CFG = 5, "cfg"
    GLD = 6, "gld"
    ACT = 7, "act"
    HLP = 8, "hlp"

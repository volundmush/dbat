"""Constants of the OLC and its text editor: the C++'s dbat/genolc.hpp."""

from __future__ import annotations

from typing import Final

from dbat.game_enum import GameEnum
from dbat.vnum import zone_vnum

__all__ = ["AEDIT_PERMISSION", "HEDIT_PERMISSION", "STRING_TERMINATOR", "SaveKind", "StringAdd"]


STRING_TERMINATOR: Final = 126
AEDIT_PERMISSION: Final = zone_vnum(999)
HEDIT_PERMISSION: Final = zone_vnum(888)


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


class StringAdd(GameEnum):
    """What a line did to the text editor."""

    OK = 0, "ok"
    SAVE = 1, "save"
    ABORT = 2, "abort"
    ACTION = 4, "action"

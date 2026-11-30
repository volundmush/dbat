"""Generated from dbat/search.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.c_enum import c_enum
from dbat.flags import GameFlag
from dbat.name_table import name_table

__all__ = ["FindFlag", "find_bits", "find_dots"]

find_bits: Final = name_table(
    (
        "CHAR_ROOM",
        "CHAR_WORLD",
        "OBJ_INV",
        "OBJ_ROOM",
        "OBJ_WORLD",
        "OBJ_EQUIP",
    )
)


class find_dots(c_enum):
    indiv = 0
    all = 1
    alldot = 2


class FindFlag(GameFlag):
    """dbat/search.hpp"""

    CHAR_ROOM = 0, "CHAR_ROOM", ""
    CHAR_WORLD = 1, "CHAR_WORLD", ""
    OBJ_INV = 2, "OBJ_INV", ""
    OBJ_ROOM = 3, "OBJ_ROOM", ""
    OBJ_WORLD = 4, "OBJ_WORLD", ""
    OBJ_EQUIP = 5, "OBJ_EQUIP", ""

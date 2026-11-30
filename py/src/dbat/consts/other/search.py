"""First generated from dbat/search.hpp by tools/gen_py_consts.py, and maintained by hand since:
the flag families are dbat.flags.GameFlag classes (PYTHON_PORT.md §8.5)."""

from __future__ import annotations

from dbat.c_enum import c_enum
from dbat.flags import GameFlag

__all__ = ["FindFlag", "find_dots"]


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

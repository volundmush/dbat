"""The C++'s dbat/search.hpp: the flag families are dbat.flags.GameFlag classes (PORT_HISTORY.md §8.5)."""

from __future__ import annotations

from enum import Enum, auto

from dbat.flags import GameFlag

__all__ = ["FindDots", "FindFlag"]


class FindDots(Enum):
    """How many things a name asks for: one ("sword"), all of them ("all") or all of a name ("all.sword")."""

    INDIV = auto()
    ALL = auto()
    ALLDOT = auto()


class FindFlag(GameFlag):
    """dbat/search.hpp"""

    CHAR_ROOM = 0, "CHAR_ROOM", ""
    CHAR_WORLD = 1, "CHAR_WORLD", ""
    OBJ_INV = 2, "OBJ_INV", ""
    OBJ_ROOM = 3, "OBJ_ROOM", ""
    OBJ_WORLD = 4, "OBJ_WORLD", ""
    OBJ_EQUIP = 5, "OBJ_EQUIP", ""

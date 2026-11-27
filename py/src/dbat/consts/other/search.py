"""Generated from dbat/search.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.c_enum import c_enum
from dbat.flag_set import flag_family, flag_traits
from dbat.name_table import name_table

__all__ = ["find_bits", "find_dots", "find_flag"]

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


class find_flag(flag_family):
    char_room = 0
    char_world = 1
    obj_inv = 2
    obj_room = 3
    obj_world = 4
    obj_equip = 5
    count_ = 6


class find_dots(c_enum):
    indiv = 0
    all = 1
    alldot = 2


flag_traits(find_flag, find_bits)

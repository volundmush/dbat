"""Generated from dbat/vnum_lookup.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from dbat.c_enum import c_enum

__all__ = ["lookup_failure", "vnum_parse"]


class vnum_parse(c_enum):
    lenient = 0
    strict = 1


class lookup_failure(c_enum):
    not_a_number = 0
    none_such = 1

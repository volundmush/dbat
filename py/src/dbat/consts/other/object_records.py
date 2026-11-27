"""Generated from dbat/object_records.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from dbat.c_enum import c_enum

__all__ = ["record_kind"]


class record_kind(c_enum):
    rent = 0
    house = 1

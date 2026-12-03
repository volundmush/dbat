"""The C++'s dbat/object_records.hpp."""

from __future__ import annotations

from dbat.c_enum import c_enum

__all__ = ["record_kind"]


class record_kind(c_enum):
    rent = 0
    house = 1

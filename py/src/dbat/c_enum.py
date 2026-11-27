"""The base of the ported enum classes (dbat.consts): an IntEnum that, like a C++ enum class, holds any number of its
type, not only the named ones. static_cast<E>(18) is fine in C++ when no member is 18 (mob_trig has a gap there),
so here mob_trig(18) is a member named "mob_trig(18)" rather than a ValueError."""

from __future__ import annotations

from enum import IntEnum
from typing import Self

__all__ = ["c_enum"]


class c_enum(IntEnum):
    @classmethod
    def _missing_(cls, value: object) -> Self | None:
        if not isinstance(value, int):
            return None
        member = int.__new__(cls, value)
        member._name_ = f"{cls.__name__}({value})"
        member._value_ = value
        return cls._value2member_map_.setdefault(value, member)  # type: ignore[return-value]

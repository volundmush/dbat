"""The ranks of the game's staff."""

from __future__ import annotations

from enum import IntEnum
from typing import Self

__all__ = ["AdminLevel"]


class AdminLevel(IntEnum):
    """A rank, from a mortal's. A member is `NAME = number, label`. It is an amount as much as a name (a board's, a help
    entry's and a log line's least level are numbers), so it is an IntEnum, unlike the other families."""

    _value_: int
    label: str

    def __new__(cls, n: int, label: str) -> Self:
        obj = int.__new__(cls, n)
        obj._value_ = n
        obj.label = label
        return obj

    MORTAL = 0, "Mortal"
    IMMORTAL = 1, "Enforcer"
    BUILDER = 2, "1st C. Enforcer"
    GOD = 3, "High Enforcer"
    VICE_ADMIN = 4, "Vice-Admin"
    GREATER_GOD = 5, "Admin"
    IMPLEMENTOR = 6, "Implementor"

    @property
    def id(self) -> int:
        return int(self)

    @classmethod
    def by_id(cls, n: int) -> Self | None:
        """The rank of that number; None for a number without one."""
        return cls._value2member_map_.get(n)  # type: ignore[return-value]

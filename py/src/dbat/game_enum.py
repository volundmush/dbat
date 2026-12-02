"""The base of the game's enumerations (PYTHON_PORT.md §8.11).

A family is a GameEnum subclass whose members each have a number (the files', menus' and scripts'), a label (the name
players and builders see) and whatever data the family adds:

    class Position(OrderedEnum):
        DEAD = 0, "Dead"
        MORTALLY_WOUNDED = 1, "Mortally wounded"

The number is given, not counted, since it is what the files hold. It is for the edges only: `.id` writes one and
`by_id()` reads one. Nothing else compares or counts with it, and a number where a member belongs is a type error. A
member has no truth value, so that one number's zero (a neutral sex) can't be tested for by accident: `is None` asks
whether there is one."""

from __future__ import annotations

import os
from enum import Enum
from functools import cache
from typing import Protocol, Self

from dbat.name_table import name_table

__all__ = ["Family", "GameEnum", "OrderedEnum", "member_or"]


class GameEnum(Enum):
    id: int
    label: str

    def __new__(cls, id: int, label: str = "", *data: object) -> Self:
        obj = object.__new__(cls)
        obj._value_ = id
        obj.id = id
        obj.label = label
        return obj

    def __init__(self, *data: object) -> None:
        pass

    def __bool__(self) -> bool:
        raise TypeError(f"{self!r} has no truth value: compare it, or test it with `is None`")

    def __format__(self, spec: str) -> str:
        raise TypeError(f"{self!r} in an f-string or a format: say .id or .label")

    def __str__(self) -> str:
        return self.label

    __hash__ = object.__hash__  # (Enum's hashes the name each time)

    @classmethod
    def by_id(cls, n: int) -> Self | None:
        """The member of that number; None for a number without one."""
        return cls._value2member_map_.get(n)  # type: ignore[return-value]

    @classmethod
    def label_of(cls, n: int) -> str:
        """The label of a number from a file or a menu; "\\n" for one without a member, as the C++'s tables had it."""
        m = cls.by_id(n)
        return m.label if m is not None else "\n"

    @classmethod
    def find(cls, word: str) -> Self | None:
        """The first member, by number, whose label starts with word (search_block()'s rule, which ignores word's case
        and not the label's); None for none, or an empty word."""
        from dbat.util.stringutils import search_block

        at = search_block(word, cls.labels().names, False)
        return list(cls)[at] if at >= 0 else None

    @classmethod
    @cache
    def labels(cls) -> name_table:
        """The members' labels, in order."""
        return name_table([m.label for m in cls])


if os.environ.get("DBAT_ENUM_STRICT"):  # while converting: comparing a member with a number is a mistake, not False

    def _strict_eq(self: GameEnum, other: object) -> bool:
        if isinstance(other, int | float | str):
            raise TypeError(f"{self!r} compared with {other!r}")
        return self is other

    GameEnum.__eq__ = _strict_eq  # type: ignore[method-assign, assignment]


class OrderedEnum(GameEnum):
    """A family with an order: its members compare with each other, by number."""

    def __lt__(self, other: Self) -> bool:
        return self.id < other.id if other.__class__ is self.__class__ else NotImplemented

    def __le__(self, other: Self) -> bool:
        return self.id <= other.id if other.__class__ is self.__class__ else NotImplemented

    def __gt__(self, other: Self) -> bool:
        return self.id > other.id if other.__class__ is self.__class__ else NotImplemented

    def __ge__(self, other: Self) -> bool:
        return self.id >= other.id if other.__class__ is self.__class__ else NotImplemented


class Family(Protocol):
    """What a file's number can be a member of: a GameEnum family, or AdminLevel."""

    @classmethod
    def by_id(cls, n: int) -> Self | None: ...


def member_or[F: Family, D](family: type[F], n: int, fallback: D, where: str) -> F | D:
    """The member of a number from a file; fallback, logged, for a number without one."""
    from dbat.util.log import mud_log

    m = family.by_id(n)
    if m is None:
        mud_log("SYSERR: {}: there is no {} {:d}", where, family.__name__, n)
        return fallback
    return m

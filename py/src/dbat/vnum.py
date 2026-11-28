"""Vnums, as libs/dbat/include/dbat/vnum.hpp and the aliases in consts/types.hpp.

Each family is its own class, so a mob vnum never equals a room vnum and the two don't sort together. None is
None, never -1: the files' -1 is read with vnum_or_none() and written with raw_or_none(). str_format() prints a vnum
as its number, with the int's spec.
"""

from __future__ import annotations

from dataclasses import dataclass

__all__ = [
    "guild_vnum",
    "mob_vnum",
    "obj_vnum",
    "opt_ge",
    "opt_gt",
    "opt_le",
    "opt_lt",
    "raw_or_none",
    "room_vnum",
    "shop_vnum",
    "trig_vnum",
    "vnum",
    "vnum_or_none",
    "vnum_range",
    "vnum_raw",
    "zone_vnum",
]


@dataclass(frozen=True, slots=True, order=True)
class vnum:
    """A vnum of some family: use the families below."""

    value: int = 0

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.value})"


class room_vnum(vnum):
    __slots__ = ()


class obj_vnum(vnum):
    __slots__ = ()


class mob_vnum(vnum):
    __slots__ = ()


class zone_vnum(vnum):
    __slots__ = ()


class shop_vnum(vnum):
    __slots__ = ()


class trig_vnum(vnum):
    __slots__ = ()


class guild_vnum(vnum):
    __slots__ = ()


@dataclass(frozen=True, slots=True)
class vnum_range:
    """The numbers from bot to top, as a zone holds them: the same range for every family's vnums."""

    bot: int = 0
    top: int = 0

    def holds(self, v: vnum | int) -> bool:
        n = v.value if isinstance(v, vnum) else v
        return self.bot <= n <= self.top


def vnum_raw(v: vnum | int) -> int:
    """A vnum's number, for code that takes either an int or a vnum."""
    return v.value if isinstance(v, vnum) else v


def vnum_or_none[V: vnum](family: type[V], raw: int) -> V | None:
    """The files say "none" with -1: only -1 is none, any other number is a vnum (that may name nothing)."""
    return None if raw == -1 else family(raw)


def raw_or_none(v: vnum | None) -> int:
    return -1 if v is None else v.value


# std::optional's comparisons, for an optional vnum against a vnum or another optional one: nothing is less than any
# vnum, and equal only to nothing.
def opt_lt[V: vnum](a: V | None, b: V | None) -> bool:
    if b is None:
        return False
    return a is None or a < b


def opt_le[V: vnum](a: V | None, b: V | None) -> bool:
    if a is None:
        return True
    return b is not None and a <= b


def opt_gt[V: vnum](a: V | None, b: V | None) -> bool:
    return opt_lt(b, a)


def opt_ge[V: vnum](a: V | None, b: V | None) -> bool:
    return opt_le(b, a)

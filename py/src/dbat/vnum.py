"""Vnums, as libs/dbat/include/dbat/vnum.hpp and the aliases in consts/types.hpp.

Each family is its own class, so a mob vnum never equals a room vnum and the two don't sort together. None is
None, never -1: the files' -1 is read with vnum_or_none() and written with raw_or_none(). A vnum formats as its
number (f"{v:>5}" pads the int); repr() names its family.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import overload
from warnings import deprecated

__all__ = [
    "guild_vnum",
    "mob_vnum",
    "obj_vnum",
    "raw_or_none",
    "room_vnum",
    "shop_vnum",
    "trig_vnum",
    "vnum",
    "vnum_or_none",
    "vnum_range",
    "zone_vnum",
]


@dataclass(frozen=True, slots=True, order=True)
class vnum:
    """A vnum of some family: use the families below."""

    value: int = 0

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.value})"

    def __format__(self, spec: str) -> str:
        """As its number: f"{v}" and f"{v:>5}" format the int."""
        return format(self.value, spec)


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

    def __contains__(self, v: vnum | int | None) -> bool:
        """`v in vnum_range(19800, 19899)`: whether v is one of its numbers (nothing is in no range)."""
        return v is not None and self.holds(v)


def vnum_or_none[V: vnum](family: type[V], raw: int) -> V | None:
    """The files say "none" with -1: only -1 is none, any other number is a vnum (that may name nothing)."""
    return None if raw == -1 else family(raw)


@overload
@deprecated("this vnum can't be None: format it as it is, or use .value")
def raw_or_none(v: vnum) -> int: ...
@overload
def raw_or_none(v: vnum | None) -> int: ...
def raw_or_none(v: vnum | None) -> int:
    """The files' number for v: -1 for None. (Pyright flags a call whose vnum can't be None.)"""
    return -1 if v is None else v.value

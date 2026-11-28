"""Typed flags, as libs/dbat/include/dbat/flag_set.hpp.

Each family (rooms', affects', players' and so on) is a flag_family enum whose last member is count_, registered
with its names by flag_traits(). A flag_set holds one family's flags, saved as four 32-bit words. Asking it about
another family's flag is a TypeError (the C++ makes it a compile error).

Unlike the C++'s, a flag_set is a reference: `a = b.flags` shares it. Use copy() where the C++ copied the value.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Sequence
from typing import Self

from dbat.c_enum import c_enum

__all__ = [
    "FLAG_BITS",
    "FLAG_WORDS",
    "flag_by_name",
    "flag_count",
    "flag_family",
    "flag_from_index",
    "flag_mask_names",
    "flag_name",
    "flag_names",
    "flag_set",
    "flag_traits",
]

FLAG_WORDS = 4
FLAG_BITS = FLAG_WORDS * 32
_ALL = (1 << FLAG_BITS) - 1


class flag_family(c_enum):
    """The base of a flag family: two flags or'ed make a flag_set, never a third flag (as the C++'s operator|)."""

    def __or__(self, other: object) -> flag_set[Self]:  # type: ignore[override]
        if not isinstance(other, type(self)):
            return NotImplemented
        return flag_set[Self](type(self), (self, other))


_NAMES: dict[type[flag_family], Sequence[str]] = {}


def flag_traits(family: type[flag_family], names: Sequence[str]) -> None:
    """Registers a family's names (the C++'s flag_traits<E> specialisation)."""
    _NAMES[family] = names


def _names(family: type[flag_family]) -> Sequence[str]:
    return _NAMES[family]


def flag_count(family: type[flag_family]) -> int:
    """How many flags the family has."""
    return int(family["count_"])


class flag_set[E: flag_family]:
    __slots__ = ("_bits", "family")

    def __init__(self, family: type[E], flags: Iterable[E] = ()) -> None:
        if flag_count(family) > FLAG_BITS:
            raise ValueError(f"{family.__name__} doesn't fit in {FLAG_WORDS} words")
        self.family = family
        self._bits = 0
        for f in flags:
            self.set(f)

    @staticmethod
    def of[F: flag_family](first: F, *rest: F) -> flag_set[F]:
        """These flags set (the family is the first's)."""
        return flag_set[F](type(first), (first, *rest))

    def _index(self, flag: E) -> int:
        if type(flag) is not self.family:
            raise TypeError(f"a {type(flag).__name__} asked of a flag_set of {self.family.__name__}")
        return int(flag)

    def copy(self) -> flag_set[E]:
        out = flag_set(self.family)
        out._bits = self._bits
        return out

    # the family's flags
    def test(self, flag: E) -> bool:
        return self.test_bit(self._index(flag))

    def set(self, flag: E, on: bool = True) -> None:
        self.set_bit(self._index(flag), on)

    def reset(self, flag: E) -> None:
        self.set_bit(self._index(flag), False)

    def toggle(self, flag: E) -> None:
        self.toggle_bit(self._index(flag))

    def any(self) -> bool:
        """Whether any bit is set, the family's or not."""
        return self._bits != 0

    def none(self) -> bool:
        return self._bits == 0

    def __eq__(self, other: object) -> bool:
        if isinstance(other, flag_family):  # the C++ makes the flag a one-flag set; say which is meant
            raise TypeError(f"flag_set == {other!r}: compare with flag_set(family, [flag]), or test() the flag")
        return isinstance(other, flag_set) and other.family is self.family and other._bits == self._bits  # pyright: ignore[reportUnknownMemberType]

    def __hash__(self) -> int:  # mutable, as the C++'s: not for dict keys
        raise TypeError("a flag_set changes, so it can't be hashed")

    def intersects(self, other: flag_set[E]) -> bool:
        """Whether any bit is set in both: "has any of these"."""
        self._same(other)
        return (self._bits & other._bits) != 0

    def _same(self, other: flag_set[E]) -> None:
        if other.family is not self.family:
            raise TypeError(f"a flag_set of {other.family.__name__} with one of {self.family.__name__}")

    def _as_set(self, other: flag_set[E] | E) -> flag_set[E]:
        return other if isinstance(other, flag_set) else flag_set(self.family, (other,))

    def __ior__(self, other: flag_set[E] | E) -> Self:
        o = self._as_set(other)
        self._same(o)
        self._bits |= o._bits
        return self

    def __or__(self, other: flag_set[E] | E) -> flag_set[E]:
        out = self.copy()
        out |= other
        return out

    def __isub__(self, other: flag_set[E] | E) -> Self:
        o = self._as_set(other)
        self._same(o)
        self._bits &= ~o._bits
        return self

    def flags(self) -> Iterator[E]:
        """The family's flags that are set, in order."""
        return (self.family(i) for i in range(flag_count(self.family)) if self.test_bit(i))

    # The words, for the files: a bit past the family's flags, as a file may set, is kept, so it's saved as it was
    # read.
    def words(self) -> tuple[int, int, int, int]:
        b = self._bits
        return (b & 0xFFFFFFFF, (b >> 32) & 0xFFFFFFFF, (b >> 64) & 0xFFFFFFFF, (b >> 96) & 0xFFFFFFFF)

    @staticmethod
    def from_words[F: flag_family](family: type[F], words: Sequence[int]) -> flag_set[F]:
        out = flag_set[F](family)
        for i, w in enumerate(words[:FLAG_WORDS]):
            out.set_word(i, w)
        return out

    def word(self, i: int) -> int:
        return (self._bits >> (32 * i)) & 0xFFFFFFFF if 0 <= i < FLAG_WORDS else 0

    def set_word(self, i: int, w: int) -> None:
        if 0 <= i < FLAG_WORDS:
            self._bits = (self._bits & ~(0xFFFFFFFF << (32 * i))) | ((w & 0xFFFFFFFF) << (32 * i))

    # Bit n, whether or not the family names it: for numbers from a menu or a script past its flags (quirk)
    def test_bit(self, n: int) -> bool:
        return 0 <= n < FLAG_BITS and (self._bits >> n) & 1 == 1

    def toggle_bit(self, n: int) -> None:
        self.set_bit(n, not self.test_bit(n))

    def set_bit(self, n: int, on: bool = True) -> None:
        if not 0 <= n < FLAG_BITS:
            return
        if on:
            self._bits |= 1 << n
        else:
            self._bits &= _ALL & ~(1 << n)

    def __repr__(self) -> str:
        return f"flag_set({self.family.__name__}, [{', '.join(f.name for f in self.flags())}])"


def flag_from_index[E: flag_family](family: type[E], i: int) -> E | None:
    """Flag i of the family, if there is one."""
    return family(i) if 0 <= i < flag_count(family) else None


def flag_name(flag: flag_family) -> str:
    return _names(type(flag))[int(flag)]


def flag_by_name[E: flag_family](family: type[E], name: str) -> E | None:
    """The flag of this name, exactly as the table has it, reading the table up to an empty name."""
    names = _names(family)
    for i in range(len(names)):
        if not names[i]:
            break
        if names[i] == name:
            return family(i)
    return None


def flag_names[E: flag_family](s: flag_set[E]) -> str:
    """The names of the flags set, each followed by a space but the last ("None " if there are none), those with no
    name left out: what sprintbitarray() gave."""
    names = _names(s.family)
    out = [names[i] for i in range(min(len(names), FLAG_BITS)) if s.test_bit(i) and names[i]]
    return " ".join(out) if out else "None "


def flag_mask_names[E: flag_family](s: flag_set[E]) -> str:
    """What sprintbit() gave, for the single-word families: the names of word 0's bits, each followed by a space but
    the last ("None " if none are set), a bit past the names as UNDEFINED."""
    names = _names(s.family)
    out: list[str] = []
    w = s.word(0)
    nr = 0
    while w:
        if w & 1:
            out.append(names[nr] if nr < len(names) else "UNDEFINED")
        w >>= 1
        nr += 1
    return " ".join(out) if out else "None "

"""Flag families as Python flags (PYTHON_PORT.md §8.5).

A family is a `GameFlag` subclass whose members each name one bit, with its label (as players and builders see it)
and a short description:

    class RoomFlag(GameFlag):
        DARK = 0, "DARK", "Dark"
        DEATH = 1, "DEATH", "Death trap"

The bit is given, not counted, since it is what the files hold: reordering members never changes a save. A value is
one member or several (`RoomFlag.DARK | RoomFlag.DEATH`), set-like (`RoomFlag.DARK in flags`, `flags & ~X`,
iterating gives the members set) and immutable (`room.flags |= RoomFlag.DARK` assigns a new value). Families don't
mix: testing an `AffFlag` against room flags is a TypeError. Bits a file sets past the named ones are kept as they
were read (`boundary=KEEP`), so they're saved as they came.

The files' forms: four 32-bit words (`words()`, `from_words()`), and four letter sections (`letters()`,
`from_letters()`). The names-based form, for a future save format: `names()` and `from_names()`, the members'
names lowercased.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from enum import KEEP, Flag
from typing import Self

from dbat.name_table import name_table

__all__ = ["FLAG_BITS", "FLAG_WORDS", "GameFlag", "flag_letters"]

FLAG_WORDS = 4
FLAG_BITS = FLAG_WORDS * 32
_WORD = 0xFFFFFFFF
_LETTERS = "abcdefghijklmnopqrstuvwxyzABCDEF"
_GAP_LABEL = "UNUSED"  # what the trigger families' tables call the bits they skip
_LABELS: dict[type[GameFlag], name_table] = {}


def flag_letters(word: int) -> str:
    """A flags word as the files write it: a letter per bit (a-z, then A-F), or "0" for none."""
    return "".join(c for i, c in enumerate(_LETTERS) if word & (1 << i)) or "0"


class GameFlag(Flag, boundary=KEEP):
    """The base of the flag families. A member is `NAME = bit, label, description`; a label of None is a flag the
    family's table never named (its label reads as "\\n", past the table's end, as a C name table's did)."""

    label: str | None
    doc: str

    def __new__(cls, bit: int | None = None, label: str | None = None, doc: str = "") -> Self:
        obj = object.__new__(cls)
        obj._value_ = 0 if bit is None else 1 << bit
        obj.label = label
        obj.doc = doc
        return obj

    @property
    def bit(self) -> int:
        """The bit of a one-flag value (named or not); -1 for none."""
        v = self.value
        return v.bit_length() - 1 if v else -1

    # ---- the family ----
    @classmethod
    def count(cls) -> int:
        """One past the highest named bit: how many flags the family has, gaps included."""
        return max((m.bit for m in cls.__members__.values()), default=-1) + 1

    @classmethod
    def from_bit(cls, n: int) -> Self | None:
        """The flag at bit n, if n is one of the family's (a gap's bit too, unnamed, as the C++'s enum held it)."""
        return cls(1 << n) if 0 <= n < cls.count() else None

    @classmethod
    def by_label(cls, label: str) -> Self | None:
        """The flag whose label is exactly this, reading the labels in order up to the first missing one."""
        for i, text in enumerate(cls.labels()):
            if not text:
                break
            if text == label:
                return cls(1 << i)
        return None

    @classmethod
    def labels(cls) -> name_table:
        """The labels by bit, for the menus and searches that go by number: a gap reads "UNUSED", and the table ends
        before any trailing flags without a label."""
        table = _LABELS.get(cls)
        if table is None:
            by_bit = {m.bit: m.label for m in cls.__members__.values()}
            texts: list[str] = []
            for b in range(cls.count()):
                if b in by_bit and by_bit[b] is None:
                    break
                label = by_bit.get(b, _GAP_LABEL)  # a bit without a member is a gap; a label can be ""
                texts.append(_GAP_LABEL if label is None else label)
            table = _LABELS[cls] = name_table(texts)
        return table

    @classmethod
    def from_names(cls, names: Iterable[str]) -> Self:
        """The flags named, by their lowercased member names (the future save format's)."""
        out = cls(0)
        for name in names:
            out |= cls[name.upper()]
        return out

    @classmethod
    def combine(cls, flags: Iterable[Self]) -> Self:
        """The flags given, together."""
        out = cls(0)
        for f in flags:
            out |= f
        return out

    @classmethod
    def from_words(cls, words: Sequence[int]) -> Self:
        """The flags of up to four 32-bit words, as the files hold them (bits past the family's kept)."""
        value = 0
        for i, w in enumerate(words[:FLAG_WORDS]):
            value |= (w & _WORD) << (32 * i)
        return cls(value)

    @classmethod
    def from_letters(cls, sections: Sequence[str], who: str, first_letter_bit: int = 0) -> Self:
        """The flags of up to four letter sections, as the files write them (ascii_flags()'s rules; who names what
        is read, for its log)."""
        from dbat.util.cscan import ascii_flags

        return cls.from_words([ascii_flags(s, first_letter_bit, who) for s in sections[:FLAG_WORDS]])

    # ---- a value ----
    def names(self) -> set[str]:
        """The members set, by their lowercased names (bits without a member aren't named)."""
        return {m.name.lower() for m in self if m.name is not None}

    def words(self) -> tuple[int, int, int, int]:
        v = self.value
        return (v & _WORD, (v >> 32) & _WORD, (v >> 64) & _WORD, (v >> 96) & _WORD)

    def word(self, i: int) -> int:
        return (self.value >> (32 * i)) & _WORD if 0 <= i < FLAG_WORDS else 0

    def with_word(self, i: int, w: int) -> Self:
        if not 0 <= i < FLAG_WORDS:
            return self
        return type(self)((self.value & ~(_WORD << (32 * i))) | ((w & _WORD) << (32 * i)))

    def letters(self) -> tuple[str, str, str, str]:
        w = self.words()
        return (flag_letters(w[0]), flag_letters(w[1]), flag_letters(w[2]), flag_letters(w[3]))

    def with_flag(self, flag: Self, on: bool = True) -> Self:
        return self | flag if on else self & ~flag

    # Bit n, whether or not the family names it: for numbers from a menu or a script past its flags (a kept quirk)
    def has_bit(self, n: int) -> bool:
        return 0 <= n < FLAG_BITS and (self.value >> n) & 1 == 1

    def with_bit(self, n: int, on: bool = True) -> Self:
        if not 0 <= n < FLAG_BITS:
            return self
        return type(self)(self.value | (1 << n) if on else self.value & ~(1 << n))

    def toggled_bit(self, n: int) -> Self:
        return self.with_bit(n, not self.has_bit(n))

    def label_list(self, sep: str = " ") -> str:
        """The labels of the bits set, in order, joined by sep; bits without a label left out; "" for none (the
        display says what none is)."""
        labels = type(self).labels()
        return sep.join(labels[i] for i in range(min(len(labels), FLAG_BITS)) if self.has_bit(i) and labels[i])

    def mask_label_list(self, sep: str = " ") -> str:
        """The labels of word 0's bits, as sprintbit() gave them, a bit past the labels as UNDEFINED; "" for none.
        (A family with an empty label, AffFlag's bit 0, can give "" with a bit set: where that can show, say "None "
        only when word(0) is 0.)"""
        labels = type(self).labels()
        out: list[str] = []
        w = self.word(0)
        nr = 0
        while w:
            if w & 1:
                out.append(labels[nr] if nr < len(labels) else "UNDEFINED")
            w >>= 1
            nr += 1
        return sep.join(out)

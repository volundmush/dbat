"""The old reader's names, while the save/load plan moves their users to dbat.legacy.text (the rules and the
reader) and dbat.storage (opening files): this module goes once the last one has (PYTHON_PORT.md §8.15)."""

from __future__ import annotations

from typing import Self

from dbat.legacy.text import (
    LineCursor,
    TextReader,
    _Cursor,  # pyright: ignore[reportPrivateUsage] - the old fields() is it, with defaults
    add_string_line,
    ascii_flags,
    c_atol,
    c_atoll,
    c_strtod,
    chopped_piece,
    fgets_piece,
    index_entries,
    is_skipped_line,
    line_text,
    scan_float,
    scan_ints,
    scan_range,
    strtof_prefix,
)
from dbat.load_error import load_error
from dbat.vnum import vnum, vnum_or_none

__all__ = [
    "add_string_line",
    "ascii_flags",
    "c_atol",
    "c_atoll",
    "c_strtod",
    "chopped_piece",
    "fgets_piece",
    "fields",
    "is_skipped_line",
    "line_cursor",
    "line_text",
    "read_index",
    "scan_float",
    "scan_ints",
    "scan_range",
    "strtof_prefix",
    "text_reader",
]


class text_reader(TextReader):
    """A TextReader that can open its file."""

    __slots__ = ()

    @classmethod
    def open(cls, path: str) -> Self:
        """The file at path; load_error if it can't be read."""
        from dbat.storage.files import read

        try:
            return cls(path, read(path))
        except OSError:
            raise load_error(path, 0, "can't be opened") from None


line_cursor = LineCursor


class fields:
    """A line's fields read one at a time, the old way: `bot = f.number(bot)`, then `f.count`. (scanf() reads them
    all at once.)"""

    __slots__ = ("_c",)

    def __init__(self, text: str) -> None:
        self._c = _Cursor(text)

    @property
    def count(self) -> int:
        return self._c.count

    def number(self, n: int) -> int:
        """%d: a number; n if none was read."""
        v = self._c.number()
        return n if v is None else v

    def number64(self, n: int) -> int:
        """%lld: a number; n if none was read (the same as number(), now that neither has a range)."""
        v = self._c.number()
        return n if v is None else v

    def number_vnum[V: vnum](self, family: type[V], v: V) -> V:
        """%d into a vnum of family; v if none was read."""
        n = self._c.number()
        return v if n is None else family(n)

    def number_vnum_or_none[V: vnum](self, family: type[V], v: V | None) -> V | None:
        """%d into a vnum or none: -1 is none; v if nothing was read."""
        n = self._c.number()
        return v if n is None else vnum_or_none(family, n)

    def word(self, w: str, width: int | None = None) -> str:
        """%s, or %<width>s: a word of up to width characters; w if none was read."""
        got = self._c.word(width)
        return w if got is None else got

    def until(self, w: str, stops: str, width: int) -> str:
        """ " %<width>[^stops]": up to width characters none of which is one of stops; w if none was read."""
        got = self._c.until(stops, width)
        return w if got is None else got

    def literal(self, c: str) -> bool:
        return self._c.literal(c)

    @property
    def rest(self) -> str:
        return self._c.rest


def read_index(path: str) -> list[str]:
    """The entries an index file names, up to its "$"."""
    from dbat.storage.files import read

    try:
        text = read(path)
    except OSError:
        raise load_error(path, 0, "can't be opened") from None
    return index_entries(text)

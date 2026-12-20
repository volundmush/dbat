"""The help files, text/help/<file>.hlp listed in text/help/index, as libs/dbat/src/db/text/help.cpp. An entry is

  <keywords>                    words, or "words in quotes" as one
  <its text, any number of lines>
  #<the level it needs>

and the file ends with a line starting with "$". An entry's text that is too long is cut short, marked *TRUNCATED*.

The help table holds an entry once for each of its keywords; it is saved whole to text/help/help.hlp.
"""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from dataclasses import dataclass

from dbat.legacy.text import TextReader, scanf
from dbat.load_error import LoadError
from dbat.structs import GameWorld, HelpEntry
from dbat.util.args import take_quoted
from dbat.util.ctype import lower
from dbat.util.log import mud_log

__all__ = ["add_entry", "count", "dumps", "loads", "sort"]

_ENTRY_ROOM = 32384 - 1  # what an entry's text may hold, as the old reader's buffer held it
_TRUNCATED = "\r\n*TRUNCATED*\r\n"


class _HelpLines:
    """A help file's lines."""

    def __init__(self, reader: TextReader) -> None:
        self.reader = reader

    def next(self) -> str | None:
        raw = self.reader.raw_line()
        return None if raw is None else raw.removesuffix("\n")


@dataclass(slots=True)
class _Entry:
    key: str  # its keywords line, with "\r\n" after it
    text: str
    min_level: int = 0


def _read_entry(lines: _HelpLines, loading: bool) -> _Entry | None:
    """The next entry, or None at the "$" that ends the file. With loading set, what is cut short or missing is
    logged."""

    def nxt(what: str) -> str:
        line = lines.next()
        if line is None:
            raise lines.reader.fail(f"the file ends {what}, before the '$' that should end it")
        return line

    key = nxt("where an entry's keywords were expected")
    if key.startswith("$"):
        return None
    parts = [f"{key}\r\n"]
    size = len(parts[0])
    while not (line := nxt("in an entry's text")).startswith("#"):
        if size < _ENTRY_ROOM:  # (the rest is cut off below)
            parts.append(f"{line}\r\n")
            size += len(line) + 2
    entry = _Entry(key=parts[0], text="".join(parts))
    if len(entry.text) >= _ENTRY_ROOM:
        entry.text = entry.text[: _ENTRY_ROOM - len(_TRUNCATED)] + _TRUNCATED
        if loading:
            mud_log(f"SYSERR: Help entry exceeded buffer space: {key}")
    s = scanf(line[1:], "%d")
    if s.read != 1:
        entry.min_level = 0
        if loading:
            mud_log(f"SYSERR: Help entry does not have a min level. {entry.key}")
    else:
        entry.min_level = s[0]
    return entry


def _each_keyword(key: str, fn: Callable[[str, int], None]) -> None:
    """Each of an entry's keywords, as fn(keyword, n) with n from 0 (an empty "" passed over)."""
    n = 0
    while key.strip():
        word, key = take_quoted(key)
        if word:
            fn(word, n)
            n += 1


def _read_entries(reader: TextReader, loading: bool, fn: Callable[[_Entry], None]) -> None:
    lines = _HelpLines(reader)
    while True:
        entry = _read_entry(lines, loading)
        if entry is None:
            return
        fn(entry)


def count(reader: TextReader) -> int:
    """How many keywords the file's entries have, read as far as it can be (the boot's count)."""
    count = [0]

    def count_one(entry: _Entry) -> None:
        def add(_word: str, _n: int) -> None:
            count[0] += 1

        _each_keyword(entry.key, add)

    with contextlib.suppress(LoadError):
        _read_entries(reader.copy(), False, count_one)
    return count[0]


def loads(g: GameWorld, reader: TextReader) -> None:
    """A help file's entries, into g.help_table: once for each keyword."""

    def add_entry(entry: _Entry) -> None:
        def add(keyword: str, n: int) -> None:
            g.help_table.append(HelpEntry(keywords=keyword, entry=entry.text, duplicate=n, min_level=entry.min_level))

        _each_keyword(entry.key, add)

    _read_entries(reader, True, add_entry)


def add_entry(g: GameWorld, text: str, min_level: int) -> None:
    """An entry (its keywords line, then its text, "\r\n" line ends) into g.help_table, once for each keyword, as
    loads() puts a file's."""
    key = text.partition("\r\n")[0] + "\r\n"

    def add(keyword: str, n: int) -> None:
        g.help_table.append(HelpEntry(keywords=keyword, entry=text, duplicate=n, min_level=min_level))

    _each_keyword(key, add)


def sort(g: GameWorld) -> None:
    """The table in its keywords' order, ignoring case (as strcasecmp()); stable, as glibc's qsort() was: an entry's
    keywords stay in the order the file gave them."""
    g.help_table.sort(key=lambda h: lower(h.keywords))


def dumps(g: GameWorld) -> str:
    """The help table as one file, an entry once (by its first keyword)."""
    out = [
        f"{(el.entry or 'Empty\r\n').replace(chr(13), '')}#{el.min_level:d}\n"
        for el in g.help_table
        if not el.duplicate
    ]
    return "".join(out) + "$~\n"

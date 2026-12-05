"""The help files, text/help/<file>.hlp listed in text/help/index, as libs/dbat/src/db/text/help.cpp. An entry is

  <keywords>                    words, or "words in quotes" as one
  <its text, any number of lines>
  #<the level it needs>

and the file ends with a line starting with "$". The lines are read as fgets() into a READ_SIZE buffer read them: a
longer line comes in pieces, each read as a line of its own, and each loses its last character, as though it were
the line end (quirk: a line in pieces loses one in each piece).

The help table holds an entry once for each of its keywords; it is saved whole to text/help/help.hlp.
"""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from dataclasses import dataclass

from dbat.consts import HELP_FILE, HLP_PREFIX, READ_SIZE
from dbat.io.load_error import load_error
from dbat.io.reader import chopped_piece, fgets_piece, scan_ints
from dbat.io.writer import text_writer
from dbat.legacy.text import TextReader
from dbat.structs import GameWorld, help_index_element
from dbat.util.args import take_quoted
from dbat.util.ctype import lower
from dbat.util.log import mud_log

__all__ = ["count_help_keywords", "read_help_file", "save_help", "sort_help"]

_ENTRY_ROOM = 32384 - 1  # what an entry's text may hold, as the old reader's buffer held it
_TRUNCATED = "\r\n*TRUNCATED*\r\n"


class _help_lines:
    """A help file's lines, as fgets() read them."""

    def __init__(self, reader: TextReader) -> None:
        self.reader = reader
        self.rest = ""
        self.ended = False  # whether the line read last was the file's last, with no line end, as feof() then said

    def next(self) -> str | None:
        if not self.rest:
            raw = self.reader.raw_line()
            if raw is None:
                return None
            self.rest = raw
        piece, self.rest = fgets_piece(self.rest)
        self.ended = not piece.endswith("\n") and len(piece) < READ_SIZE - 1
        return chopped_piece(piece)


@dataclass(slots=True)
class _entry:
    key: str  # its keywords line, with "\r\n" after it
    text: str
    min_level: int = 0


def _read_entry(lines: _help_lines, first: bool, loading: bool) -> _entry | None:
    """The next entry, or None at the "$" that ends the file. Lines are passed over once the text is full (quirk: as
    the old reader's buffer was, where a line that filled it to within 2 bytes is joined to the next without a line
    end). With loading set, what is cut short or missing is logged."""
    state = {"first": first}

    def nxt(what: str) -> str:
        # quirk: a file whose last line has no line end is an error, unless it is the first, as the old count found
        line = lines.next()
        if line is None:
            raise lines.reader.fail(f"the file ends {what}, before the '$' that should end it")
        if lines.ended and not state["first"]:
            raise lines.reader.fail(f"the file ends {what}, without a line end")
        state["first"] = False
        return line

    key = nxt("where an entry's keywords were expected")
    if key.startswith("$"):
        return None
    entry = _entry(key=f"{key}\r\n", text=f"{key}\r\n")
    parts = [entry.text]
    size = len(entry.text)
    while not (line := nxt("in an entry's text")).startswith("#"):
        if size >= _ENTRY_ROOM:
            continue
        piece = line[: _ENTRY_ROOM - size]
        parts.append(piece)
        size += len(piece)
        if size + 2 < _ENTRY_ROOM:
            parts.append("\r\n")
            size += 2
    entry.text = "".join(parts)
    if len(entry.text) >= _ENTRY_ROOM:
        entry.text = entry.text[: _ENTRY_ROOM - len(_TRUNCATED)] + _TRUNCATED
        if loading:
            mud_log("SYSERR: Help entry exceeded buffer space: {}", key)
    level = [entry.min_level]
    if scan_ints(line[1:], level) != 1:
        entry.min_level = 0
        if loading:
            mud_log("SYSERR: Help entry does not have a min level. {}", entry.key)
    else:
        entry.min_level = level[0]
    return entry


def _each_keyword(key: str, fn: Callable[[str, int], None]) -> None:
    """Each of an entry's keywords, as fn(keyword, n) with n from 0 (quirk: an empty "" ends them)."""
    n = 0
    while True:
        word, key = take_quoted(key)
        if not word:
            return
        fn(word, n)
        n += 1


def _read_entries(reader: TextReader, loading: bool, fn: Callable[[_entry], None]) -> None:
    lines = _help_lines(reader)
    first = True
    while True:
        entry = _read_entry(lines, first, loading)
        first = False
        if entry is None:
            return
        fn(entry)


def count_help_keywords(reader: TextReader) -> int:
    """How many keywords the file's entries have, read as far as it can be (the boot's count)."""
    count = [0]

    def count_one(entry: _entry) -> None:
        def add(_word: str, _n: int) -> None:
            count[0] += 1

        _each_keyword(entry.key, add)

    with contextlib.suppress(load_error):
        _read_entries(reader.copy(), False, count_one)
    return count[0]


def read_help_file(g: GameWorld, reader: TextReader) -> None:
    def add_entry(entry: _entry) -> None:
        def add(keyword: str, n: int) -> None:
            g.help_table.append(
                help_index_element(keywords=keyword, entry=entry.text, duplicate=n, min_level=entry.min_level)
            )

        _each_keyword(entry.key, add)

    _read_entries(reader, True, add_entry)


def sort_help(g: GameWorld) -> None:
    """The table in its keywords' order, ignoring case (as strcasecmp()); stable, as glibc's qsort() was: an entry's
    keywords stay in the order the file gave them."""
    g.help_table.sort(key=lambda h: lower(h.keywords))


def save_help(g: GameWorld) -> bool:
    out = text_writer(f"{HLP_PREFIX}{HELP_FILE}")
    for el in g.help_table:
        if el.duplicate:
            continue
        text = (el.entry or "Empty\r\n").replace("\r", "")
        out.write(f"{text}#{el.min_level:d}\n")
    out.write("$~\n")
    return out.commit()

"""The news file, text/news, as libs/dbat/src/commands/wizard/comm.cpp reads it: entries, each a heading "#<number>
<title>" and its text."""

from __future__ import annotations

from dbat.legacy.text import LineCursor, TextReader, scanf
from dbat.util.args import skip_spaces
from dbat.util.ctype import is_alpha, is_digit
from dbat.util.formatting import str_format
from dbat.util.stringutils import str_eq_nocase

__all__ = ["entry", "headings", "next_number"]


def _heading(line: str) -> tuple[int, str] | None:
    """An entry's heading, "#<number> <title>", read as sscanf()'s "#%d %50[0-9a-zA-Z,.!' ]" read it: its number and
    title (up to 50 letters, digits, spaces and ",.!'"; "" if it has none), or None if it has no number."""
    if not line.startswith("#"):
        return None
    s = scanf(line[1:], "%d")
    if s.read != 1:
        return None
    rest = skip_spaces(s.rest)
    length = 0
    while length < min(len(rest), 50) and (is_alpha(rest[length]) or is_digit(rest[length]) or rest[length] in ",.!' "):
        length += 1
    return s[0], rest[:length]


def entry(reader: TextReader, lookup: int) -> str | None:
    """The entry numbered lookup, as shown: its heading, then its text with repeated lines left out; None if it isn't
    there."""
    title = ""
    lines = LineCursor(reader)
    lastline = ""
    buf: str | None = None
    done, first = False, True
    while not lines.eof and not done:
        lines.next()
        heading = _heading(lines.line)
        if heading is None or heading[0] != lookup:
            continue
        nr, got = heading
        if got:
            title = got
        rule = "@w--------------------------------------------------------------\n"
        buf = str_format(rule + "@cNum@W: @D(@G{:>3d}@D)                @cTitle@W: @g{:<50}@n\n", nr, title)
        while not lines.eof and not done:
            lines.next()
            line = lines.line
            if line[:1] == "#":
                done = True
            elif first:
                first = False
                buf += str_format("{}\n@w--------------------------------------------------------------\n", line)
                lastline = line
            elif not str_eq_nocase(line, lastline):
                buf += str_format("{}\n", line)
                lastline = line
    return buf


def headings(reader: TextReader) -> tuple[int, str]:
    """The headings of the entries, as listed, and how many there are."""
    title = ""
    lines = LineCursor(reader)
    entries = 0
    buf = ""
    while not lines.eof:
        lines.next()
        if lines.line[:1] != "#":
            continue
        entries += 1
        heading = _heading(lines.line)
        if heading is None:
            continue
        nr, got = heading
        if got:
            title = got
        if not buf:
            buf = "@wNews Entries (Newest at the bottom, to read an entry use 'news (number)')\n"
        buf += str_format("@D[@cNum@W: @D(@G{:>3d}@D) @cTitle@W: @g{:<50}@D]@n\n", nr, title)
    return entries, buf


def next_number(reader: TextReader) -> int:
    """The number the next entry takes, or 0 if the file's numbering is broken."""
    lines = LineCursor(reader)
    entries = lastentry = 0
    while not lines.eof:
        lines.next()
        if lines.line[:1] != "#":
            continue
        entries += 1
        heading = _heading(lines.line)
        if heading is not None:
            lastentry = heading[0]
    if lastentry:
        return lastentry + 1
    return 1 if entries == 0 else 0

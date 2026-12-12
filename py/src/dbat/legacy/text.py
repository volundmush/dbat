"""Reading the game's old text files, as libs/dbat/src/io/reader.cpp: the rules they share, and a reader of a whole
file's text by them (dbat.storage opens the files).

The files are read a line at a time by a few rules that every kind of file shares:
  - a "line" is the next one that isn't blank or a "*" comment, without its line end, cut to READ_SIZE - 1;
  - a "string" is text up to a line ending in "~", its lines joined by "\\r\\n";
  - numbers are read as sscanf()'s %d reads them, and flags as letters ("abD") or a plain number.
TextReader holds a whole file and reads it by these rules, counting lines, so that an error can say where it is.

A line's fields are read as sscanf() reads them, with dbat.util.cscan's scanf() (its names are here too, for the
legacy modules' convenience).
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Self

from dbat.load_error import LoadError
from dbat.util.cscan import (
    Scanned,
    ascii_flags,
    c_atol,
    c_atoll,
    c_strtod,
    scan_float,
    scan_ints,
    scan_range,
    scanf,
    strtof_prefix,
)
from dbat.util.ctype import is_space
from dbat.util.log import mud_log

if TYPE_CHECKING:
    from dbat.flags import GameFlag

__all__ = [
    "LineCursor",
    "Scanned",
    "TextReader",
    "add_string_line",
    "ascii_flags",
    "c_atol",
    "c_atoll",
    "c_strtod",
    "count_hash_records",
    "index_entries",
    "index_with",
    "is_skipped_line",
    "line_text",
    "scan_float",
    "scan_ints",
    "scan_range",
    "scanf",
    "split_lines",
    "strtof_prefix",
    "until_nul",
]


def _encode(text: str) -> bytes:
    return text.encode("utf-8", "surrogateescape")  # as dbat.storage.files encodes a file


def _decode(data: bytes) -> str:
    return data.decode("utf-8", "surrogateescape")


def until_nul(s: str) -> str:
    """s up to its first "\\0", where the C++ that read the file found its string's end."""
    return s.partition("\0")[0]


def is_skipped_line(raw: str) -> bool:
    """Whether get_line() passes over this raw line: a "*" comment, or a blank one."""
    return not raw or raw[0] in "*\n\r"


_LINE_END = re.compile(r"[\r\n]")


def line_text(raw: str) -> str:
    """What get_line() keeps of a raw line: up to its line end."""
    m = _LINE_END.search(raw)
    return raw[: m.start()] if m else raw


def split_lines(text: str) -> list[str]:
    """The text's lines, each without its "\n" (a last line may have none)."""
    return text.removesuffix("\n").split("\n") if text else []


def add_string_line(s: str, raw: str) -> tuple[str, bool]:
    """One raw line added to a string being read as fread_string() reads one: the string, and True if the line ends
    it, with a "~" just before its line end (only a trailing "~" counts). Otherwise the line is added with "\\r\\n"
    after it."""
    m = _LINE_END.search(raw)
    n = m.start() if m else len(raw)
    if n > 0 and raw[n - 1] == "~":
        return s + raw[: n - 1], True
    return s + raw[:n] + "\r\n", False


def count_hash_records(reader: TextReader) -> int:
    """The records of a file: its lines starting with "#"."""
    return sum(line.startswith("#") for line in split_lines(reader.text))


def index_with(index: TextReader, entry: str, number: int) -> str:
    """An index file with entry ("<number>.<kind>") in it, in order by number: the old one's lines, up to its "$",
    with entry before the first numbered past it, or last, unless one of that number is there already."""
    out: list[str] = []
    found = False
    num = 0  # a line that isn't a number keeps the last one's
    for line in index.lines():
        if line[:1] == "$":
            out.append(entry + "\n$\n" if not found else "$\n")
            break
        if not found:
            num = scanf(line, "%d").get(0, num)
            if num == number:
                found = True
            elif num > number:
                found = True
                out.append(f"{entry}\n")
        out.append(f"{line}\n")
    return "".join(out)


def index_entries(text: str) -> list[str]:
    """The entries an index file names, up to its "$": the files of one kind to load, in order (logged if it has no
    "$")."""
    entries: list[str] = []
    for entry in text.split():
        if entry[0] == "$":
            return entries
        entries.append(entry)
    mud_log("SYSERR: index file ends without a '$'")
    return entries


@dataclass(frozen=True, slots=True)
class Place:
    """Where a text_reader is, to come back to with go_back()."""

    pos: int
    line: int
    newlines: int


class TextReader:
    """A whole text file, read by the rules above from the start to the end."""

    __slots__ = ("_line", "_newlines", "_pos", "_unnamed", "name", "text")

    def __init__(self, name: str, text: str) -> None:
        """text, as though it were the file called name."""
        self.name = name
        self.text = text
        self._pos = 0
        self._line = 0
        self._newlines = 0  # the line ends before _pos
        self._unnamed: set[type[GameFlag]] = set()  # the families whose unnamed bits have been logged

    def copy(self) -> Self:
        """Another reader of the same text, at the same place (the C++ copies one to read ahead)."""
        out = type(self)(self.name, self.text)
        out._pos, out._line, out._newlines = self._pos, self._line, self._newlines
        out._unnamed = self._unnamed
        return out

    def flags[E: GameFlag](self, family: type[E], words: Sequence[int], what: str) -> E:
        """The flags of these words. The bits the family doesn't name are dropped, and logged the first time the file
        has any of that family's (what names the record, for the log)."""
        unnamed = family.unnamed(words)
        if unnamed and family not in self._unnamed:
            self._unnamed.add(family)
            mud_log(f"{self.name}: {what} has {family.__name__} bits the game doesn't name ({unnamed:#x}), dropped")
        return family.from_words(words)

    @property
    def line_number(self) -> int:
        """The line the last one read was on, from 1; 0 before any."""
        return self._line

    @property
    def position(self) -> int:
        return self._pos

    def at_end(self) -> bool:
        return self._pos >= len(self.text)

    def raw_line(self) -> str | None:
        """The next raw line, with its "\\n" if it has one, as getline() reads it."""
        if self.at_end():
            return None
        end = self.text.find("\n", self._pos)
        end = len(self.text) if end == -1 else end + 1
        raw = self.text[self._pos : end]
        self._line = self._newlines + 1
        if raw.endswith("\n"):
            self._newlines += 1
        self._pos = end
        return raw

    def bytes(self, n: int) -> str | None:
        """The next n bytes of the file as they are, line ends and all, or None if the file has fewer left. A length
        a file holds counts bytes: the C++ writes the same file. (A length that ends inside a character can't be
        read as characters, and counts as cut short.)"""
        out = self.text[self._pos : self._pos + n]  # n characters are at least n bytes
        data = _encode(out)
        if len(data) < n:
            return None
        out = _decode(data[:n])
        if _encode(out) != data[:n] or not self.text.startswith(out, self._pos):
            return None
        self._newlines += out.count("\n")
        self._line = self._newlines + 1
        self._pos += n
        return out

    def line(self) -> str | None:
        """The next line by get_line()'s rules, or None at the end of the file."""
        while (raw := self.raw_line()) is not None:
            if not is_skipped_line(raw):
                return line_text(raw)
        return None

    def lines(self) -> Iterator[str]:
        """Each line from here on, by get_line()'s rules."""
        while (line := self.line()) is not None:
            yield line

    def records(self, label: str) -> Iterator[int]:
        """The "#<vnum>" records of a file up to its "$" (or a vnum of 99999 or more), each vnum as it is reached,
        the reader then at its record's first line; LoadError, naming label ("obj"), if the file isn't so."""
        vnum = -1  # before the first record; the errors print it so
        any_read = False
        while True:
            line = self.line()
            if line is None:
                if not any_read:
                    raise self.fail(f"the {label} file is empty")
                raise self.fail(
                    f"the file ends after {label} #{vnum:d}, where another or the '$' that ends the file was expected"
                )
            if line.startswith("$"):
                return
            if not line.startswith("#"):
                raise self.fail(
                    f"expected a #<vnum>, or the '$' that ends the file, after {label} #{vnum:d}; got '{line}'"
                )
            last = vnum
            (n,) = scanf(line[1:], "%d")
            if n is None:
                raise self.fail(f"expected a number after the '#', after {label} #{last:d}")
            vnum = n
            any_read = True
            if vnum >= 99999:
                return
            yield vnum

    def tilde_string(self, what: str) -> str:
        """The next string by fread_string()'s rules ("" for an empty one); LoadError naming what if the file ends
        first."""
        s = ""
        while True:
            raw = self.raw_line()
            if raw is None:
                raise self.fail(f"the file ends inside a string, at or near {what}")
            s, done = add_string_line(s, raw)
            if done:
                return s

    def peek_letter(self) -> str | None:
        """The next character that isn't a space, without reading it, as fread_letter() then ungetc() find it; it
        passes over the spaces. None (EOF) at the end."""
        t = self.text
        while self._pos < len(t) and is_space(t[self._pos]):
            if t[self._pos] == "\n":
                self._newlines += 1
            self._pos += 1
        return t[self._pos] if self._pos < len(t) else None

    def here(self) -> Place:
        return Place(self._pos, self._line, self._newlines)

    def go_back(self, p: Place) -> None:
        self._pos, self._line, self._newlines = p.pos, p.line, p.newlines

    def fail(self, message: str) -> LoadError:
        """An error at the line read last."""
        return LoadError(self.name, self._line, message)


class LineCursor:
    """A file's lines by get_line()'s rules, one looked at at a time. At the end of the file next() fails and line is
    "". eof is True once the end has been met: after the last line if it has no line end, else on the read after
    it."""

    __slots__ = ("_in", "eof", "line")

    def __init__(self, reader: TextReader) -> None:
        self._in = reader
        self.line = ""
        self.eof = False

    def next(self) -> bool:
        while (raw := self._in.raw_line()) is not None:
            if not raw.endswith("\n"):
                self.eof = True
            if not is_skipped_line(raw):
                self.line = line_text(raw)
                return True
        self.eof = True
        self.line = ""
        return False

    def string(self, what: str) -> str:
        """A "~" string, as fread_string() read one."""
        text = self._in.tilde_string(what)
        if self._in.at_end() and not self._in.text.endswith("\n"):
            self.eof = True
        return text

    def fail(self, message: str) -> LoadError:
        return self._in.fail(message)

    def flags[E: GameFlag](self, family: type[E], words: Sequence[int], what: str) -> E:
        return self._in.flags(family, words, what)

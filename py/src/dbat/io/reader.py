"""Reading the game's text files, as libs/dbat/src/io/reader.cpp.

The files are read a line at a time by a few rules that every kind of file shares:
  - a "line" is the next one that isn't blank or a "*" comment, without its line end, cut to READ_SIZE - 1;
  - a "string" is text up to a line ending in "~", its lines joined by "\\r\\n";
  - numbers are read as sscanf()'s %d reads them, and flags as letters ("abD") or a plain number.
text_reader holds a whole file and reads it by these rules, counting lines, so that an error can say where it is.

Where the C++ fills in an output argument and returns whether it did, the Python returns the new value, given the
old one to return when nothing is read: `bot = f.number(bot)`.
"""

from __future__ import annotations

import re
from collections.abc import MutableSequence
from dataclasses import dataclass
from fractions import Fraction
from typing import Self

from dbat.consts.maximums import READ_SIZE
from dbat.io.files import decode, encode, read_text
from dbat.io.load_error import load_error
from dbat.util.cfloat import float32_of
from dbat.util.cint import INT64_MAX, INT64_MIN, int32, uint32
from dbat.util.ctype import is_digit, is_space
from dbat.util.log import mud_log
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


_DIGITS = re.compile(r"[0-9]*")  # is_digit()'s, ASCII only
_SPACES = re.compile(r"[ \t\n\v\f\r]*")  # is_space()'s, the C locale's
_SPACED_INT = re.compile(r"[ \t\n\v\f\r]*([+-]?[0-9]+)")  # what scan_ints() reads for one number, when it can


def _read_signed(text: str, at: int) -> tuple[int, int]:
    """The number at text[at:] after a sign, as strtol() (or strtoll()) reads one into 64 bits: past the range, the
    largest of that sign. Returns it and where it ended."""
    negative = False
    if at < len(text) and text[at] in "+-":
        negative = text[at] == "-"
        at += 1
    start = at
    at = _DIGITS.match(text, at).end()  # type: ignore[union-attr] - it always matches, if only nothing
    magnitude = int(text[start:at]) if at > start else 0
    if negative:
        return max(-magnitude, INT64_MIN), at
    return min(magnitude, INT64_MAX), at


def c_atol(text: str) -> int:
    """text as atol() reads it: spaces, a sign and digits, or 0; past a long's range, the largest long of that sign."""
    at = 0
    while at < len(text) and is_space(text[at]):
        at += 1
    if at < len(text) and text[at] in "+-" and (at + 1 >= len(text) or not is_digit(text[at + 1])):
        return 0
    return _read_signed(text, at)[0]


def c_atoll(text: str) -> int:
    """text as atoll() reads it: long and long long are both 64 bits on Linux."""
    return c_atol(text)


def is_skipped_line(raw: str) -> bool:
    """Whether get_line() passes over this raw line: a "*" comment, or a blank one."""
    return not raw or raw[0] in "*\n\r"


_LINE_END = re.compile(r"[\r\n\0]")


def line_text(raw: str) -> str:
    """What get_line() keeps of a raw line: up to its line end, or a "\\0" (quirk), cut to READ_SIZE - 1."""
    m = _LINE_END.search(raw)
    end = m.start() if m else len(raw)
    return raw[: min(end, READ_SIZE - 1)]


def fgets_piece(text: str, buffer: int = READ_SIZE) -> tuple[str, str]:
    """The next piece of text as fgets(buf, buffer) reads one: up to and including a "\\n", but at most buffer - 1,
    so that a longer line comes in several pieces. Returns it and the rest."""
    end = text.find("\n")
    end = len(text) if end == -1 else end + 1
    n = min(end, buffer - 1)
    return text[:n], text[n:]


def chopped_piece(piece: str) -> str:
    """What the old fgets() readers kept of a piece: up to a "\\0", with its last character taken off (quirk:
    whether or not it is the "\\n"). An empty one stays empty."""
    nul = piece.find("\0")
    if nul != -1:
        piece = piece[:nul]
    return piece[:-1]


def add_string_line(s: str, raw: str) -> tuple[str, bool]:
    """One raw line added to a string being read as fread_string() reads one: the string, and True if the line ends
    it, with a "~" just before its line end (only a trailing "~" counts). Otherwise the line is added with "\\r\\n"
    after it."""
    m = _LINE_END.search(raw)
    n = m.start() if m else len(raw)
    if n > 0 and raw[n - 1] == "~":
        return s + raw[: n - 1], True
    return s + raw[:n] + "\r\n", False


def scan_ints(text: str, out: MutableSequence[int]) -> int:
    """Numbers read from text as sscanf(text, "%d %d ...") reads them into out, as many as out holds: how many were
    read, or -1 if the text ran out before the first. Past a long's range, the largest long, then cut to an int
    (quirk)."""
    at = 0
    read = 0
    for i in range(len(out)):
        m = _SPACED_INT.match(text, at)
        if m is not None:  # the usual case, in one step: spaces, a sign and at least one digit
            value = int(m.group(1))
            out[i] = int32(INT64_MIN if value < INT64_MIN else INT64_MAX if value > INT64_MAX else value)
            at = m.end()
            read += 1
            continue
        at = _SPACES.match(text, at).end()  # type: ignore[union-attr]
        if at >= len(text):
            return read if read else -1  # the text ran out: sscanf() says EOF if nothing was read
        digits = at + (1 if text[at] in "+-" else 0)
        if digits >= len(text) or not is_digit(text[digits]):
            return read  # not a number: a sign alone, even at the end, is a mismatch, not the text running out
        value, at = _read_signed(text, at)
        out[i] = int32(value)
        read += 1
    return read


def scan_range(text: str, low: int, high: int) -> tuple[int, int, int]:
    """A range, "<low>-<high>", as sscanf(text, "%d-%d", &low, &high) reads one, up to a "\\0" in text: how many of
    the two it read, and low and high (each as given unless read)."""
    nul = text.find("\0")
    if nul != -1:
        text = text[:nul]
    first = [low]
    read = scan_ints(text, first)
    if read != 1:
        return read, low, high
    low = first[0]
    at = 0
    while at < len(text) and is_space(text[at]):
        at += 1
    if at < len(text) and text[at] in "+-":
        at += 1
    while at < len(text) and is_digit(text[at]):
        at += 1
    if at >= len(text) or text[at] != "-":
        return 1, low, high
    second = [high]
    if scan_ints(text[at + 1 :], second) == 1:
        return 2, low, second[0]
    return 1, low, high


# What strtof() reads: a sign, then infinity, NaN, a hex number or a decimal one
_FLOAT = re.compile(
    r"[+-]?(?:(?P<inf>inf(?:inity)?)|(?P<nan>nan(?:\([0-9A-Za-z_]*\))?)"
    r"|0[xX](?P<hm>[0-9a-fA-F]+\.?[0-9a-fA-F]*|\.[0-9a-fA-F]+)(?:[pP](?P<he>[+-]?[0-9]+))?"
    r"|(?P<dm>[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE](?P<de>[+-]?[0-9]+))?)",
    re.IGNORECASE,
)


def _strtof(text: str) -> tuple[float, int]:
    """The float at the start of text as strtof() reads it, and how much it used (0 for none)."""
    m = _FLOAT.match(text)  # "0x" with no hex digits matches as the number 0, its "x" left
    if not m:
        return 0.0, 0
    negative = text[0] == "-"
    if m.group("inf"):
        return (float("-inf") if negative else float("inf")), m.end()
    if m.group("nan"):
        return (float("-nan") if negative else float("nan")), m.end()
    if m.group("hm") is not None:
        mantissa = m.group("hm")
        whole, _, frac = mantissa.partition(".")
        value = Fraction(int(whole or "0", 16)) + (Fraction(int(frac, 16), 16 ** len(frac)) if frac else 0)
        exp = int(m.group("he") or "0")
        value *= Fraction(2) ** exp
        return float32_of(value, negative), m.end()
    value = Fraction(m.group("dm")) * Fraction(10) ** int(m.group("de") or "0")
    return float32_of(value, negative), m.end()


def strtof_prefix(text: str) -> tuple[float, int]:
    """The float at the start of text as strtof() reads it (no spaces before it), and how much it used (0 for
    none)."""
    return _strtof(text)


def c_strtod(text: str) -> float:
    """text as strtod(text, nullptr) reads it: leading spaces, then the longest number that starts it, rounded once to
    a double; 0.0 if there is none."""
    at = 0
    while at < len(text) and is_space(text[at]):
        at += 1
    m = _FLOAT.match(text, at)
    if not m:
        return 0.0
    negative = text[at] == "-"
    if m.group("inf"):
        return float("-inf") if negative else float("inf")
    if m.group("nan"):
        return float("nan")
    if m.group("hm") is not None:
        whole, _, frac = m.group("hm").partition(".")
        value = Fraction(int(whole or "0", 16)) + (Fraction(int(frac, 16), 16 ** len(frac)) if frac else 0)
        value *= Fraction(2) ** int(m.group("he") or "0")
    else:
        value = Fraction(m.group("dm")) * Fraction(10) ** int(m.group("de") or "0")
    try:
        result = float(value)  # exact rounding, as strtod() rounds
    except OverflowError:
        result = float("inf")
    return -result if negative else result


def scan_float(text: str, x: float) -> tuple[int, float]:
    """A number from text as sscanf(text, "%f") reads one: 1 and the number if it read one, 0 if the text doesn't
    start with one, -1 if there is only space (each with x as it was, unless read)."""
    at = 0
    while at < len(text) and is_space(text[at]):
        at += 1
    if at >= len(text):
        return -1, x
    rest = text[at:]
    nul = rest.find("\0")
    if nul != -1:
        rest = rest[:nul]
    read, used = _strtof(rest)
    if used == 0:
        return 0, x
    # sscanf() takes in what could still become a number, then has read nothing if it doesn't: an exponent's "e" (or
    # a hex number's "p") and sign with no digits after them, or a "0x" with no hex digits
    parsed = rest[:used]
    nxt = rest[used] if used < len(rest) else "\0"
    if not any(c in parsed for c in "iInN"):  # not inf or nan
        hexa = "x" in parsed or "X" in parsed
        digits = parsed[1:] if parsed[0] in "+-" else parsed
        if not hexa and digits == "0" and nxt in "xX":
            return 0, x
        exponent = "pP" if hexa else "eE"
        if not any(c in parsed for c in exponent) and nxt in exponent and nxt != "\0":
            after = used + 1
            if after < len(rest) and rest[after] in "+-":
                after += 1
            if after >= len(rest) or not is_digit(rest[after]):
                return 0, x
    return 1, read


def ascii_flags(word: str, first_letter_bit: int, who: str) -> int:
    """A flags word as asciiflag_conv() reads it: letters a-z for the bits from first_letter_bit (0, or 1 for the old
    affect flags) and A-F for bits 26-31, or a number if it is only digits and "-". Other capitals are ignored, the
    first of them logged, naming what is read as who."""
    flags = 0
    is_num = True
    warned = False
    for ch in word:
        if "a" <= ch <= "z":
            flags |= uint32(1 << (first_letter_bit + ord(ch) - ord("a")))
        elif "A" <= ch <= "F":
            flags |= 1 << (26 + ord(ch) - ord("A"))
        elif "A" <= ch <= "Z" and not warned:
            mud_log("SYSERR: {}: ignoring out-of-range flag letter '{}' in \"{}\".", who, ch, word)
            warned = True
        if not (is_digit(ch) or ch == "-"):
            is_num = False
    if is_num:
        flags = uint32(c_atol(word))
    return uint32(flags)


class fields:
    """A line's fields read one at a time, as sscanf() reads its conversions: each passes over the spaces before it,
    and once one fails the rest fail too. count is how many were read (0, not EOF, when the line runs out first).

        f = fields(line)
        bot = f.number(bot); top = f.number(top); flags = f.word(flags)
        if f.count != 3: ...
    """

    __slots__ = ("_at", "_failed", "_text", "count")

    def __init__(self, text: str) -> None:
        self._text = text
        self._at = 0
        self.count = 0
        self._failed = False

    def _start(self) -> bool:
        if self._failed:
            return False
        while self._at < len(self._text) and is_space(self._text[self._at]):
            self._at += 1
        if self._at >= len(self._text):
            self._failed = True
        return not self._failed

    def _number(self) -> int | None:
        if not self._start():
            return None
        t = self._text
        digits = self._at + (1 if t[self._at] in "+-" else 0)
        if digits >= len(t) or not is_digit(t[digits]):
            self._failed = True
            return None
        value, self._at = _read_signed(t, self._at)
        self.count += 1
        return value

    def number(self, n: int) -> int:
        """%d: a number, held to a long's range and then cut to an int (quirk); n if none was read."""
        v = self._number()
        return n if v is None else int32(v)

    def number64(self, n: int) -> int:
        """%lld: a number, held to a long long's range; n if none was read."""
        v = self._number()
        return n if v is None else v

    def number_vnum[V: vnum](self, family: type[V], v: V) -> V:
        """%d into a vnum of family; v if none was read."""
        n = self._number()
        return v if n is None else family(int32(n))

    def number_vnum_or_none[V: vnum](self, family: type[V], v: V | None) -> V | None:
        """%d into a vnum or none: -1 is none; v if nothing was read."""
        n = self._number()
        return v if n is None else vnum_or_none(family, int32(n))

    def word(self, w: str, width: int | None = None) -> str:
        """%s, or %<width>s: a word of up to width characters; w if none was read."""
        if not self._start():
            return w
        t = self._text
        start = self._at
        limit = len(t) if width is None else min(len(t), start + width)
        while self._at < limit and not is_space(t[self._at]):
            self._at += 1
        self.count += 1
        return t[start : self._at]

    def until(self, w: str, stops: str, width: int) -> str:
        """ " %<width>[^stops]": after the spaces, up to width characters none of which is one of stops; w if none
        was read."""
        if not self._start():
            return w
        t = self._text
        start = self._at
        limit = min(len(t), start + width)
        while self._at < limit and t[self._at] not in stops:
            self._at += 1
        if self._at == start:
            self._failed = True
            return w
        self.count += 1
        return t[start : self._at]

    def literal(self, c: str) -> bool:
        """A character in the format, as the "d" of "%dd%d": the next one must be c, with no spaces passed over; it
        isn't counted."""
        if self._failed or self._at >= len(self._text) or self._text[self._at] != c:
            self._failed = True
            return False
        self._at += 1
        return True

    @property
    def rest(self) -> str:
        """What is left of the text after the last field read."""
        return self._text[self._at :]


def read_index(path: str) -> list[str]:
    """The entries an index file names, up to its "$": the files of one kind to load, in order."""
    try:
        text = read_text(path)
    except OSError:
        raise load_error(path, 0, "can't be opened") from None
    entries: list[str] = []
    for entry in text.split():
        if entry[0] == "$":
            return entries
        entries.append(entry)
    mud_log("SYSERR: index file ends without a '$'")
    return entries


@dataclass(frozen=True, slots=True)
class place:
    """Where a text_reader is, to come back to with go_back()."""

    pos: int
    line: int
    newlines: int


class text_reader:
    """A whole text file, read by the rules above from the start to the end."""

    __slots__ = ("_line", "_newlines", "_pos", "name", "text")

    def __init__(self, name: str, text: str) -> None:
        """text, as though it were the file called name."""
        self.name = name
        self.text = text
        self._pos = 0
        self._line = 0
        self._newlines = 0  # the line ends before _pos

    @classmethod
    def open(cls, path: str) -> Self:
        """The file at path; load_error if it can't be read."""
        try:
            return cls(path, read_text(path))
        except OSError:
            raise load_error(path, 0, "can't be opened") from None

    def copy(self) -> text_reader:
        """Another reader of the same text, at the same place (the C++ copies one to read ahead)."""
        out = text_reader(self.name, self.text)
        out._pos, out._line, out._newlines = self._pos, self._line, self._newlines
        return out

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
        data = encode(out)
        if len(data) < n:
            return None
        out = decode(data[:n])
        if encode(out) != data[:n] or not self.text.startswith(out, self._pos):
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

    def tilde_string(self, what: str) -> str:
        """The next string by fread_string()'s rules ("" for an empty one); load_error naming what if the file ends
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

    def here(self) -> place:
        return place(self._pos, self._line, self._newlines)

    def go_back(self, p: place) -> None:
        self._pos, self._line, self._newlines = p.pos, p.line, p.newlines

    def fail(self, message: str) -> load_error:
        """An error at the line read last."""
        return load_error(self.name, self._line, message)


class line_cursor:
    """A file's lines as the old get_line() loops read them, feof() and all. At the end of the file next() fails and
    leaves line as it was (quirk: a loop that tests eof before reading goes round once more on the last line), and
    eof is True once the end has been met: after the last line if it has no line end, else on the read after it."""

    __slots__ = ("_in", "eof", "line")

    def __init__(self, reader: text_reader) -> None:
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
        return False

    def string(self, what: str) -> str:
        """A "~" string, as fread_string() read one."""
        text = self._in.tilde_string(what)
        if self._in.at_end() and not self._in.text.endswith("\n"):
            self.eof = True
        return text

    def fail(self, message: str) -> load_error:
        return self._in.fail(message)

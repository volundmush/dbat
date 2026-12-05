"""C's ways of reading numbers and words, as the C++ read them (with atol(), sscanf(), strtod() and its flags
letters), for files and for what players type alike:

    s = scanf(line, "%d %s %d")       # a tuple: each value, or None where sscanf() would have stopped
    if s.read < 3: ...                # how many were read; s.rest is what is left of the line
"""

from __future__ import annotations

import functools
import re
from collections.abc import MutableSequence
from typing import Any

from dbat.util.cint import uint32
from dbat.util.ctype import is_digit, is_space
from dbat.util.log import mud_log

__all__ = [
    "Scanned",
    "ascii_flags",
    "c_atol",
    "c_atoll",
    "c_strtod",
    "scan_float",
    "scan_ints",
    "scan_range",
    "scanf",
    "strtof_prefix",
]


_DIGITS = re.compile(r"[0-9]*")  # is_digit()'s, ASCII only


_SPACES = re.compile(r"[ \t\n\v\f\r]*")  # is_space()'s, the C locale's


_SPACED_INT = re.compile(r"[ \t\n\v\f\r]*([+-]?[0-9]+)")  # what scan_ints() reads for one number, when it can


def _read_signed(text: str, at: int) -> tuple[int, int]:
    """The number at text[at:] after a sign, as strtol() reads one (digits after an optional sign), however large.
    Returns it and where it ended."""
    negative = False
    if at < len(text) and text[at] in "+-":
        negative = text[at] == "-"
        at += 1
    start = at
    at = _DIGITS.match(text, at).end()  # type: ignore[union-attr] - it always matches, if only nothing
    magnitude = int(text[start:at]) if at > start else 0
    return (-magnitude if negative else magnitude), at


def c_atol(text: str) -> int:
    """text as atol() reads it: spaces, a sign and digits, or 0 (however large the number)."""
    at = 0
    while at < len(text) and is_space(text[at]):
        at += 1
    if at < len(text) and text[at] in "+-" and (at + 1 >= len(text) or not is_digit(text[at + 1])):
        return 0
    return _read_signed(text, at)[0]


def c_atoll(text: str) -> int:
    """text as atoll() reads it: long and long long are both 64 bits on Linux."""
    return c_atol(text)


def scan_ints(text: str, out: MutableSequence[int]) -> int:
    """Numbers read from text as sscanf(text, "%d %d ...") reads them into out, as many as out holds: how many were
    read, or -1 if the text ran out before the first."""
    at = 0
    read = 0
    for i in range(len(out)):
        m = _SPACED_INT.match(text, at)
        if m is not None:  # the usual case, in one step: spaces, a sign and at least one digit
            out[i] = int(m.group(1))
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
        out[i] = value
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


def _float_of(m: re.Match[str], negative: bool) -> float:
    """The float a _FLOAT match reads, as Python rounds it (once, to the nearest double)."""
    if m.group("inf"):
        return float("-inf") if negative else float("inf")
    if m.group("nan"):
        return float("nan")
    if m.group("hm") is not None:
        try:
            value = float.fromhex(f"0x{m.group('hm')}p{m.group('he') or '0'}")
        except OverflowError:
            value = float("inf")
    else:
        value = float(f"{m.group('dm')}e{m.group('de') or '0'}")
    return -value if negative else value


def strtof_prefix(text: str) -> tuple[float, int]:
    """The float at the start of text (no spaces before it), read by strtof()'s rules but into a Python float, and
    how much it used (0 for none)."""
    m = _FLOAT.match(text)  # "0x" with no hex digits matches as the number 0, its "x" left
    if not m:
        return 0.0, 0
    return _float_of(m, text[0] == "-"), m.end()


def c_strtod(text: str) -> float:
    """text as strtod(text, nullptr) reads it: leading spaces, then the longest number that starts it; 0.0 if there
    is none."""
    at = 0
    while at < len(text) and is_space(text[at]):
        at += 1
    m = _FLOAT.match(text, at)
    return _float_of(m, text[at] == "-") if m else 0.0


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
    read, used = strtof_prefix(rest)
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


class _Cursor:
    """A line's fields read one at a time, as sscanf() reads its conversions: each passes over the spaces before it,
    and once one fails the rest fail too. count is how many were read (0, not EOF, when the line runs out first)."""

    __slots__ = ("_at", "_failed", "_text", "count", "ran_out")

    def __init__(self, text: str) -> None:
        self._text = text
        self._at = 0
        self.count = 0
        self._failed = False
        self.ran_out = False  # the text ran out before the first field: sscanf()'s EOF

    def _start(self) -> bool:
        if self._failed:
            return False
        self._at = _SPACES.match(self._text, self._at).end()  # type: ignore[union-attr] - it always matches
        if self._at >= len(self._text):
            self._failed = True
            self.ran_out = self.count == 0
        return not self._failed

    def number(self) -> int | None:
        """%d: a number, or None."""
        if not self._failed and (m := _SPACED_INT.match(self._text, self._at)) is not None:
            self._at = m.end()  # the usual case, in one step: spaces, a sign and at least one digit
            self.count += 1
            return int(m.group(1))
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

    def word(self, width: int | None = None) -> str | None:
        """%s, or %<width>s: a word of up to width characters, or None."""
        if not self._start():
            return None
        t = self._text
        start = self._at
        limit = len(t) if width is None else min(len(t), start + width)
        while self._at < limit and not is_space(t[self._at]):
            self._at += 1
        self.count += 1
        return t[start : self._at]

    def until(self, stops: str, width: int) -> str | None:
        """ " %<width>[^stops]": after the spaces, up to width characters none of which is one of stops, or None."""
        if not self._start():
            return None
        t = self._text
        start = self._at
        limit = min(len(t), start + width)
        while self._at < limit and t[self._at] not in stops:
            self._at += 1
        if self._at == start:
            self._failed = True
            return None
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


class Scanned(tuple[Any, ...]):
    """What scanf() read: each conversion's value (an int for %d, a str for %s and %[), None where it stopped."""

    read: int  # how many were read
    eof: bool  # the text ran out (it was only spaces) before the first: what sscanf() returns EOF for
    rest: str  # what is left of the line after the last one read (or after the spaces before the one that failed)

    def get(self, i: int, otherwise: Any) -> Any:
        """The i-th value, or otherwise if it wasn't read (as sscanf() leaves what it doesn't read as it was)."""
        v = self[i]
        return otherwise if v is None else v


_DIRECTIVE = re.compile(r"%(\d*)(?:(l{0,2}d)|(s)|\[\^([^\]]*)\])|(\s+)|(.)")


@functools.cache
def _compile(fmt: str) -> tuple[tuple[str, int | None, str], ...]:
    """fmt's directives: ("d", None, ""), ("s", width, ""), ("[", width, stops) or ("lit", None, c); its spaces are
    dropped, as every conversion here passes over the spaces before it (a %[ only does after a space, in C; every
    one the C++ reads has one)."""
    out: list[tuple[str, int | None, str]] = []
    for m in _DIRECTIVE.finditer(fmt):
        width = int(m[1]) if m[1] else None
        if m[2]:
            out.append(("d", None, ""))
        elif m[3]:
            out.append(("s", width, ""))
        elif m[4] is not None:
            assert width is not None, f"{fmt}: a %[ needs a width"
            out.append(("[", width, m[4].replace("\\n", "\n")))
        elif m[6] is not None:
            out.append(("lit", None, m[6]))
    return tuple(out)


@functools.cache
def _only_numbers(fmt: str) -> int:
    """How many %d fmt has, if that is all it has; else 0."""
    plan = _compile(fmt)
    return len(plan) if all(kind == "d" for kind, _, _ in plan) else 0


def scanf(text: str, fmt: str) -> Scanned:
    """text read as sscanf(text, fmt) reads it, fmt being one of %d (and %ld, %lld), %s, %<width>s,
    %<width>[^<stops>] and plain characters; each value, or None where it stopped, with how many were read and the
    rest of the line."""
    if n := _only_numbers(fmt):  # the usual case, quickly: a line of numbers, all there
        values: list[Any] = []
        at = 0
        for _ in range(n):
            m = _SPACED_INT.match(text, at)
            if m is None:
                break
            values.append(int(m.group(1)))
            at = m.end()
        else:
            out = Scanned(values)
            out.read, out.eof, out.rest = n, False, text[at:]
            return out
    c = _Cursor(text)
    values = []
    for kind, width, arg in _compile(fmt):
        if kind == "d":
            values.append(c.number())
        elif kind == "s":
            values.append(c.word(width))
        elif kind == "[":
            values.append(c.until(arg, width or 0))
        else:
            c.literal(arg)
    out = Scanned(values)
    out.read = c.count
    out.eof = c.ran_out
    out.rest = c.rest
    return out

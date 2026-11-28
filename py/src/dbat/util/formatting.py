"""std::format, as libstdc++ formats the game's text, and the printf_* helpers of libs/dbat/include/dbat/format.hpp.

Python's own format() differs from std::format in ways that show in the output (PYTHON_PORT.md §0, "Formatting"):
"{}" on a double is the shortest of its fixed and scientific forms ("100", "1e+16", not "100.0" or "1e16"), a bool is
"true" or "false", and a char prints as a character. str_format() follows std::format, and refuses (with FormatError)
what std::format refuses for that type: a precision on an integer, "d" on a string and so on.

A C++ char is passed as a Char, since Python has no character type. One from 0x80 up prints as its byte (a surrogate
escape, see byte_char()). Widths and precisions count what std::format
counts: grapheme clusters, two columns for the wide ones (East Asian, emoji) as the standard lists them. A string
holds characters here, not UTF-8 bytes, and libstdc++ counts characters too, so the two agree.

A vnum prints as its number. Only automatic field numbering ("{}", "{:spec}") is supported: it's all the C++ uses.
"""

from __future__ import annotations

import math
import unicodedata
from collections.abc import Iterator
from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache
from typing import Protocol, cast

from dbat.util.cint import uint32, uint64
from dbat.vnum import vnum

__all__ = [
    "Char",
    "FormatError",
    "as_char",
    "as_pointer",
    "as_unsigned",
    "byte_char",
    "format_value",
    "printf_digits",
    "printf_precision",
    "printf_width",
    "str_format",
]


class FormatError(ValueError):
    """What std::format_error is: a spec the value's type can't take, or a malformed format string."""


@dataclass(frozen=True, slots=True)
class Char:
    """A C++ char: one byte, signed. "{}" and "{:c}" print it as a character, "{:d}" as its (signed) number."""

    code: int  # 0 to 255

    def __post_init__(self) -> None:
        if not 0 <= self.code <= 255:
            raise ValueError(f"not a char: {self.code}")

    @classmethod
    def of(cls, c: str) -> Char:
        """The char of a one-character str (a byte escape stands for its byte): Char.of("S")."""
        code = ord(c)
        return cls(code - 0xDC00 if 0xDC80 <= code <= 0xDCFF else code)

    @property
    def value(self) -> int:
        """The number it holds, as a signed char."""
        return self.code - 256 if self.code >= 128 else self.code

    def __str__(self) -> str:
        return byte_char(self.code)


type Formattable = bool | int | float | str | Char | vnum


def byte_char(code: int) -> str:
    """The byte code (0 to 255) as text: itself below 0x80, else the surrogate escape that UTF-8 with
    "surrogateescape" writes back as that byte, since a lone byte from 0x80 isn't a character of its own."""
    return chr(code) if code < 0x80 else chr(0xDC00 + code)


@dataclass(frozen=True, slots=True)
class _Spec:
    fill: str
    align: str  # "", "<", ">" or "^"
    sign: str  # "", "+", "-" or " "
    alternate: bool
    zero: bool
    width: int
    precision: int | None
    kind: str  # the presentation type, or ""


@lru_cache(maxsize=1024)
def _parse_spec(spec: str) -> _Spec:
    i = 0
    n = len(spec)
    fill, align = " ", ""
    if n >= 2 and spec[1] in "<>^":
        fill, align = spec[0], spec[1]
        i = 2
    elif n >= 1 and spec[0] in "<>^":
        align = spec[0]
        i = 1
    if fill in "{}":
        raise FormatError(f"bad fill in {spec!r}")
    sign = ""
    if i < n and spec[i] in "+- ":
        sign = spec[i]
        i += 1
    alternate = False
    if i < n and spec[i] == "#":
        alternate = True
        i += 1
    zero = False
    if i < n and spec[i] == "0":
        zero = True
        i += 1
    start = i
    while i < n and spec[i].isascii() and spec[i].isdigit():
        i += 1
    width = int(spec[start:i]) if i > start else 0
    precision: int | None = None
    if i < n and spec[i] == ".":
        i += 1
        start = i
        while i < n and spec[i].isascii() and spec[i].isdigit():
            i += 1
        if i == start:
            raise FormatError(f"missing precision in {spec!r}")
        precision = int(spec[start:i])
    kind = spec[i:]
    if len(kind) > 1 or (kind and kind not in "sbBcdoxXaAeEfFgG?"):
        raise FormatError(f"bad spec {spec!r}")
    return _Spec(fill, align, sign, alternate, zero, width, precision, kind)


# The code points std::format counts as two columns ([format.string.std], the width estimate)
_WIDE = (
    (0x1100, 0x115F),
    (0x2329, 0x232A),
    (0x2E80, 0x303E),
    (0x3040, 0xA4CF),
    (0xAC00, 0xD7A3),
    (0xF900, 0xFAFF),
    (0xFE10, 0xFE19),
    (0xFE30, 0xFE6F),
    (0xFF00, 0xFF60),
    (0xFFE0, 0xFFE6),
    (0x1F300, 0x1F64F),
    (0x1F900, 0x1F9FF),
    (0x20000, 0x2FFFD),
    (0x30000, 0x3FFFD),
)


def _columns(ch: str) -> int:
    c = ord(ch)
    return 2 if any(lo <= c <= hi for lo, hi in _WIDE) else 1


class _Segment(Protocol):
    start: int
    end: int


def _clusters(s: str) -> list[tuple[str, int]]:
    """s's grapheme clusters, each with the columns it takes (its first code point's)."""
    if s.isascii():
        return [(ch, 1) for ch in s]
    # typeshed says iter_graphemes() yields str, but 3.15's yields Segments (start and end in s)
    segments = cast(Iterator[_Segment], unicodedata.iter_graphemes(s))
    return [(s[g.start : g.end], _columns(s[g.start])) for g in segments]


def _width(s: str) -> int:
    return len(s) if s.isascii() else sum(w for _, w in _clusters(s))


def _truncate(s: str, columns: int) -> str:
    """The start of s that fits in columns (a cluster that would go past is left out)."""
    if s.isascii():
        return s[:columns]
    out: list[str] = []
    used = 0
    for text, w in _clusters(s):
        if used + w > columns:
            break
        out.append(text)
        used += w
    return "".join(out)


def _pad(text: str, spec: _Spec, default_align: str) -> str:
    gap = spec.width - _width(text)
    if gap <= 0:
        return text
    align = spec.align or default_align
    if align == "<":
        return text + spec.fill * gap
    if align == ">":
        return spec.fill * gap + text
    left = gap // 2
    return spec.fill * left + text + spec.fill * (gap - left)


def _with_sign(negative: bool, digits: str, spec: _Spec, prefix: str = "", zeros: bool = True) -> str:
    """A number's sign, prefix and digits, padded: with zeros after the sign for "0" without an alignment, unless
    zeros is False (infinity and NaN)."""
    sign = "-" if negative else "+" if spec.sign == "+" else " " if spec.sign == " " else ""
    head = sign + prefix
    if zeros and spec.zero and not spec.align:
        digits = digits.rjust(spec.width - len(head), "0")
        return head + digits
    return _pad(head + digits, spec, ">")


def _string(s: str, spec: _Spec) -> str:
    if spec.kind not in ("", "s") or spec.sign or spec.alternate or spec.zero:
        raise FormatError("bad spec for a string")
    if spec.precision is not None:
        s = _truncate(s, spec.precision)
    return _pad(s, spec, "<")


def _integer(v: int, spec: _Spec) -> str:
    if spec.precision is not None:
        raise FormatError("precision on an integer")
    if spec.kind == "c":
        if spec.sign or spec.alternate or spec.zero:
            raise FormatError("bad spec for a char")
        if not -128 <= v <= 127:
            raise FormatError("integer out of range for a char")
        return _pad(byte_char(v & 0xFF), spec, "<")
    if spec.kind in ("", "d"):
        return _with_sign(v < 0, str(abs(v)), spec)
    if spec.kind in "xX":
        digits = f"{abs(v):{spec.kind}}"
        return _with_sign(v < 0, digits, spec, ("0" + spec.kind) if spec.alternate else "")
    if spec.kind in "bB":
        return _with_sign(v < 0, f"{abs(v):b}", spec, ("0" + spec.kind) if spec.alternate else "")
    if spec.kind == "o":
        return _with_sign(v < 0, f"{abs(v):o}", spec, "0" if spec.alternate and v else "")
    raise FormatError(f"bad spec for an integer: {spec.kind!r}")


def _shortest(v: float) -> str:
    """v's shortest round-trip form, fixed or scientific, whichever is shorter (fixed on a tie), as to_chars()
    without a format gives it. Never negative, and v is finite."""
    if v == 0:
        return "0"
    sign, digit_tuple, exponent = Decimal(repr(v)).normalize().as_tuple()
    assert not sign and isinstance(exponent, int)
    digits = "".join(map(str, digit_tuple))
    point = len(digits) + exponent  # where the decimal point goes in digits
    if exponent >= 0:
        fixed = digits + "0" * exponent
    elif point > 0:
        fixed = digits[:point] + "." + digits[point:]
    else:
        fixed = "0." + "0" * -point + digits
    e = point - 1
    scientific = digits[0] + ("." + digits[1:] if len(digits) > 1 else "") + ("e-" if e < 0 else "e+") + f"{abs(e):02d}"
    return fixed if len(fixed) <= len(scientific) else scientific


def _float(v: float, spec: _Spec) -> str:
    if spec.kind not in ("", "f", "F", "e", "E", "g", "G", "a", "A"):
        raise FormatError(f"bad spec for a double: {spec.kind!r}")
    negative = math.copysign(1.0, v) < 0
    a = abs(v)
    if math.isnan(v):
        body = "NAN" if spec.kind.isupper() else "nan"
    elif math.isinf(v):
        body = "INF" if spec.kind.isupper() else "inf"
    elif spec.kind == "":
        body = _shortest(a) if spec.precision is None else format(a, f".{spec.precision}g")
    elif spec.kind in "aA":
        raise FormatError("hex floats aren't ported")
    else:
        precision = 6 if spec.precision is None else spec.precision
        body = format(a, f"{'#' if spec.alternate else ''}.{precision}{spec.kind}")
    return _with_sign(negative, body, spec, zeros=math.isfinite(v))


def format_value(spec: str, value: Formattable) -> str:
    """value formatted by one replacement field's spec (what follows the ":"), as std::format does."""
    s = _parse_spec(spec)
    match value:
        case bool():
            if s.kind in ("", "s"):
                if s.sign or s.alternate or s.zero or s.precision is not None:
                    raise FormatError("bad spec for a bool")
                return _pad("true" if value else "false", s, "<")
            if s.kind == "c":
                raise FormatError("bad spec for a bool")
            return _integer(int(value), s)
        case Char():
            if s.kind in ("", "c", "?"):
                if s.sign or s.alternate or s.zero or s.precision is not None:
                    raise FormatError("bad spec for a char")
                return _pad(str(value), s, "<")
            return _integer(value.value, s)
        case int():
            return _integer(value, s)
        case vnum():  # as its number, with the int's spec
            return _integer(value.value, s)
        case float():
            return _float(value, s)
        case str():
            return _string(value, s)


@lru_cache(maxsize=4096)
def _parse_format(fmt: str) -> tuple[tuple[str, str | None], ...]:
    """fmt as (literal text, spec) pairs: the spec of the field after the text, or None after the last."""
    parts: list[tuple[str, str | None]] = []
    text: list[str] = []
    i = 0
    n = len(fmt)
    while i < n:
        ch = fmt[i]
        if ch == "{":
            if i + 1 < n and fmt[i + 1] == "{":
                text.append("{")
                i += 2
                continue
            end = fmt.find("}", i)
            if end == -1:
                raise FormatError(f"unmatched '{{' in {fmt!r}")
            field = fmt[i + 1 : end]
            if field and field[0] != ":":
                raise FormatError(f"only automatic fields are ported: {fmt!r}")
            if "{" in field:
                raise FormatError(f"nested fields aren't ported: {fmt!r}")
            _parse_spec(field[1:])  # refused when parsed, as std::format checks when compiled
            parts.append(("".join(text), field[1:]))
            text = []
            i = end + 1
        elif ch == "}":
            if i + 1 < n and fmt[i + 1] == "}":
                text.append("}")
                i += 2
                continue
            raise FormatError(f"unmatched '}}' in {fmt!r}")
        else:
            text.append(ch)
            i += 1
    parts.append(("".join(text), None))
    return tuple(parts)


def str_format(fmt: str, *args: Formattable) -> str:
    """fmt with its fields replaced by args, as std::format does."""
    parts = _parse_format(fmt)
    fields = len(parts) - 1
    if len(args) < fields:
        raise FormatError(f"{fields} fields but {len(args)} arguments in {fmt!r}")
    out: list[str] = []
    for i, (text, spec) in enumerate(parts):
        out.append(text)
        if spec is not None:
            v = args[i]
            t = type(v)
            if (t is int and spec in ("", "d")) or (t is str and not spec):  # the common fields, quickly
                out.append(str(v))
            else:
                out.append(format_value(spec, v))
    return "".join(out)


def printf_width(v: Formattable, width: int, left: bool) -> str:
    """v padded as printf's %*s, %-*s and %*d pad it to a width given at run time (a negative width pads on the
    right)."""
    if width < 0:
        left = True
        width = -width
    return format_value(f"{'<' if left else '>'}{width}" if width else "", v)


def printf_precision(s: str, precision: int) -> str:
    """The start of s, as printf's %.*s keeps it (a negative precision keeps it all)."""
    return s if precision < 0 else s[:precision]


def printf_digits(v: int, digits: int) -> str:
    """v as printf's %.Nd prints it: at least digits digits after the sign (none at all for 0 with no digits)."""
    if digits == 0 and v == 0:
        return ""
    return ("-" if v < 0 else "") + str(abs(v)).rjust(digits, "0")


def as_char(v: int) -> Char:
    """v as the char printf's %c prints, the byte it ends in."""
    return Char(v & 0xFF)


def as_unsigned(v: int, bits: int = 32) -> int:
    """v read as unsigned, as printf's %u, %x and %o read it: an int (32 bits) unless bits says otherwise."""
    return uint32(v) if bits == 32 else uint64(v)


def as_pointer(p: object | None) -> str:
    """A pointer as the logs print it: "(nil)" for none. (The C++ prints an address, which no two runs share; this
    prints the object's id.)"""
    return f"0x{id(p):x}" if p is not None else "(nil)"

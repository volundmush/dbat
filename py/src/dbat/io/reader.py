"""Reading the game's text files, as libs/dbat/src/io/reader.cpp. Only the number readers so far."""

from __future__ import annotations

from dbat.util.cint import INT64_MAX, INT64_MIN
from dbat.util.ctype import is_digit, is_space

__all__ = ["c_atol", "c_atoll"]


def c_atol(text: str) -> int:
    """The number text starts with, as atol() (strtol()) reads it: leading whitespace, an optional sign, then digits,
    the rest ignored; 0 if there are none. Past a long's range, the largest long of that sign."""
    at = 0
    n = len(text)
    while at < n and is_space(text[at]):
        at += 1
    negative = False
    if at < n and text[at] in "+-":
        negative = text[at] == "-"
        at += 1
    start = at
    while at < n and is_digit(text[at]):
        at += 1
    if at == start:
        return 0
    value = int(text[start:at])
    if negative:
        return max(-value, INT64_MIN)
    return min(value, INT64_MAX)


def c_atoll(text: str) -> int:
    """As c_atol(): long and long long are both 64 bits on Linux."""
    return c_atol(text)

"""String helpers, as libs/dbat/src/util/stringutils.cpp. The C++ ones that change a string in place return the new
one here. Case and character classes are the C locale's (dbat.util.ctype)."""

from __future__ import annotations

import re
import time
from collections.abc import Sequence

from dbat.util.ctype import is_alpha, is_digit, lower, to_lower, to_upper

__all__ = [
    "CAP",
    "add_commas",
    "asctime_text",
    "count_color_chars",
    "delete_doubledollar",
    "fname",
    "is_abbrev",
    "is_number",
    "levenshtein_distance",
    "pad_coloured",
    "parse_int",
    "prune_crlf",
    "search_block",
    "search_replace",
    "take_int",
    "to_lower",
    "trim",
    "upper_first",
]

_COLOUR_LETTERS = frozenset("nbBcCgGmMrRyYwWkK0234567oeul")


def levenshtein_distance(s1: str, s2: str) -> int:
    """How many letters must be added, removed or changed to turn s1 into s2."""
    above = list(range(len(s2) + 1))
    for i in range(1, len(s1) + 1):
        row = [i] + [0] * len(s2)
        for j in range(1, len(s2) + 1):
            row[j] = min(above[j] + 1, row[j - 1] + 1, above[j - 1] + (0 if s1[i - 1] == s2[j - 1] else 1))
        above = row
    return above[len(s2)]


def count_color_chars(text: str) -> int:
    """How many of text's characters are colour codes, which take no room on the screen: 1 for "@@" (one "@" shows),
    4 for "@[" and 2 for any other "@" code, a lone "@" at the end included."""
    num = 0
    i = 0
    n = len(text)
    while i < n:
        if text[i] != "@":
            i += 1
            continue
        code = text[i + 1] if i + 1 < n else "\0"
        num += 1 if code == "@" else 4 if code == "[" else 2
        i += 2
    return num


def pad_coloured(text: str, width: int) -> str:
    """text padded with spaces to take width columns on the screen, its colour codes not counted."""
    return text.ljust(width + count_color_chars(text))


def trim(s: str) -> str:
    """s without the spaces and tabs at either end."""
    return s.strip(" \t")


def add_commas(num: int) -> str:
    """num with a comma between each group of three digits: 1,234,567."""
    digits = str(num)
    first = 1 if num < 0 else 0  # no comma straight after the sign
    out: list[str] = []
    for i, ch in enumerate(digits):
        if i > first and (len(digits) - i) % 3 == 0:
            out.append(",")
        out.append(ch)
    return "".join(out)


def prune_crlf(txt: str) -> str:
    """txt without the line endings at its end."""
    return txt.rstrip("\r\n")


def delete_doubledollar(s: str) -> str:
    """s with each "$$" made "$"."""
    return s.replace("$$", "$")


def fname(namelist: str) -> str:
    """The first keyword of a name list: its leading letters."""
    i = 0
    while i < len(namelist) and is_alpha(namelist[i]):
        i += 1
    return namelist[:i]


def search_replace(s: str, find: str, replace: str) -> str:
    """Replaces the first find in s, then searches again from the start, until none is left (an empty find changes
    nothing). Quirk (PYTHON_PORT.md §10): a replacement that contains find loops for ever, as the C++ does."""
    if not find:
        return s
    pos = 0
    while (pos := s.find(find, pos)) != -1:
        s = s[:pos] + replace + s[pos + len(find) :]
        pos = pos - (len(find) - 1) if pos >= len(find) - 1 else 0
    return s


def upper_first(s: str) -> str:
    """s with its first character in upper case, colour codes and all (CAP() passes over those)."""
    return to_upper(s[:1]) + s[1:]


def CAP(txt: str) -> str:
    """txt with its first letter capitalised, passing over leading colour codes."""
    i = 0
    while i + 1 < len(txt) and txt[i] == "@" and txt[i + 1] in _COLOUR_LETTERS:
        i += 2
    if i < len(txt):
        return txt[:i] + to_upper(txt[i]) + txt[i + 1 :]
    return txt


def is_abbrev(arg1: str, arg2: str) -> bool:
    """Whether arg1 is a non-empty start of arg2, ignoring case."""
    return bool(arg1) and arg2.lower().startswith(arg1.lower())


_LEADING_INT = re.compile(r"[ \t\n\v\f\r]*([+-]?[0-9]+)")


def parse_int(s: str) -> int:
    """The number s starts with, after any spaces, or 0 if it doesn't start with one: as atoi() read what was typed
    ("12abc" is 12, "abc" is 0), however large the number."""
    taken = take_int(s)
    return 0 if taken is None else taken[0]


def take_int(s: str) -> tuple[int, str] | None:
    """The number s starts with, after any spaces (a sign and at least one digit, however large), and what follows
    it; None if it doesn't start with one."""
    m = _LEADING_INT.match(s)
    return None if m is None else (int(m.group(1)), s[m.end() :])


def search_block(arg: str, items: Sequence[str], exact: bool) -> int:
    """The place of arg in items, ignoring arg's case (not the entries'): the whole entry if exact, else the first
    that starts with arg (an empty arg matches only an empty entry). -1 if there is none, or if arg starts with "!"."""
    if arg.startswith("!"):
        return -1
    low = lower(arg)
    for i, entry in enumerate(items):
        if (low == entry) if exact else (entry == "" if not low else entry.startswith(low)):
            return i
    return -1


def is_number(s: str) -> bool:
    """Whether every character of s is a digit (so "" is a number)."""
    return all(is_digit(c) for c in s)


_DAYS = ("Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat")
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def asctime_text(when: int) -> str:
    """when, in local time, as asctime() writes it ("Mon Nov 23 09:43:00 2026") but without its newline."""
    t = time.localtime(when)
    day = _DAYS[(t.tm_wday + 1) % 7]  # Python counts from Monday, C from Sunday
    return f"{day} {_MONTHS[t.tm_mon - 1]}{t.tm_mday:3d} {t.tm_hour:02d}:{t.tm_min:02d}:{t.tm_sec:02d} {t.tm_year:d}"


def AN(s: str) -> str:
    """The article for s: "an" before a vowel (and for nothing, quirk), else "a"."""
    return "an" if not s or s[0] == "\0" or s[0] in "aeiouAEIOU" else "a"

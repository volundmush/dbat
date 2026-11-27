"""String helpers, as libs/dbat/src/util/stringutils.cpp. The C++ ones that change a string in place return the new
one here. Case and character classes are the C locale's (dbat.util.ctype)."""

from __future__ import annotations

import time
from collections.abc import Sequence

from dbat.io.reader import c_atol
from dbat.util.cint import int32
from dbat.util.ctype import is_alpha, is_digit, lower, to_lower, to_upper

__all__ = [
    "CAP",
    "add_commas",
    "asctime_text",
    "compare_nocase",
    "compare_nocase_n",
    "count_color_chars",
    "delete_doubledollar",
    "fname",
    "is_abbrev",
    "is_number",
    "levenshtein_distance",
    "parse_int",
    "prune_crlf",
    "search_block",
    "search_replace",
    "str_eq_nocase",
    "str_less_nocase",
    "to_lower",
    "trim",
    "until_nul",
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


def str_eq_nocase(a: str, b: str) -> bool:
    """Whether a and b are the same ignoring case, as strcasecmp() finds them."""
    return len(a) == len(b) and lower(a) == lower(b)


def compare_nocase_n(a: str, b: str, n: int | None) -> int:
    """How the first n characters of a and b compare ignoring case, as strncasecmp() finds them: the difference of the
    first lowered characters that differ, the end of either (or a "\\0" in it) reading as a "\\0". None for n is the
    whole of both."""
    limit = max(len(a), len(b)) + 1 if n is None else n
    for i in range(limit):
        ca = ord(to_lower(a[i])) if i < len(a) else 0
        cb = ord(to_lower(b[i])) if i < len(b) else 0
        if ca != cb:
            return ca - cb
        if ca == 0:
            return 0
    return 0


def compare_nocase(a: str, b: str) -> int:
    """How a and b compare ignoring case, as strcasecmp() finds them."""
    return compare_nocase_n(a, b, None)


def str_less_nocase(a: str, b: str) -> bool:
    """Whether a sorts before b ignoring case."""
    return lower(a) < lower(b)


def is_abbrev(arg1: str, arg2: str) -> bool:
    """Whether arg1 is a non-empty start of arg2, ignoring case."""
    return bool(arg1) and len(arg1) <= len(arg2) and str_eq_nocase(arg1, arg2[: len(arg1)])


def parse_int(s: str) -> int:
    """The number s starts with, as atoi() reads it: c_atol() cut to an int."""
    return int32(c_atol(s))


def until_nul(s: str) -> str:
    """s up to its first "\\0", where a C string of it ended."""
    end = s.find("\0")
    return s if end == -1 else s[:end]


def search_block(arg: str, items: Sequence[str], exact: bool) -> int:
    """The place of arg in items, ignoring arg's case (not the entries'): the whole entry if exact, else the first
    that starts with arg (an empty arg matches only an empty entry). -1 if there is none, or if arg starts with "!"."""
    if arg.startswith("!"):
        return -1
    low = lower(until_nul(arg))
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

"""<cctype> in the "C" locale, which the C++ runs in: only ASCII is a space, a digit or a letter, and only A-Z and a-z
change case. Python's own str methods follow Unicode ("\\xa0".isspace() is True, "É".lower() is "é"), so ported
code uses these instead (PORT_HISTORY.md §0, "Character classes")."""

from __future__ import annotations

__all__ = ["SPACES", "is_alpha", "is_digit", "is_punct", "is_space", "lower", "to_lower", "to_upper", "upper"]

SPACES = " \t\n\v\f\r"  # for str.strip(): what isspace() calls a space
_SPACES = frozenset(SPACES)
_LOWER = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")
_UPPER = str.maketrans("abcdefghijklmnopqrstuvwxyz", "ABCDEFGHIJKLMNOPQRSTUVWXYZ")


def is_space(c: str) -> bool:
    """isspace(): space, tab, newline, vertical tab, form feed or carriage return."""
    return c in _SPACES


def is_digit(c: str) -> bool:
    """isdigit(): 0 to 9."""
    return "0" <= c <= "9"


def is_alpha(c: str) -> bool:
    """isalpha(): A to Z or a to z."""
    return "a" <= c <= "z" or "A" <= c <= "Z"


def is_punct(c: str) -> bool:
    """ispunct(): a printable character that is neither a letter, a digit nor a space."""
    return len(c) == 1 and "!" <= c <= "~" and not is_alpha(c) and not is_digit(c)


def to_lower(c: str) -> str:
    """tolower() of one character."""
    return c.translate(_LOWER)


def to_upper(c: str) -> str:
    """toupper() of one character."""
    return c.translate(_UPPER)


def lower(s: str) -> str:
    """s with tolower() applied to each character."""
    return s.translate(_LOWER)


def upper(s: str) -> str:
    """s with toupper() applied to each character."""
    return s.translate(_UPPER)

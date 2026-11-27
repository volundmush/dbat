"""Finding things by name, as libs/dbat/src/systems/search.cpp: so far isname()."""

from __future__ import annotations

from dbat.util.ctype import is_digit
from dbat.util.stringutils import is_abbrev, parse_int, str_eq_nocase

__all__ = ["isname"]


def isname(str_: str, namelist: str) -> bool:
    """Whether str_ is one of namelist's words, or a start of one (but not of a number, unless it is that number)."""
    if not str_ or not namelist:
        return False

    if str_eq_nocase(str_, namelist):  # the easy way
        return True

    start = 0
    while True:
        cut = [i for i in (namelist.find(" ", start), namelist.find("\t", start)) if i != -1]
        end = min(cut) if cut else len(namelist)
        w = namelist[start:end]
        if is_abbrev(str_, w):
            # Don't allow abbreviated numbers, only alpha names need abbreviation. This, I just consider a bug fix,
            # because abbreviating numbers is just asking for trouble. IE: 100 would return true on 1000 --Sryth
            return not (is_digit(str_[0]) and parse_int(str_) != parse_int(w))
        if end == len(namelist):
            return False
        start = end + 1

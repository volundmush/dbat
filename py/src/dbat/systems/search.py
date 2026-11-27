"""Finding things, as libs/dbat/src/systems/search.cpp: so far isname() and finding objects by vnum."""

from __future__ import annotations

from dbat.entities.accessors import obj_by_id
from dbat.registry import id_list
from dbat.structs import GameWorld, obj_data
from dbat.util.ctype import is_digit
from dbat.util.stringutils import is_abbrev, parse_int, str_eq_nocase
from dbat.vnum import obj_vnum

__all__ = ["get_obj_in_list_num", "get_obj_num", "isname"]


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


def get_obj_in_list_num(g: GameWorld, num: obj_vnum, list_: id_list) -> obj_data | None:
    """The first object of the list (newest first) of that vnum."""
    for id_ in list_.ids():
        i = obj_by_id(g, id_)
        if i is not None and i.item_number == num:
            return i
    return None


def get_obj_num(g: GameWorld, nr: obj_vnum) -> obj_data | None:
    """The first object in the world (newest first) of that vnum."""
    for _, i in g.objects.visit():
        if i.item_number == nr:
            return i
    return None

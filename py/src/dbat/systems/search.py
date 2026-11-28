"""Finding things, as libs/dbat/src/systems/search.cpp: by name (isname()), by vnum, and as a character sees them.

The C++ finders take the name and the count ("2.sword" is the second sword) by reference, and change them: the count
goes down as matches are passed, get_number() takes the "2." off the name, and get_char_room_vis() capitalises it as
its scan reaches that comparison (quirk), which the caller then sees too. A search_target holds both, so the Python
finders change it the same way."""

from __future__ import annotations

from dataclasses import dataclass

from dbat.consts import ITEM_LIGHT, NUM_WEARS, find_dots, find_flag
from dbat.entities.accessors import char_by_id, char_get_alias, obj_by_id
from dbat.entities.character_utils import char_can_see, char_can_see_obj, char_is_npc, get_i_name, juggleRaceName
from dbat.entities.iterate import room_people
from dbat.entities.room_utils import room_of
from dbat.flag_set import flag_set
from dbat.registry import id_list
from dbat.structs import GameWorld, char_data, obj_data
from dbat.util.ctype import is_alpha, is_digit, to_lower
from dbat.util.stringutils import CAP, is_abbrev, is_number, parse_int, str_eq_nocase
from dbat.vnum import obj_vnum, room_vnum

__all__ = [
    "find_all_dots",
    "generic_find",
    "get_char_room",
    "get_char_room_vis",
    "get_char_vis",
    "get_char_world_vis",
    "get_number",
    "get_obj_in_equip_vis",
    "get_obj_in_list_num",
    "get_obj_in_list_vis",
    "get_obj_num",
    "get_obj_pos_in_equip_vis",
    "get_obj_vis",
    "get_player_vis",
    "is_name",
    "isname",
    "obj_named_and_visible",
    "search_target",
]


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


@dataclass(slots=True)
class search_target:
    """A finder's name and count, as the C++ passes them by reference; number None is "work it out from the name"."""

    name: str
    number: int | None = None


def get_number(t: search_target) -> int:
    """The count in a "2.name" (taken off the name), 1 for none, 0 for one that isn't a number."""
    dot = t.name.find(".")
    if dot == -1:
        return 1
    number = t.name[:dot]
    t.name = t.name[dot + 1 :]
    if not is_number(number):
        return 0
    return parse_int(number)


def _count(t: search_target) -> int:
    if t.number is None:
        t.number = get_number(t)
    return t.number


def _contains(text: str, part: str) -> bool:
    return part in text


def _goes_by(ch: char_data, i: char_data, name: str) -> bool:
    """Whether name is, or is part of, what ch knows i as: by race, by introduction, or (to or for an immortal or
    NPC) by name."""
    from dbat.commands.informative.rp import readIntro  # rp's commands find things through this module

    def named(known: str) -> bool:
        return str_eq_nocase(known, name) or _contains(known, name)

    if ch.admlevel < 1 and i.admlevel < 1 and not char_is_npc(ch) and not char_is_npc(i):  # noqa: SIM102
        if not named(juggleRaceName(i, True)):
            if readIntro(ch, i) == 1:
                if not named(get_i_name(ch, i)):
                    return False
            else:
                return False
    if ch.admlevel >= 1 or i.admlevel >= 1 or char_is_npc(ch) or char_is_npc(i):  # noqa: SIM102
        if not named(i.name) and not named(juggleRaceName(i, True)):
            if not char_is_npc(ch) and not char_is_npc(i) and readIntro(ch, i) == 1:
                if not named(get_i_name(ch, i)):
                    return False
            else:
                return False
    return True


def _people(g: GameWorld, room: room_vnum | None) -> list[int]:
    r = room_of(g, room)
    return r.people.ids() if r is not None else []


def get_player_vis(g: GameWorld, ch: char_data, t: search_target, inroom: find_flag | None) -> char_data | None:
    _count(t)
    assert t.number is not None
    for _, i in list(g.characters.visit()):
        if char_is_npc(i):
            continue
        if inroom == find_flag.char_room and i.in_room != ch.in_room:
            continue
        if not _goes_by(ch, i, t.name):
            continue
        if not char_can_see(g, ch, i):
            continue
        t.number -= 1
        if t.number != 0:
            continue
        return i
    return None


def get_char_room_vis(g: GameWorld, ch: char_data, t: search_target) -> char_data | None:
    _count(t)
    assert t.number is not None
    # JE 7/18/94 :-) :-)
    if str_eq_nocase(t.name, "self") or str_eq_nocase(t.name, "me"):
        return ch
    # 0.<name> means PC with name
    if t.number == 0:
        return get_player_vis(g, ch, search_target(t.name), find_flag.char_room)

    def found(i: char_data) -> bool:
        if not char_can_see(g, ch, i):
            return False
        assert t.number is not None
        t.number -= 1
        return t.number == 0

    for id_ in _people(g, ch.in_room):
        i = char_by_id(g, id_)
        if i is None:
            continue
        if not t.number:
            break
        npc_or_imm = char_is_npc(i) or char_is_npc(ch) or i.admlevel > 0 or ch.admlevel > 0
        if str_eq_nocase(t.name, "last") and i.lasthit != 0 and i.lasthit == ch.idnum:
            if found(i):
                return i
            continue
        if isname(t.name, i.name) and npc_or_imm and i is not ch:
            if found(i):
                return i
            continue
        if isname(t.name, i.name) and i is ch:
            if found(i):
                return i
            continue
        both_pcs = not char_is_npc(i) and not char_is_npc(ch)
        if both_pcs:
            t.name = CAP(t.name)  # quirk: the caller's name, capitalised as the scan reaches here
            if str_eq_nocase(get_i_name(ch, i), t.name) and i is not ch:
                if found(i):
                    return i
                continue
            t.name = CAP(t.name)
            if _contains(get_i_name(ch, i), t.name) and i is not ch:
                if found(i):
                    return i
                continue
        if not char_is_npc(i):
            t.name = CAP(t.name)
            if juggleRaceName(i, True) == t.name and i is not ch:
                if found(i):
                    return i
                continue
            t.name = CAP(t.name)
            if _contains(juggleRaceName(i, True), t.name) and i is not ch:
                if found(i):
                    return i
                continue
            if juggleRaceName(i, True) == t.name and i is not ch:
                if found(i):
                    return i
                continue
            if _contains(juggleRaceName(i, True), t.name) and i is not ch and found(i):
                return i
    return None


def get_char_world_vis(g: GameWorld, ch: char_data, t: search_target) -> char_data | None:
    _count(t)
    i = get_char_room_vis(g, ch, t)
    if i is not None:
        return i
    assert t.number is not None
    if t.number == 0:
        return get_player_vis(g, ch, search_target(t.name), None)
    for _, tch in list(g.characters.visit()):
        if not t.number:
            break
        if ch.in_room == tch.in_room:
            continue
        if not _goes_by(ch, tch, t.name):
            continue
        t.number -= 1
        if t.number != 0:
            continue
        return tch
    return None


def get_char_vis(g: GameWorld, ch: char_data, t: search_target, where: find_flag) -> char_data | None:
    if where == find_flag.char_room:
        return get_char_room_vis(g, ch, t)
    if where == find_flag.char_world:
        return get_char_world_vis(g, ch, t)
    return None


def obj_named_and_visible(g: GameWorld, ch: char_data, name: str, obj: obj_data) -> bool:
    return isname(name, obj.name) and (char_can_see_obj(g, ch, obj) or obj.type_flag == ITEM_LIGHT)


def get_obj_in_list_vis(g: GameWorld, ch: char_data, t: search_target, list_: id_list) -> obj_data | None:
    _count(t)
    assert t.number is not None
    if t.number == 0:
        return None
    for id_ in list_.ids():
        i = obj_by_id(g, id_)
        if i is None:
            continue
        if not t.number:
            break
        if obj_named_and_visible(g, ch, t.name, i):
            t.number -= 1
            if t.number == 0:
                return i
    return None


def get_obj_vis(g: GameWorld, ch: char_data, t: search_target) -> obj_data | None:
    """An object ch can see: carried, in the room, or anywhere."""
    _count(t)
    assert t.number is not None
    if t.number == 0:
        return None
    i = get_obj_in_list_vis(g, ch, t, ch.carrying)  # scan items carried
    if i is not None:
        return i
    room = room_of(g, ch.in_room)
    if room is not None:
        i = get_obj_in_list_vis(g, ch, t, room.contents)  # scan room
        if i is not None:
            return i
    for _, item in list(g.objects.visit()):  # ok.. no luck yet. scan the entire obj list
        if not t.number:
            break
        if isname(t.name, item.name) and char_can_see_obj(g, ch, item):
            t.number -= 1
            if t.number == 0:
                return item
    return None


def get_obj_pos_in_equip_vis(g: GameWorld, ch: char_data, t: search_target, equipment: list[obj_data | None]) -> int:
    _count(t)
    assert t.number is not None
    if t.number == 0:
        return -1
    for j in range(NUM_WEARS):
        eq = equipment[j]
        if eq is not None and char_can_see_obj(g, ch, eq) and isname(t.name, eq.name):
            t.number -= 1
            if t.number == 0:
                return j
    return -1


def get_obj_in_equip_vis(
    g: GameWorld, ch: char_data, t: search_target, equipment: list[obj_data | None]
) -> obj_data | None:
    pos = get_obj_pos_in_equip_vis(g, ch, t, equipment)
    return None if pos < 0 else equipment[pos]


def _char_at(s: str, i: int) -> str:
    """s[i], or "\0" past its end (and at a "\0" in it), as a C string reads."""
    return s[i] if i < len(s) else "\0"


def is_name(str_: str, namelist: str) -> bool:
    """Whether str_ is one of the words of namelist, whole, ignoring case."""
    if not str_ or not namelist:
        return False
    n = 0  # where in namelist
    while True:
        s = 0
        while True:
            if _char_at(str_, s) == "\0" and not is_alpha(_char_at(namelist, n)):
                return True
            if _char_at(namelist, n) == "\0":
                return False
            if _char_at(str_, s) == "\0" or _char_at(namelist, n) == " ":
                break
            if to_lower(_char_at(str_, s)) != to_lower(_char_at(namelist, n)):
                break
            s += 1
            n += 1
        # skip to next name
        while is_alpha(_char_at(namelist, n)):
            n += 1
        if _char_at(namelist, n) == "\0":
            return False
        n += 1  # first char of new name


def find_all_dots(arg: str) -> tuple[find_dots, str]:
    """ "all", "all.name" or one: which, and arg with any "all." taken off."""
    if arg == "all":
        return find_dots.all, arg
    if arg.startswith("all."):
        return find_dots.alldot, arg[4:]
    return find_dots.indiv, arg


def generic_find(g: GameWorld, arg: str, where: flag_set[find_flag], ch: char_data
                 ) -> tuple[find_flag | None, char_data | None, obj_data | None]:  # fmt: skip
    """The first of what where allows that arg names (a person in the room or the world; an object worn, carried,
    in the room or anywhere), as (which it was, the person, the object). One count goes across all the searches, as
    the C++'s does."""
    from dbat.entities.room_utils import room_of
    from dbat.util.args import take_arg

    name, _ = take_arg(arg)
    if not name:
        return None, None, None
    t = search_target(name)
    t.number = get_number(t)
    if not t.number:
        return None, None, None

    if where.test(find_flag.char_room):  # Find person in room
        found = get_char_room_vis(g, ch, t)
        if found is not None:
            return find_flag.char_room, found, None
    if where.test(find_flag.char_world):
        found = get_char_world_vis(g, ch, t)
        if found is not None:
            return find_flag.char_world, found, None
    if where.test(find_flag.obj_equip):
        for i in range(NUM_WEARS):
            eq = ch.equipment[i]
            if eq is not None and isname(t.name, eq.name):
                t.number -= 1
                if t.number == 0:
                    return find_flag.obj_equip, None, eq
    if where.test(find_flag.obj_inv):
        obj = get_obj_in_list_vis(g, ch, t, ch.carrying)
        if obj is not None:
            return find_flag.obj_inv, None, obj
    if where.test(find_flag.obj_room):
        room = room_of(g, ch.in_room)
        obj = get_obj_in_list_vis(g, ch, t, room.contents) if room is not None else None
        if obj is not None:
            return find_flag.obj_room, None, obj
    if where.test(find_flag.obj_world):
        obj = get_obj_vis(g, ch, t)
        if obj is not None:
            return find_flag.obj_world, None, obj
    return None, None, None


def get_char_room(g: GameWorld, t: search_target, room: room_vnum | None) -> char_data | None:
    """The t.number-th character in room whose alias has t.name, seen or not."""
    number = _count(t)
    if number == 0:
        return None
    for i in room_people(g, room):
        if not t.number:
            break
        if isname(t.name, char_get_alias(i)):
            t.number -= 1
            if t.number == 0:
                return i
    return None

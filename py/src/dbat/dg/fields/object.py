"""An object's script fields, as %object.weight% (fields_obj.cpp): Object.SCRIPT_FIELDS."""

from __future__ import annotations

from collections.abc import Callable

from dbat.consts import (
    VAL_ALL_HEALTH,
    AffFlag,
    ExtraFlag,
    ItemType,
    Size,
)
from dbat.dg.diagnostics import obj_room, script_log
from dbat.dg.fields import FieldQuery, FieldTable
from dbat.dg.fields import number as _number
from dbat.dg.uids import count_items, object_uid, room_uid, uid_text
from dbat.entities import Object
from dbat.entities.flags import set_flag
from dbat.flags import GameFlag
from dbat.util.stringutils import parse_int
from dbat.vnum import raw_or_none

__all__ = ["fields"]


def _has_flag[E: GameFlag](q: FieldQuery, family: type[E], flags: E) -> str:
    """Whether the flag the argument names is set; "0" without an argument."""
    if not q.has_arg():
        return "0"
    flag = family.by_label(q.subfield)
    return "1" if flag is not None and flag in flags else "0"


def _toggle_flag[E: GameFlag](q: FieldQuery, family: type[E], o: Object, field: str) -> str | None:
    """Turns the flag the argument names over in o's field, if it is set, giving "1"; otherwise it isn't a field
    after all."""
    if not q.has_arg():
        return None
    flag = family.by_label(q.subfield)
    flags: E = getattr(o, field)
    if flag is None or flag not in flags:
        return None
    setattr(o, field, flags ^ flag)
    return "1"


def _count_in(q: FieldQuery, o: Object) -> int:
    return count_items(q.g, q.subfield, o.contains)


def _cost(q: FieldQuery, o: Object) -> str:
    if q.has_arg():
        o.cost = max(0, parse_int(q.subfield) + o.cost)
    return _number(o.cost)


def _cost_per_day(q: FieldQuery, o: Object) -> str:
    if q.has_arg():
        o.cost_per_day = max(0, parse_int(q.subfield) + o.cost_per_day)
    return _number(o.cost_per_day)


def _health(q: FieldQuery, o: Object) -> str:
    if q.has_arg():
        o.value[VAL_ALL_HEALTH] = max(1, parse_int(q.subfield) + o.value[VAL_ALL_HEALTH])
        if ExtraFlag.BROKEN in o.extra_flags and o.value[VAL_ALL_HEALTH] >= 100:
            set_flag(o, ExtraFlag.BROKEN, False)
    return _number(o.value[VAL_ALL_HEALTH])


def _name_obj(q: FieldQuery, o: Object) -> str | None:
    if not q.has_arg():
        return o.name
    o.name = f"{o.name} {q.subfield}"
    return o.name


def _shortdesc(q: FieldQuery, o: Object) -> str | None:
    if not q.has_arg():
        return o.short_description
    o.short_description = f"{o.short_description} @wnicknamed @D(@C{q.subfield}@D)@n"
    return o.short_description


def _next_in_list(q: FieldQuery, o: Object) -> str:
    if o.location:
        lst = o.location.contents_ids
    elif o.carried_by is not None:
        lst = o.carried_by.carrying
    elif o.in_obj is not None:
        lst = o.in_obj.contains
    else:
        lst = None
    nxt = lst.after(o.id) if lst is not None else 0
    found = q.g.objects.find(nxt) if nxt else None
    return uid_text(found) if found is not None else ""


def _size_obj(q: FieldQuery, o: Object) -> str:
    if q.has_arg():
        size = Size.find(q.subfield)
        if size is not None:
            o.size = size
    return o.size.label


def _vnum_obj(q: FieldQuery, o: Object) -> str:
    if q.has_arg():  # (one with no prototype matches nothing)
        return _number(int(o.item_number is not None and o.item_number.value == parse_int(q.subfield)))
    return _number(raw_or_none(o.item_number))


def _weight(q: FieldQuery, o: Object) -> str:
    if q.has_arg():
        addition = parse_int(q.subfield)
        before = o.weight
        # an argument of 0, or what isn't a number, makes it weigh nothing
        o.weight = max(0, addition + o.weight) if addition else 0
        o.weight_changed(o.weight - before)
    return _number(o.weight)


def _itemflag(q: FieldQuery, o: Object) -> str:
    if not q.has_arg():
        return "0"
    item = ExtraFlag.by_label(q.subfield)
    return "1" if item is not None and item in o.extra_flags else "0"


def _value(n: int) -> Callable[[FieldQuery, Object], str]:
    return lambda q, o: _number(o.value[n])


def _unknown(q: FieldQuery, o: Object, in_table: bool) -> str:
    """Not a field: one of o's global variables, or logged."""
    if o.script is not None:
        vd = o.script.global_vars.find(q.field)
        if vd is not None:
            return vd.value
    assert q.trig is not None
    script_log(
        q.g, f"Trigger: {q.trig.name}, VNum {q.trig.vnum()}, type: {q.type.id}. unknown object field: '{q.field}'"
    )
    return ""


fields = FieldTable(Object, _unknown)

fields("affects", lambda q, o: _has_flag(q, AffFlag, o.bitvector))
fields("carried_by", lambda q, o: uid_text(o.carried_by) if o.carried_by is not None else "")
fields("contents", lambda q, o: object_uid(o.contains.newest()) if o.contains else "")
fields("cost", _cost)
fields("cost_per_day", _cost_per_day)
fields("count", lambda q, o: _number(_count_in(q, o)) if o.type_flag == ItemType.CONTAINER else "0")
fields("extra", lambda q, o: _has_flag(q, ExtraFlag, o.extra_flags))
fields("has_in", lambda q, o: "1" if o.type_flag == ItemType.CONTAINER and _count_in(q, o) else "0")
fields("health", _health)
fields.path("id", "id")
fields("is_inroom", lambda q, o: room_uid(o.location.vnum) if o.location else "")
fields("is_pc", lambda q, o: "-1")
fields("itemflag", _itemflag)
fields.path("level", "level")
fields("name", _name_obj)
fields("next_in_list", _next_in_list)
fields("place", lambda q, o: str(obj_room(o)))  # where it is, or whoever has it: "#R300", a tile
fields("room", lambda q, o: room_uid(here.vnum) if (here := obj_room(o)) else "")
fields("setaffects", lambda q, o: _toggle_flag(q, AffFlag, o, "bitvector"))
fields("setextra", lambda q, o: _toggle_flag(q, ExtraFlag, o, "extra_flags"))
fields("shortdesc", _shortdesc)
fields("size", _size_obj)
fields.path("timer", "timer")
fields("type", lambda q, o: o.type_flag.label)
for _n in range(8):
    fields(f"val{_n}", _value(_n))
fields("vnum", _vnum_obj)
fields("weight", _weight)
fields("worn_by", lambda q, o: uid_text(o.worn_by) if o.worn_by is not None else "")

"""A room's script fields, as %self.north% (fields_room.cpp): Room.SCRIPT_FIELDS."""

from __future__ import annotations

from collections.abc import Callable

from dbat.consts import (
    DOWN,
    EAST,
    INDIR,
    NORTH,
    NORTHEAST,
    NORTHWEST,
    OUTDIR,
    ROOM_ID_BASE,
    SOUTH,
    SOUTHEAST,
    SOUTHWEST,
    UP,
    WEST,
    RoomFlag,
    sector_types,
)
from dbat.dg.diagnostics import script_log
from dbat.dg.fields import FieldQuery, FieldTable
from dbat.dg.fields import number as _number
from dbat.dg.uids import character_uid, object_uid, room_uid, uid_text
from dbat.entities import Room
from dbat.name_table import type_name
from dbat.util.stringutils import parse_int, str_eq_nocase
from dbat.vnum import raw_or_none, room_vnum

__all__ = ["fields"]


def _exit_field(dir_: int) -> Callable[[FieldQuery, Room], str]:
    """%room.<exit>%: the exit's bits, or with an argument its vnum, key, bits or room; "" with no exit there."""

    def get(q: FieldQuery, r: Room) -> str:
        ex = r.dir_option[dir_]
        if ex is None:
            return ""
        if not q.has_arg() or str_eq_nocase(q.subfield, "bits"):
            return ex.exit_info.mask_label_list() or "None "
        if str_eq_nocase(q.subfield, "vnum"):
            return _number(raw_or_none(ex.to_room))
        if str_eq_nocase(q.subfield, "key"):
            return _number(raw_or_none(ex.key))
        if str_eq_nocase(q.subfield, "room"):
            return room_uid(ex.to_room) if ex.to_room is not None else ""
        return ""  # quirk: any other argument gives nothing, and no warning

    return get


def _contents_room(q: FieldQuery, r: Room) -> str:
    if not q.has_arg():  # the newest thing there
        return object_uid(r.contents.newest()) if r.contents else ""
    for id_ in r.contents.ids():
        obj = q.g.objects.find(id_)
        if obj is not None and raw_or_none(obj.item_number) == parse_int(q.subfield):  # quirk: -1 matches unique ones
            return uid_text(obj)
    return ""


def _roomflag(q: FieldQuery, r: Room) -> str:
    """quirk: the first flag (DARK) never counts as set, as check_flags_by_name_ar gave its index."""
    if not q.has_arg():
        return "0"
    flag = RoomFlag.by_label(q.subfield)
    return "1" if flag is not None and flag != RoomFlag.DARK and flag in r.room_flags else "0"


def _vnum_room(q: FieldQuery, r: Room) -> str:
    if q.has_arg():
        return _number(int(r.number == room_vnum(parse_int(q.subfield))))
    return _number(r.number.value)


_SKY_LOOK = ("sunny", "cloudy", "rainy", "lightning")


def _weather(q: FieldQuery, r: Room) -> str:
    return "" if RoomFlag.INDOORS in r.room_flags else _SKY_LOOK[q.g.weather_info.sky]


def _zone(r: Room):
    assert r.zone is not None
    return r.zone


def _void(q: FieldQuery, r: Room) -> str | None:
    """The void's fields are its global variables, which are the whole game's."""
    if r.number != room_vnum(0):
        return None
    if r.script is None:
        script_log(q.g, "Trigger: {}, Vnum {:d}, type {:d}. Trying to access Global var list of void. Apparently "
                   "this has not been set up!", q.trig.name if q.trig is not None else "none",
                   q.trig.vnum().value if q.trig is not None else -1, q.type)  # fmt: skip
        return ""
    vd = r.script.global_vars.find(q.field)
    return vd.value if vd is not None else ""


def _unknown(q: FieldQuery, r: Room, in_table: bool) -> str:
    """Not a field: one of r's global variables, or logged."""
    if r.script is not None:
        vd = r.script.global_vars.find(q.field)
        if vd is not None:
            return vd.value
    assert q.trig is not None
    script_log(q.g, "Trigger: {}, VNum {:d}, type: {:d}. unknown room field: '{}'", q.trig.name,
               q.trig.vnum(), q.type, q.field)  # fmt: skip
    return ""


fields = FieldTable(Room, _unknown, _void)

fields("contents", _contents_room)
fields("fishing", lambda q, r: "1" if RoomFlag.FISHING in r.room_flags else "0")
fields.path("gravity", "gravity")
fields("id", lambda q, r: _number(r.number.value + ROOM_ID_BASE) if q.g.rooms.find(r.number) is not None else "")
fields.path("name", "name")
fields("people", lambda q, r: character_uid(r.people.newest()) if r.people else "")
fields("roomflag", _roomflag)
fields("sector", lambda q, r: type_name(sector_types, r.sector_type))
fields("vnum", _vnum_room)
fields("weather", _weather)
fields("zonename", lambda q, r: _zone(r).name)
fields("zonenumber", lambda q, r: _number(_zone(r).number.value))
fields("north", _exit_field(NORTH))
fields("east", _exit_field(EAST))
fields("south", _exit_field(SOUTH))
fields("west", _exit_field(WEST))
fields("up", _exit_field(UP))
fields("down", _exit_field(DOWN))
fields("northwest", _exit_field(NORTHWEST))
fields("northeast", _exit_field(NORTHEAST))
fields("southwest", _exit_field(SOUTHWEST))
fields("southeast", _exit_field(SOUTHEAST))
fields("inside", _exit_field(INDIR))
fields("outside", _exit_field(OUTDIR))

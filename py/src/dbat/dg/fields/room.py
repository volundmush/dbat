"""A room's or a tile's script fields, as %self.north% (fields_room.cpp): Room.SCRIPT_FIELDS, and Tile's, the same
table. A tile has no number: its %self.vnum% is -1, and its %self.id% its UID, as %self.place% is."""

from __future__ import annotations

from collections.abc import Callable

from dbat.consts import (
    ROOM_ID_BASE,
    Direction,
    RoomFlag,
)
from dbat.dg.diagnostics import script_log
from dbat.dg.fields import FieldQuery, FieldTable
from dbat.dg.fields import number as _number
from dbat.dg.uids import character_uid, object_uid, room_uid, uid_text
from dbat.entities import Room
from dbat.entities.areas import Tile
from dbat.entities.location import read_place
from dbat.entities.place import Place
from dbat.legacy.planets import PLANET_FLAGS
from dbat.util.stringutils import parse_int
from dbat.vnum import raw_or_none, room_vnum

__all__ = ["fields"]


def _exit_field(dir_: Direction) -> Callable[[FieldQuery, Place], str]:
    """%room.<exit>%: the exit's bits, or with an argument its vnum, key, bits or room; "" with no exit there."""

    def get(q: FieldQuery, r: Place) -> str:
        ex = r.exit(dir_)
        if ex is None:
            return ""
        if not q.has_arg() or q.subfield.lower() == "bits":
            return ex.exit_info.mask_label_list() or "None "
        if q.subfield.lower() == "vnum":
            return _number(raw_or_none(ex.to_room.vnum))
        if q.subfield.lower() == "key":
            return _number(raw_or_none(ex.key))
        if q.subfield.lower() == "room":
            if ex.to_room.grid is not None:
                return str(ex.to_room)  # a tile's UID is its place
            return room_uid(ex.to_room.vnum) if ex.to_room else ""
        assert q.trig is not None
        script_log(
            q.g,
            f"Trigger: {q.trig.name}, VNum {q.trig.vnum()}, type: {q.type.id}. unknown exit field: "
            f"'{q.field}({q.subfield})'",
        )
        return ""

    return get


def _contents_room(q: FieldQuery, r: Place) -> str:
    if not q.has_arg():  # the newest thing there
        return object_uid(r.contents.newest()) if r.contents else ""
    for id_ in r.contents.ids():
        obj = q.g.objects.find(id_)
        if obj is not None and obj.item_number is not None and obj.item_number.value == parse_int(q.subfield):
            return uid_text(obj)
    return ""


def _roomflag(q: FieldQuery, r: Place) -> str:
    if not q.has_arg():
        return "0"
    flag = RoomFlag.by_label(q.subfield)
    if flag in PLANET_FLAGS:  # a planet's is now its zone's (dbat/legacy/planets.py)
        return "1" if r.zone is not None and r.zone.on_planet() == PLANET_FLAGS[flag] else "0"
    return "1" if flag is not None and flag in r.room_flags else "0"


def _vnum_room(q: FieldQuery, r: Place) -> str:
    """Its number (a tile's, -1: no room's); with an argument, whether it is that room."""
    if isinstance(r, Tile):
        return "0" if q.has_arg() else "-1"
    if q.has_arg():
        return _number(int(r.number == read_place(q.subfield)))
    return _number(r.number.value)


def _weather(q: FieldQuery, r: Place) -> str:
    return "" if RoomFlag.INDOORS in r.room_flags else q.g.weather_info.sky.label


def _void(q: FieldQuery, r: Place) -> str | None:
    """The void's fields are its global variables, which are the whole game's."""
    if isinstance(r, Tile) or r.number != room_vnum(0):
        return None
    if r.script is None:
        script_log(
            q.g,
            f"Trigger: {q.trig.name if q.trig is not None else 'none'}, Vnum "
            f"{q.trig.vnum().value if q.trig is not None else -1}, type {q.type.id}. Trying to access Global var list "
            "of void. Apparently "
            "this has not been set up!",
        )
        return ""
    vd = r.script.global_vars.find(q.field)
    return vd.value if vd is not None else ""


def _id(q: FieldQuery, r: Place) -> str:
    if isinstance(r, Tile):
        return str(r.location)
    return _number(r.number.value + ROOM_ID_BASE) if q.g.rooms.find(r.number) is not None else ""


def _unknown(q: FieldQuery, r: Place, in_table: bool) -> str:
    """Not a field: one of r's global variables, or logged."""
    if r.script is not None:
        vd = r.script.global_vars.find(q.field)
        if vd is not None:
            return vd.value
    assert q.trig is not None
    script_log(q.g, f"Trigger: {q.trig.name}, VNum {q.trig.vnum()}, type: {q.type.id}. unknown room field: '{q.field}'")
    return ""


fields = FieldTable(Room, _unknown, _void)
Tile.SCRIPT_FIELDS = fields

fields("contents", _contents_room)
fields("fishing", lambda q, r: "1" if RoomFlag.FISHING in r.room_flags else "0")
fields.path("gravity", "gravity")
fields("id", lambda q, r: _id(q, r))
fields.path("name", "name")
fields("place", lambda q, r: str(r.location))  # "#R300"
fields("planet", lambda q, r: (r.zone.on_planet() if r.zone is not None else None) or "")
fields("people", lambda q, r: character_uid(r.people.newest()) if r.people else "")
fields("roomflag", _roomflag)
fields("sector", lambda q, r: r.sector_type.label)
fields("vnum", _vnum_room)
fields("weather", _weather)
fields("zonename", lambda q, r: r.zone.name if r.zone is not None else "")  # (a tile's Grid may have none)
fields("zonenumber", lambda q, r: _number(r.zone.number.value) if r.zone is not None else "")
fields("north", _exit_field(Direction.NORTH))
fields("east", _exit_field(Direction.EAST))
fields("south", _exit_field(Direction.SOUTH))
fields("west", _exit_field(Direction.WEST))
fields("up", _exit_field(Direction.UP))
fields("down", _exit_field(Direction.DOWN))
fields("northwest", _exit_field(Direction.NORTHWEST))
fields("northeast", _exit_field(Direction.NORTHEAST))
fields("southwest", _exit_field(Direction.SOUTHWEST))
fields("southeast", _exit_field(Direction.SOUTHEAST))
fields("inside", _exit_field(Direction.INSIDE))
fields("outside", _exit_field(Direction.OUTSIDE))

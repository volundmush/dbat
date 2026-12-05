"""House files, house/<vnum>.house, as libs/dbat/src/db/house.cpp: the records of the objects left in a house
(dbat.legacy.object_records), with no header."""

from __future__ import annotations

from dbat.consts import ExtraFlag
from dbat.entities import Object
from dbat.entities.relocate import obj_to_room
from dbat.legacy import object_records
from dbat.legacy.object_records import bag_rows, record_kind
from dbat.legacy.text import LineCursor, TextReader
from dbat.registry import id_list
from dbat.structs import GameWorld
from dbat.vnum import room_vnum

__all__ = ["dumps", "loads"]


def _save(g: GameWorld, list_: id_list, out: list[str], location: int) -> None:
    """The records of a list of objects (taking their weight off their containers, until _restore_weight())."""
    saved: list[Object] = []
    ids = list_.ids()

    # Newest first, an object that isn't to be rented is passed over, but only one at a time: the one after it is
    # saved whatever it is. That is how the old recursion along the list behaved, and what the house files hold.
    i = 0
    while i < len(ids):
        obj = g.objects.find(ids[i])
        if obj is not None and ExtraFlag.NORENT in obj.extra_flags and i + 1 < len(ids):
            i += 1
            obj = g.objects.find(ids[i])
        elif obj is not None and ExtraFlag.NORENT in obj.extra_flags:
            obj = None
        if obj is not None:
            saved.append(obj)
        i += 1

    # Oldest first, each after what it contains.
    for obj in reversed(saved):
        _save(g, obj.contains, out, min(0, location) - 1)
        out.append(object_records.dumps(obj, location))
        tmp = obj.in_obj
        while tmp is not None:
            tmp.weight = tmp.weight - obj.weight
            tmp = tmp.in_obj


def _restore_weight(g: GameWorld, list_: id_list) -> None:
    for id_ in list_.ids():
        obj = g.objects.find(id_)
        if obj is not None:
            _restore_weight(g, obj.contains)
            outer = obj.in_obj
            if outer is not None:
                outer.weight = outer.weight + obj.weight


def dumps(g: GameWorld, contents: id_list) -> str:
    """A house's file: the records of what is in it."""
    out: list[str] = []
    _save(g, contents, out, 0)
    _restore_weight(g, contents)
    return "".join(out)


def loads(g: GameWorld, reader: TextReader, vnum: room_vnum) -> None:
    """A house file's objects, put back in the house; load_error if a record is broken partway through."""
    in_ = LineCursor(reader)
    in_.next()
    rows = bag_rows(g, None, vnum)

    def loaded(temp: Object, locate: int) -> None:
        obj_to_room(temp, vnum)
        rows.place(temp, locate)

    object_records.loads(g, in_, record_kind.house, loaded)
    rows.spill_all()  # those whose container never came

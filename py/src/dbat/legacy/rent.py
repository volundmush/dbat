"""Players' rent files, plrobjs/<bucket>/<name>.new, as libs/dbat/src/db/objsave.cpp: a header line, "<rent code>
<when> <cost> <gold> <bank> <items>", then the records of what they carry and wear (dbat.legacy.object_records).
"""

from __future__ import annotations

from dataclasses import dataclass

from dbat.consts import Rent, WearSlot
from dbat.entities import Character, Object
from dbat.legacy import object_records
from dbat.legacy.text import scanf
from dbat.registry import id_list
from dbat.structs import GameWorld

__all__ = ["Header", "dumps", "read_header"]


@dataclass(slots=True)
class Header:
    """A rent file's first line: "<rent code> <when> <cost> <gold> <bank> <items>", 0 for any it doesn't have."""

    rentcode: Rent | None = Rent.UNDEFINED  # None: a code there isn't
    netcost: int = 0
    gold: int = 0
    account: int = 0
    nitems: int = 0
    timed: int = 0


def read_header(line: str, rentcode: Rent | None) -> Header:
    """The header line; rentcode if it has no code."""
    h = Header(rentcode=rentcode)
    s = scanf(line, "%d %lld %d %d %d %d")
    if s.read >= 1:
        h.rentcode = Rent.by_id(s[0])
    h.timed, h.netcost, h.gold = s.get(1, h.timed), s.get(2, h.netcost), s.get(3, h.gold)
    h.account, h.nitems = s.get(4, h.account), s.get(5, h.nitems)
    return h


def _save(g: GameWorld, obj: Object | None, out: list[str], location: int) -> None:
    """obj's record after what it contains, taking their weight off the containers until _restore_weight()."""
    if obj is None:
        return
    _save_list(g, obj.contains, out, min(0, location) - 1)
    out.append(object_records.dumps(obj, location))
    tmp = obj.in_obj
    while tmp is not None:
        tmp.weight = tmp.weight - obj.weight
        tmp = tmp.in_obj


def _save_list(g: GameWorld, list_: id_list, out: list[str], location: int) -> None:
    """The objects of list_, oldest first, as the files have always had them."""
    for id_ in list_.ids_oldest_first():
        _save(g, g.objects.find(id_), out, location)


def _restore_weight(g: GameWorld, obj: Object | None) -> None:
    if obj is not None:
        _restore_weight_list(g, obj.contains)
        outer = obj.in_obj
        if outer is not None:
            outer.weight = outer.weight + obj.weight


def _restore_weight_list(g: GameWorld, list_: id_list) -> None:
    for id_ in list_.ids():
        _restore_weight(g, g.objects.find(id_))


def dumps(ch: Character, rentcode: Rent, cost: int) -> str:
    """ch's rent file: the header, what they wear (each by its place) and what they carry."""
    g = ch.world
    out = [f"{rentcode.id:d} {g.now():d} {cost:d} {ch.gold:d} {ch.bank_gold:d} {0:d}\r\n"]
    for j in WearSlot:
        eq = ch.equipment[j]
        if eq is not None:
            _save(g, eq, out, j.id + 1)
            _restore_weight(g, eq)
    _save_list(g, ch.carrying, out, 0)
    _restore_weight_list(g, ch.carrying)
    return "".join(out)

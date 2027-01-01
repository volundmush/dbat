"""Editing the zone layout's file (dbat/migrate/zones.toml), as the zone studio (zones_studio.py) does: each edit
changes the file's TOML in place with tomlkit, so what Andrew wrote by hand (comments, order, spacing) stays, and is
checked as read_layout checks a file before it is kept (a wrong one leaves the file as it was).

Rooms given to a zone are written in the most lasting form, so that rooms the C++ game adds before the switch still go
the right way:

- a whole place (every room of it) becomes a plain `places` entry, taken from any zone that named or picked it;
- a whole group of a place (layout.py's place_groups) becomes a `{ place, room }` pick, taken from any zone that
  picked it (none is needed if the zone names the place plainly and no other zone picks the group);
- any other room becomes a number in the zone's `rooms` (as runs "a-b"), unless the zone gets it by place already.

A room given is taken out of every other zone's `rooms` first.

A comment inside a zone's table (after its header) moves with it; one above its header stays where it was (tomlkit
keeps it with what comes before)."""

from __future__ import annotations

import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from typing import Annotated, Any, Literal, Protocol, cast

import tomlkit
from pydantic import Field, TypeAdapter
from tomlkit.container import Container
from tomlkit.items import AoT, Array, InlineTable, Table
from tomlkit.toml_document import TOMLDocument

from dbat.migrate.layout import (
    Layout,
    LayoutError,
    PlacePick,
    parse_layout,
    place_groups,
    room_numbers,
)
from dbat.storage.world_json import FileModel, ZoneFile
from dbat.systems.zone_tree import place_of

__all__ = [
    "AREA",
    "DELETE",
    "DROP",
    "EDITS",
    "GIVE",
    "LEFTOVERS",
    "MOVE",
    "NEW",
    "RENUMBER",
    "SET",
    "Edit",
    "Known",
    "LayoutDocument",
    "room_runs",
]

_INDENT = 2  # spaces a zone in a zone is indented by, as the draft writes it
_SETTINGS = ("name", "planet", "numbers", "lifespan", "reset_mode", "builders", "flags", "gravity", "min_level",
             "max_level", "connected")  # fmt: skip
_HEADER = re.compile(r"^\s*\[\[zone(\.zone)*\]\]")


class GIVE(FileModel):
    """The rooms to the zone, in the most lasting form (the module says how)."""

    do: Literal["give"]
    rooms: list[int]
    to: int


class NEW(FileModel):
    """A zone, in parent (at the top if None), after its other zones, with the rooms given to it."""

    do: Literal["new"]
    number: int
    name: str
    parent: int | None = None
    rooms: list[int] = []


class SET(FileModel):
    """A zone's settings (layout.py's LayoutZone's, `connected` as the file says it): None takes one out."""

    do: Literal["set"]
    zone: int
    values: dict[str, Any]


class RENUMBER(FileModel):
    do: Literal["renumber"]
    zone: int
    number: int


class MOVE(FileModel):
    """A zone into another (to the top if None), after the zones in it."""

    do: Literal["move"]
    zone: int
    parent: int | None


class DELETE(FileModel):
    """A zone gone; the zones in it go up to where it was. Its rooms, places and Areas go to the zone it was in
    ("parent"), or are no zone's ("free": connection and the leftovers place them)."""

    do: Literal["delete"]
    zone: int
    rooms: Literal["parent", "free"]


class AREA(FileModel):
    """An Area (by name) to a zone, taken from any other that named it."""

    do: Literal["area"]
    area: str
    to: int


class DROP(FileModel):
    """Rooms taken out of every zone's `rooms` (the rooms no longer in the world)."""

    do: Literal["drop"]
    rooms: list[int]


class LEFTOVERS(FileModel):
    do: Literal["leftovers"]
    number: int


type Edit = Annotated[GIVE | NEW | SET | RENUMBER | MOVE | DELETE | AREA | DROP | LEFTOVERS, Field(discriminator="do")]
EDITS: TypeAdapter[list[Edit]] = TypeAdapter(list[Edit])


@dataclass(slots=True)
class Known:
    """What the edits need to know of the world: its rooms, each room's place (in lower case), how each place is
    spelled, and each place's groups (place_groups)."""

    rooms: set[int] = field(default_factory=set[int])
    place: dict[int, str] = field(default_factory=dict[int, str])
    spelled: dict[str, str] = field(default_factory=dict[str, str])
    groups: dict[str, list[list[int]]] = field(default_factory=dict[str, list[list[int]]])

    @classmethod
    def of(cls, zones: Sequence[ZoneFile]) -> Known:
        known = cls(groups=place_groups(zones))
        for z in zones:
            for r in z.rooms:
                known.rooms.add(r.number)
                if (place := place_of(r.name)) is not None:
                    known.place[r.number] = place.lower()
                    known.spelled.setdefault(place.lower(), place)
        return known

    def of_place(self, key: str) -> set[int]:
        return {n for g in self.groups.get(key, []) for n in g}


def room_runs(numbers: set[int] | Sequence[int]) -> list[int | str]:
    """The numbers as a zone's `rooms`: each alone, or a run "a-b" of three or more."""
    out: list[int | str] = []
    ordered = sorted(set(numbers))
    i = 0
    for j in range(1, len(ordered) + 1):
        if j == len(ordered) or ordered[j] != ordered[j - 1] + 1:
            run = ordered[i:j]
            out += [f"{run[0]}-{run[-1]}"] if len(run) >= 3 else run
            i = j
    return out


@dataclass(slots=True)
class _Zone:
    """A zone's table, where it is (the array of tables it is in, and its place there), how deep, and its parent."""

    table: Table
    holder: AoT
    depth: int
    parent: Table | None


class _Items(Protocol):
    """What of tomlkit's containers is used here, typed (tomlkit's own types are partly unknown)."""

    def get(self, key: str, default: object = None, /) -> object: ...


class _Appends(Protocol):
    def append(self, item: object, /) -> object: ...


def _get(holder: Container | Table, key: str) -> object:
    return cast("_Items", holder).get(key)


def _append(to: Array | AoT, item: object) -> None:
    cast("_Appends", to).append(item)


def _zones_of(holder: Container | Table) -> AoT | None:
    item = _get(holder, "zone")
    return item if isinstance(item, AoT) else None


def _walk(doc: TOMLDocument) -> Iterator[_Zone]:
    def down(holder: AoT, depth: int, parent: Table | None) -> Iterator[_Zone]:
        for t in holder.body:
            yield _Zone(t, holder, depth, parent)
            if (inner := _zones_of(t)) is not None:
                yield from down(inner, depth + 1, t)

    if (top := _zones_of(doc)) is not None:
        yield from down(top, 0, None)


def _list(t: Table, key: str) -> list[Any]:
    item = _get(t, key)
    return list(item.unwrap()) if isinstance(item, Array) else []


def _set_list(t: Table, key: str, values: Sequence[Any]) -> None:
    """t[key] = values, or no key if there are none; a long list (more than 8, or wider than 90) one to a line."""
    if not values:
        if key in t:
            del t[key]
        return
    array = tomlkit.array()
    for v in values:
        if isinstance(v, PlacePick):
            pick = tomlkit.inline_table()
            pick["place"], pick["room"] = v.place, v.room
            _append(array, pick)
        else:
            _append(array, v)
    if len(values) > 8 or len(array.as_string()) > 90:
        array.multiline(True)
    t[key] = array


def _set_rooms(t: Table, numbers: set[int]) -> None:
    """t's rooms, as runs; as they were written if they are the same rooms."""
    if set(room_numbers(_list(t, "rooms"))) != numbers:
        _set_list(t, "rooms", room_runs(numbers))


def _places(t: Table) -> list[str | PlacePick]:
    out: list[str | PlacePick] = []
    for p in _list(t, "places"):
        out.append(PlacePick.model_validate(p, strict=False) if isinstance(p, dict) else cast("str", p))
    return out


def _indent(t: Table, depth: int) -> None:
    """The table, its keys and its zones indented as deep as it now is."""
    t.trivia.indent = " " * (_INDENT * depth)
    for key, item in t.value.body:
        if key is None:
            continue
        if isinstance(item, AoT):
            for inner in item.body:
                _indent(inner, depth + 1)
        elif not isinstance(item, (Table, InlineTable)):
            item.trivia.indent = " " * (_INDENT * depth)


def _tidy(text: str) -> str:
    """A blank line before each zone's header (and the comments right above it)."""
    lines = text.split("\n")
    out: list[str] = []
    for line in lines:
        if _HEADER.match(line):
            at = len(out)
            while at > 0 and out[at - 1].lstrip().startswith("#"):
                at -= 1
            if at > 0 and out[at - 1].strip():
                out.insert(at, "")
        out.append(line)
    return "\n".join(out).rstrip("\n") + "\n"


class LayoutDocument:
    """The layout's file, edited: apply() changes it (all of a list of edits, or none), text() gives it."""

    def __init__(self, text: str = "") -> None:
        self.layout = parse_layout(text)
        self._doc = tomlkit.parse(text)

    def text(self) -> str:
        return self._doc.as_string()

    def apply(self, edits: Sequence[Edit], known: Known) -> Layout:
        """Every edit made, or LayoutError (the file as it was) for what is wrong: with an edit (a zone that isn't
        there) or with the file it would make (read_layout's checks)."""
        doc = tomlkit.parse(self.text())
        for edit in edits:
            _apply(doc, edit, known)
        text = _tidy(doc.as_string())
        layout = parse_layout(text)
        self._doc, self.layout = tomlkit.parse(text), layout
        return layout


def _find(doc: TOMLDocument, number: int) -> _Zone:
    for z in _walk(doc):
        if _get(z.table, "number") == number:
            return z
    raise LayoutError([f"there is no zone {number} in the layout"])


def _holder_for(doc: TOMLDocument, parent: Table | None) -> AoT:
    """The zones of parent (or the top), made if there are none."""
    into: Container | Table = doc if parent is None else parent
    if (zones := _zones_of(into)) is None:
        zones = tomlkit.aot()
        into["zone"] = zones
    return zones


def _take_out(doc: TOMLDocument, z: _Zone) -> None:
    del z.holder[_index(z)]
    if not len(z.holder):
        holder: Container | Table = doc if z.parent is None else z.parent
        del holder["zone"]


def _index(z: _Zone) -> int:
    return next(i for i, t in enumerate(z.holder.body) if t is z.table)


def _put(doc: TOMLDocument, table: Table, parent: Table | None, depth: int) -> None:
    _append(_holder_for(doc, parent), table)
    _indent(table, depth)


def _apply(doc: TOMLDocument, edit: Edit, known: Known) -> None:
    match edit:
        case GIVE(rooms=rooms, to=to):
            _give(doc, set(rooms) & known.rooms, _find(doc, to).table, known)
        case NEW(number=number, name=name, parent=parent, rooms=rooms):
            table = tomlkit.table()
            table["number"], table["name"] = number, name
            if parent is None:
                _put(doc, table, None, 0)
            else:
                above = _find(doc, parent)
                _put(doc, table, above.table, above.depth + 1)
            _give(doc, set(rooms) & known.rooms, table, known)
        case SET(zone=zone, values=values):
            table = _find(doc, zone).table
            for key, value in values.items():
                if key not in _SETTINGS:
                    raise LayoutError([f"zone {zone}: {key!r} isn't a setting"])
                if value is None:
                    if key in table and key not in ("name",):
                        del table[key]
                elif isinstance(value, list):
                    _set_list(table, key, cast("list[Any]", value))
                else:
                    table[key] = value
        case RENUMBER(zone=zone, number=number):
            _find(doc, zone).table["number"] = number
        case MOVE(zone=zone, parent=parent):
            z = _find(doc, zone)
            if parent is not None:
                inside = z.table
                above = _find(doc, parent)
                if above.table is inside or any(w.table is above.table for w in _under(inside)):
                    raise LayoutError([f"zone {zone} can't go into zone {parent}: that is in it"])
            _take_out(doc, z)
            if parent is None:
                _put(doc, z.table, None, 0)
            else:
                above = _find(doc, parent)
                _put(doc, z.table, above.table, above.depth + 1)
        case DELETE(zone=zone, rooms=where):
            _delete(doc, _find(doc, zone), where)
        case AREA(area=area, to=to):
            target = _find(doc, to).table
            for z in _walk(doc):
                _set_list(z.table, "areas", [a for a in _list(z.table, "areas") if a.strip().lower() != area.lower()])
            _set_list(target, "areas", [*_list(target, "areas"), area])
        case DROP(rooms=rooms):
            for z in _walk(doc):
                _set_rooms(z.table, set(room_numbers(_list(z.table, "rooms"))) - set(rooms))
        case LEFTOVERS(number=number):
            doc["leftovers"] = number


def _under(table: Table) -> Iterator[_Zone]:
    """The zones in table, however deep."""

    def down(holder: AoT, depth: int, parent: Table) -> Iterator[_Zone]:
        for t in holder.body:
            yield _Zone(t, holder, depth, parent)
            if (inner := _zones_of(t)) is not None:
                yield from down(inner, depth + 1, t)

    if (zones := _zones_of(table)) is not None:
        yield from down(zones, 1, table)


def _delete(doc: TOMLDocument, z: _Zone, where: Literal["parent", "free"]) -> None:
    if where == "parent":
        if z.parent is None:
            raise LayoutError(
                [f"zone {_get(z.table, 'number')} is at the top: there is no zone for its rooms to go to"]
            )
        up = z.parent
        places = _places(up)
        places += [p for p in _places(z.table) if p not in places]
        _set_list(up, "places", places)
        _set_rooms(up, set(room_numbers(_list(up, "rooms") + _list(z.table, "rooms"))))
        areas = _list(up, "areas")
        _set_list(up, "areas", areas + [a for a in _list(z.table, "areas") if a not in areas])
    inner = _zones_of(z.table)
    children = list(inner.body) if inner is not None else []
    at = _index(z)
    for child in reversed(children):
        z.holder.insert(at + 1, child)
        _indent(child, z.depth)
    if inner is not None:
        del z.table["zone"]
    _take_out(doc, z)


def _by_place(doc: TOMLDocument, known: Known, room: int) -> Table | None:
    """The zone that would get the room by place, as layout.py's plan() gives it: the one picking its group, else the
    first naming its place plainly."""
    key = known.place.get(room)
    if key is None:
        return None
    group = next((g for g in known.groups.get(key, []) if room in g), list[int]())
    plain: Table | None = None
    for z in _walk(doc):
        for p in _places(z.table):
            if isinstance(p, PlacePick):
                if p.place.strip().lower() == key and p.room in group:
                    return z.table
            elif plain is None and p.strip().lower() == key:
                plain = z.table
    return plain


def _give(doc: TOMLDocument, given: set[int], target: Table, known: Known) -> None:
    if not given:
        return
    zones = list(_walk(doc))
    # out of every zone's rooms
    for z in zones:
        if z.table is not target:
            _set_rooms(z.table, set(room_numbers(_list(z.table, "rooms"))) - given)
    mine = set(room_numbers(_list(target, "rooms")))
    covered: set[int] = set()
    for key in sorted({known.place[n] for n in given if n in known.place}):
        spelled = known.spelled.get(key, key)
        every = known.of_place(key)
        if every <= given:  # the whole place: plainly
            for z in zones:
                _set_list(z.table, "places", [p for p in _places(z.table) if _place_key(p) != key])
            _set_list(target, "places", [*_places(target), spelled])
            covered |= every
            continue
        for group in known.groups.get(key, []):
            if not set(group) <= given:
                continue
            for z in zones:  # no other zone's pick of it
                kept = [p for p in _places(z.table)
                        if not (isinstance(p, PlacePick) and _place_key(p) == key and p.room in group)]  # fmt: skip
                _set_list(z.table, "places", kept)
            if _by_place(doc, known, group[0]) is not target:
                _set_list(target, "places", [*_places(target), PlacePick(place=spelled, room=group[0])])
            covered |= set(group)
    by_hand = {n for n in given - covered if _by_place(doc, known, n) is not target}
    _set_rooms(target, (mine - covered) | by_hand)


def _place_key(p: str | PlacePick) -> str:
    return (p.place if isinstance(p, PlacePick) else p).strip().lower()

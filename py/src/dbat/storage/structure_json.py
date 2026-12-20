"""The files of Structures and Vehicles, structures/<number>.json and vehicles/<number>.json (entities/structures.py),
each kind with its index.json holding the next number: what each is and where it stands, who owns it, its hatch, and
what lies on each of its tiles, as a house file's object records (dbat.legacy.houses) for now.

Importing this loads pydantic."""

from __future__ import annotations

import json
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, ConfigDict, ValidationError

from dbat.entities.areas import Coordinates
from dbat.entities.location import GridKind
from dbat.entities.structures import Hatch, Structure
from dbat.legacy import houses
from dbat.legacy.text import TextReader
from dbat.load_error import LoadError
from dbat.storage.world_json import (
    BadDocument,
    place_read,
    place_value,
    prototype_document,
    prototype_file_model,
    prototype_from_document,
)
from dbat.structs import GameWorld
from dbat.util.log import mud_log
from dbat.vnum import room_vnum

__all__ = [
    "StructureDocument",
    "StructureFile",
    "fill_structure",
    "panel_document",
    "structure_document",
    "structure_dumps",
    "structure_from_file",
    "structure_loads",
]


class StructureFile(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(extra="forbid", strict=True)

    format: Literal[1]
    number: int
    prototype: int  # its kind's
    standing: int | str | None = None  # where it is: a room's number, or a tile's place
    owner: int | None = None  # a player's id
    authorized: list[int] = []
    hatch: Literal["open", "closed", "locked"] = "closed"
    fuel: int = 0  # a Vehicle's
    burned: int = 0  # a Vehicle's moves since it last burned fuel
    keywords: str | None = None  # these three: its own, as a ship its player renamed; none, its prototype's
    short_description: str | None = None
    long_description: str | None = None
    stood: int | str | None = None  # one made from rooms: where the house or ship stood then
    old_rooms: dict[str, int] = {}  # and by tile, "x:y:z", the room it was made from
    special: dict[str, Any] | None = None  # its own Layout, if it has one: its kind's prototype's file
    contents: dict[str, str] = {}  # by tile, "x:y:z": the records of the objects on it


def _at(text: str) -> Coordinates:
    words = text.split(":")
    if len(words) != 3 or not all(w.lstrip("-").isdecimal() for w in words):
        raise BadDocument(f"{text!r} isn't a tile's coordinates (x:y:z)")
    return Coordinates(*map(int, words))


def _layout_file(s: Structure) -> dict[str, Any] | None:
    if s.special is None:
        return None
    return prototype_document(s.special).model_dump(mode="json", exclude_defaults=True)


def structure_document(s: Structure) -> StructureFile:
    """Its file, what lies on its tiles with it."""
    contents: dict[str, str] = {}
    for at in sorted(s.tiles):
        records = houses.dumps(s.world, s.tiles[at].contents)
        if records:
            contents[str(at)] = records
    return StructureFile(
        format=1,
        number=s.number,
        prototype=s.prototype,
        standing=place_value(s.standing),
        owner=s.owner,
        authorized=sorted(s.authorized),
        hatch=s.hatch.value,
        fuel=s.fuel,
        burned=s.burned,
        keywords=s.own_keywords,
        short_description=s.own_short,
        long_description=s.own_long,
        stood=place_value(s.stood),
        old_rooms={str(at): s.old_rooms[at].value for at in sorted(s.old_rooms)},
        special=_layout_file(s),
        contents=contents,
    )


def structure_dumps(s: Structure) -> str:
    return structure_document(s).model_dump_json(indent=2, exclude_defaults=True) + "\n"


def structure_loads(g: GameWorld, kind: GridKind, path: str, text: str) -> Structure:
    """A Structure's (or a Vehicle's) file's, put into the world with what lies on its tiles; LoadError if it can't be
    read."""
    try:
        f = StructureFile.model_validate_json(text)
    except ValidationError as e:
        raise LoadError(path, 0, str(e).splitlines()[0]) from None
    return structure_from_file(g, kind, path, f)


def structure_from_file(g: GameWorld, kind: GridKind, path: str, f: StructureFile) -> Structure:
    """structure_loads()'s, from the file's document (the database's, as dbat.storage.kept_json has it); path names
    it in the errors."""
    shelf = g.instances(kind)
    if f.number in shelf:
        raise LoadError(path, 0, f"{kind.name.lower()} #{f.number} is defined twice")
    try:
        special = None
        if f.special is not None:
            try:
                layout = prototype_file_model(kind).model_validate_json(json.dumps(f.special))
            except ValidationError as e:
                raise BadDocument(f"its special layout: {str(e).splitlines()[0]}") from None
            special = prototype_from_document(g, kind, layout)
        s = Structure(
            g,
            kind=kind,
            number=f.number,
            prototype=f.prototype,
            special=special,
            owner=f.owner,
            authorized=set(f.authorized),
            fuel=f.fuel,
            burned=f.burned,
            own_keywords=f.keywords,
            own_short=f.short_description,
            own_long=f.long_description,
            stood=place_read(g, f.stood),
            old_rooms={_at(at): room_vnum(n) for at, n in f.old_rooms.items()},
        )
        s.place_at(place_read(g, f.standing))
        s.hatch = Hatch(f.hatch)
        contents = {_at(at): records for at, records in f.contents.items()}
    except BadDocument as e:
        raise LoadError(path, 0, str(e)) from None
    shelf[s.number] = s
    moved = False
    for at, records in contents.items():
        where = g.grid_tile(s.ref, at)
        if not where.exists():  # (its layout changed since): to its entrance, or the Void
            where = g.grid_tile(s.ref, s.destination) if s.has_tile(s.destination) else g.at(0)
            mud_log(f"{s.label}: what lay at {at}, where it has no tile now, is put at {where}.")
            moved = True
        houses.loads_at(g, TextReader(f"{path} {at}", records), where)
    s.contents_changed = moved  # (putting them back marked it changed)
    return s


class StructureDocument(BaseModel):
    """One as the admin panel has it: its owner and those authorized by name, without what lies inside it."""

    model_config: ClassVar[ConfigDict] = ConfigDict(extra="forbid", strict=True)

    number: int
    prototype: int  # its kind's
    standing: int | str | None = None  # a room's number, or a tile's place
    owner: str = ""  # a player's name; empty, nobody
    authorized: list[str] = []  # players' names
    hatch: Literal["open", "closed", "locked"] = "closed"
    fuel: int = 0  # a Vehicle's
    special: bool = False  # whether it has a layout of its own (shown, not changed, here: the structure command's)


def panel_document(s: Structure) -> StructureDocument:
    g = s.world
    return StructureDocument(
        number=s.number,
        prototype=s.prototype,
        standing=place_value(s.standing),
        owner="" if s.owner is None else g.player_name_or(s.owner, str(s.owner)),
        authorized=sorted(g.player_name_or(i, str(i)) for i in s.authorized),
        hatch=s.hatch.value,
        fuel=s.fuel,
        special=s.special is not None,
    )


def _player(g: GameWorld, name: str) -> int:
    id_ = g.player_id(name)
    if id_ < 0:
        if name.isdecimal() and g.player_name(int(name)) is None:  # (one who is gone, kept by number)
            return int(name)
        raise BadDocument(f"there is no player {name!r}")
    return id_


def fill_structure(g: GameWorld, s: Structure, d: StructureDocument) -> None:
    """What the panel's document says put into it (where it stands, through place_at()); BadDocument if it can't be,
    before anything is changed."""
    if g.prototypes(s.kind).get(d.prototype) is None:
        raise BadDocument(f"there is no {g.prototypes(s.kind).label} {d.prototype}")
    where = place_read(g, d.standing)
    if not where.exists():
        raise BadDocument(f"there is no place {d.standing}")
    if s.would_hold_itself(where):
        raise BadDocument("it can't stand inside itself")
    if d.fuel < 0:
        raise BadDocument("its fuel can't be below 0")
    owner = None if not d.owner else _player(g, d.owner)
    authorized = {_player(g, name) for name in d.authorized}
    s.prototype = d.prototype
    if where != s.standing:
        s.place_at(where)
    s.owner, s.authorized = owner, authorized
    s.hatch = Hatch(d.hatch)
    s.fuel = d.fuel

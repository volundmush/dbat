"""Structures and Vehicles, in the database (the migration's M2b: dbat.storage.kept_json's documents, their files'
with what lies on their tiles as object records): loaded at boot, after the objects' prototypes, each saved at once
when what it is changes (made, moved, its hatch), and with what lies on its tiles on the beat that saves houses, once
that has changed, and at shutdown and copyover."""

from __future__ import annotations

from typing import cast

lazy from pydantic import ValidationError

from dbat.consts import LIB_STRUCTURES, LIB_VEHICLES
from dbat.entities.areas import wake_tiles
from dbat.entities.location import GridKind, Location
from dbat.entities.structures import Hatch, Structure
from dbat.load_error import LoadError
from dbat.storage.world_store import WorldKind
from dbat.structs import GameWorld
from dbat.util.log import mud_log
lazy from dbat.storage import kept_json, structure_json  # lazy: pydantic
lazy from dbat.storage.world import stored
lazy from dbat.storage.world_json import BadDocument
lazy from dbat.systems.zone_reset import furnish

__all__ = [
    "delete_structure_file",
    "instance_folder",
    "load_structures",
    "make_structure",
    "save_changed_structures",
    "save_structure",
    "store_kind",
]

KINDS = (GridKind.STRUCTURE, GridKind.VEHICLE)


def instance_folder(kind: GridKind) -> str:
    """Where their files were kept, and are written out to (dbat.export): their messages name them so."""
    return LIB_VEHICLES if kind is GridKind.VEHICLE else LIB_STRUCTURES


def store_kind(kind: GridKind) -> WorldKind:
    return "vehicles" if kind is GridKind.VEHICLE else "structures"


def load_structures(g: GameWorld, kind: GridKind) -> None:
    """Every Structure (or Vehicle) and what lies on its tiles, and the next one's number, from the database;
    LoadError if one can't be read."""
    folder = instance_folder(kind)
    shelf = g.instances(kind)
    following = g.world_store.counter(store_kind(kind))
    if following is not None:
        shelf.next = following
    for document in cast("list[kept_json.KeptStructureDocument]", g.world_store.all(store_kind(kind))):
        path = f"{folder}{document.number:d}.json"
        try:
            f = kept_json.structure_file(document)
        except (ValidationError, BadDocument) as e:
            raise LoadError(path, 0, str(e).splitlines()[0]) from None
        s = structure_json.structure_from_file(g, kind, path, f)
        if s.layout is None:
            mud_log(f"SYSERR: {s.label}'s prototype, {s.prototype}, is gone: it has no tiles.")
    shelf.next = max([shelf.next, *(n + 1 for n in shelf)])
    if shelf:
        mud_log(f"   {len(shelf)} {kind.name.lower()}s.")


def save_structure(g: GameWorld, s: Structure) -> bool:
    """Writes it, and its kind's next number; False, having logged why, if it couldn't."""
    kind = store_kind(s.kind)
    document = kept_json.kept_structure(structure_json.structure_document(s))

    def work() -> None:
        g.world_store.save(kind, [document])
        g.world_store.set_counter(kind, g.instances(s.kind).next)

    if not stored(g, work, f"SYSERR: Can't write {s.label}."):
        return False
    s.contents_changed = False
    return True


def save_changed_structures(g: GameWorld) -> None:
    """Each whose tiles' contents changed since it was saved."""
    for kind in KINDS:
        for s in g.instances(kind).values():
            if s.contents_changed:
                save_structure(g, s)


def make_structure(
    g: GameWorld, kind: GridKind, prototype: int, where: Location, owner: int | None = None, number: int | None = None
) -> Structure | str:
    """A new one of the prototype, standing there, with the next number (used up), what its tiles' resets put there,
    saved; or why it can't be. (With a number, that one: a destroyed one put back by an undo, with nothing put
    there.)"""
    p = g.prototypes(kind).get(prototype)
    if p is None:
        return f"There is no {g.prototypes(kind).label} {prototype}."
    if not where.exists():
        return "There is no such place."
    shelf = g.instances(kind)
    if number is not None and number in shelf:
        return f"There is a {kind.name.lower()} {number} already."
    n = shelf.next if number is None else number
    s = Structure(g, kind=kind, number=n, prototype=prototype, owner=owner, fuel=p.fuel)  # (a Vehicle full)
    s.place_at(where)
    s.hatch = Hatch.CLOSED
    shelf[s.number] = s
    shelf.next = max(shelf.next, n + 1)
    wake_tiles(s)
    if number is None:
        furnish(s)
    save_structure(g, s)
    return s


def delete_structure_file(s: Structure) -> None:
    """It taken out of the database (its kind's next number stays)."""
    g = s.world
    stored(g, lambda: g.world_store.delete(store_kind(s.kind), s.number), f"SYSERR: Can't delete {s.label}.")

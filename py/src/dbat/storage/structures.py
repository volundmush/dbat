"""Structures' and Vehicles' files (storage/structure_json.py): loaded at boot, after the objects' prototypes, each
saved at once when what it is changes (made, moved, its hatch), and with what lies on its tiles on the beat that saves
houses, once that has changed, and at shutdown and copyover."""

from __future__ import annotations

import os

from dbat.consts import LIB_STRUCTURES, LIB_VEHICLES, AdminLevel, LogLevel
from dbat.entities.location import GridKind, Location
from dbat.entities.structures import Hatch, Structure
from dbat.load_error import LoadError
from dbat.storage import files
from dbat.storage.world import numbered_files
from dbat.structs import GameWorld
from dbat.util.log import mud_log, mudlog
lazy from dbat.storage import structure_json, world_json  # lazy: pydantic

__all__ = [
    "delete_structure_file",
    "instance_folder",
    "load_structures",
    "make_structure",
    "save_changed_structures",
    "save_structure",
]

KINDS = (GridKind.STRUCTURE, GridKind.VEHICLE)


def instance_folder(kind: GridKind) -> str:
    return LIB_VEHICLES if kind is GridKind.VEHICLE else LIB_STRUCTURES


def load_structures(g: GameWorld, kind: GridKind, folder: str | None = None) -> None:
    """Every Structure (or Vehicle) and what lies on its tiles, and the next one's number; LoadError if one can't be
    read. None without a folder for them."""
    folder = instance_folder(kind) if folder is None else folder
    if not os.path.isdir(folder):
        return
    shelf = g.instances(kind)
    following, found = numbered_files(folder)
    if following is not None:
        shelf.next = following
    for n, path, text in found:
        s = structure_json.structure_loads(g, kind, path, text)
        if s.number != n:
            raise LoadError(path, 0, f"holds #{s.number}: its name and its number must agree")
        if s.layout is None:
            mud_log(f"SYSERR: {s.label}'s prototype, {s.prototype}, is gone: it has no tiles.")
    shelf.next = max([shelf.next, *(n + 1 for n in shelf)])
    if shelf:
        mud_log(f"   {len(shelf)} {kind.name.lower()}s.")


def save_structure(g: GameWorld, s: Structure) -> bool:
    """Writes its file (and its kind's index); False, having logged why, if it couldn't."""
    folder = instance_folder(s.kind)
    os.makedirs(folder, exist_ok=True)
    if not files.replace(f"{folder}{s.number:d}.json", structure_json.structure_dumps(s)) or not files.replace(
        f"{folder}index.json", world_json.index_dumps(g.instances(s.kind).next)
    ):
        mudlog(g, LogLevel.BRIEF, AdminLevel.BUILDER, True, f"SYSERR: Can't write {s.label}.")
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
    """A new one of the prototype, standing there, with the next number (used up), saved; or why it can't be. (With a
    number, that one: a destroyed one put back by an undo.)"""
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
    save_structure(g, s)
    return s


def delete_structure_file(s: Structure) -> None:
    """Its file taken away (its kind's index keeps the next number)."""
    try:
        os.remove(f"{instance_folder(s.kind)}{s.number:d}.json")
    except FileNotFoundError:
        pass
    except OSError as e:
        mud_log(f"SYSERR: Can't delete {s.label}'s file: {e}")

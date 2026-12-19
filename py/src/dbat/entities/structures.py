"""Structures and Vehicles (PYTHON_PORT.md, "Places"): Grids that stand in a place, made from a prototype. A prototype
is a Layout (what tiles there are and what each is like, as an Area has) with what the thing looks like from outside;
a Vehicle's also says where its controls are and how much fuel it holds.

Structures and Vehicles share their prototype's Layout: changing a prototype changes every one made from it. Each kind
numbers its prototypes on its own (structure prototype 2 and vehicle prototype 2 are different), and a number is never
used again. They are world content, kept in world/structure_prototypes/ and world/vehicle_prototypes/
(storage/world.py), and belong to no zone. An exit in one leads to a tile of whichever Structure or Vehicle it's in
when written with no number: "#S:1:0:0" (entities/location.py's GridRef)."""

from __future__ import annotations

import copy
import dataclasses
from dataclasses import dataclass
from typing import TYPE_CHECKING

from dbat.entities.areas import Coordinates, Layout
from dbat.entities.location import GridKind

if TYPE_CHECKING:
    from dbat.structs import GameWorld

__all__ = ["Prototype", "Prototypes", "copy_prototype", "delete_prototype", "put_prototype"]


@dataclass(slots=True, eq=False)
class Prototype(Layout):
    """What a Structure or a Vehicle is made from."""

    kind: GridKind = GridKind.STRUCTURE  # STRUCTURE or VEHICLE
    number: int = 0
    keywords: str = ""  # what "look" and "enter" find it by
    short_description: str = ""  # "a small capsule house"
    long_description: str = ""  # how it is shown in the place it stands in: "A small capsule house stands here."
    outside_description: str = ""  # what looking at it shows
    controls: Coordinates | None = None  # a Vehicle's: the tile it is driven from
    fuel: int = 0  # a Vehicle's: how much it holds

    @property
    def key(self) -> str:
        """How a change names it: "#SP2", "#VP2"."""
        return f"#{self.kind.value}P{self.number}"


class Prototypes(dict[int, "Prototype"]):
    """One kind's prototypes, by number, and the next new one's number."""

    __slots__ = ("kind", "next")

    def __init__(self, kind: GridKind) -> None:
        super().__init__()
        self.kind = kind
        self.next = 1  # one is never used again

    @property
    def label(self) -> str:
        return "vehicle prototype" if self.kind is GridKind.VEHICLE else "structure prototype"


def copy_prototype(p: Prototype) -> Prototype:
    """A copy to edit: its Shapes and overrides copied (their exits' places shared)."""
    return dataclasses.replace(p, shapes=copy.deepcopy(p.shapes), overrides=copy.deepcopy(p.overrides))


def put_prototype(g: GameWorld, edited: Prototype) -> Prototype:
    """The edited copy put into the world, as the prototype of its kind and number (the same object, if there was one,
    so that what is made from it sees the change)."""
    shelf = g.prototypes(edited.kind)
    live = shelf.get(edited.number)
    if live is None:
        live = shelf[edited.number] = copy_prototype(edited)
    else:
        for f in dataclasses.fields(Prototype):
            if f.name not in ("world", "kind", "number"):
                setattr(live, f.name, getattr(edited, f.name))
    shelf.next = max(shelf.next, edited.number + 1)
    return live


def delete_prototype(g: GameWorld, kind: GridKind, number: int) -> Prototype | None:
    """The prototype taken out of the world (its number is never used again); None if there was none."""
    return g.prototypes(kind).pop(number, None)

"""Structures and Vehicles (PYTHON_PORT.md, "Places"): Grids that stand in a place, made from a prototype. A prototype
is a Layout (what tiles there are and what each is like, as an Area has) with what the thing looks like from outside;
a Vehicle's also says where its controls are, how much fuel it holds, how fast it goes and whether it warps.

A Structure (a Vehicle is one that moves) stands in a place, its Location, where it is listed after the objects, looked
at and entered by its prototype's keywords; it is never an object, so nothing picks it up. Its tiles are its own, as an
Area's are, and so are its doors: each has copies of its prototype's exits, and its hatch, the way out of the tile it's
entered at, to where it stands, with that hatch's state as its door. Its zone is where it stands' zone, however
deeply nested; it can't stand inside itself. Its file is game state: structures/<n>.json, vehicles/<n>.json
(storage/structures.py).

Structures and Vehicles share their prototype's Layout: changing a prototype changes every one made from it. Each kind
numbers its prototypes on its own (structure prototype 2 and vehicle prototype 2 are different), and a number is never
used again. They are world content, kept in world/structure_prototypes/ and world/vehicle_prototypes/
(storage/world.py), and belong to no zone. An exit in one leads to a tile of whichever Structure or Vehicle it's in
when written with no number: "#S:1:0:0" (entities/location.py's GridRef)."""

from __future__ import annotations

import copy
import dataclasses
import enum
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from dbat.consts import Direction, ExitFlag
from dbat.entities.areas import Coordinates, Layout, Tile, bound_exit, sweep_grid, tile_of
from dbat.entities.location import NOWHERE, GridKind, GridRef, Location
from dbat.entities.room import Exit
from dbat.vnum import obj_vnum, room_vnum

if TYPE_CHECKING:
    from dbat.entities import Zone
    from dbat.entities.areas import TileLook, TileOverride
    from dbat.structs import GameWorld

__all__ = [
    "Hatch",
    "Instances",
    "Prototype",
    "Prototypes",
    "Structure",
    "copy_prototype",
    "delete_prototype",
    "put_prototype",
    "standing_at",
]

DEEPEST = 20  # how deeply they nest, at most, before the outside is taken to be lost (a file could make a loop)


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
    speed: int = 0  # a Vehicle's: 1 (slowest) to 5, how long its pilot waits after a move; 0, not at all
    warps: bool = False  # a Vehicle's: whether it has an Instant Travel Warp Accelerator (shipwarp)
    capsule: obj_vnum | None = None  # the capsule object deploy makes one from, where its player stands
    price: int = 0  # what pack sells one for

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


class Hatch(enum.Enum):
    OPEN = "open"
    CLOSED = "closed"
    LOCKED = "locked"


_HATCH_FLAGS = {
    Hatch.OPEN: ExitFlag.ISDOOR | ExitFlag.PICKPROOF,
    Hatch.CLOSED: ExitFlag.ISDOOR | ExitFlag.PICKPROOF | ExitFlag.CLOSED,
    Hatch.LOCKED: ExitFlag.ISDOOR | ExitFlag.PICKPROOF | ExitFlag.CLOSED | ExitFlag.LOCKED,
}


@dataclass(slots=True, eq=False)
class Structure:
    """A Structure, or a Vehicle (kind VEHICLE), in the world: a Grid of its prototype's Layout."""

    world: GameWorld = field(repr=False)
    kind: GridKind = GridKind.STRUCTURE
    number: int = 0
    prototype: int = 0  # its kind's prototype's number
    special: Prototype | None = None  # its own Layout, copied from its prototype's, instead of the prototype's
    standing: Location = NOWHERE  # where it is: place_at() moves it
    owner: int | None = None  # a player's id
    authorized: set[int] = field(default_factory=lambda: set())  # players' ids
    fuel: int = 0  # a Vehicle's
    burned: int = 0  # a Vehicle's moves since it last burned a unit of fuel (it burns one every sixth)
    own_keywords: str | None = None  # these three: its own, as a ship its player renamed; None: its prototype's
    own_short: str | None = None
    own_long: str | None = None
    stood: Location = NOWHERE  # one made from rooms (dbat.convert_property): where the house or ship stood then
    old_rooms: dict[Coordinates, room_vnum] = field(default_factory=lambda: {})  # and the room each tile was made from
    tiles: dict[Coordinates, Tile] = field(default_factory=lambda: {}, repr=False)  # those in play
    contents_changed: bool = False  # what lies on a tile changed since it was saved
    hatch_exit: Exit = field(
        default_factory=lambda: Exit(keyword="hatch", key=None, exit_info=_HATCH_FLAGS[Hatch.CLOSED])
    )
    _exits: dict[tuple[Coordinates, Direction], tuple[Exit, Exit]] = field(default_factory=lambda: {}, repr=False)
    # its tiles' exits a script made or took away (wdoor), in play, not saved: None, taken away
    changed_exits: dict[tuple[Coordinates, Direction], Exit | None] = field(default_factory=lambda: {}, repr=False)

    def __post_init__(self) -> None:
        self.hatch_exit.to_room = self.standing

    @property
    def layout(self) -> Prototype | None:
        """Its special one, or its prototype; None if that's gone."""
        return self.special if self.special is not None else self.world.prototypes(self.kind).get(self.prototype)

    @property
    def ref(self) -> GridRef:
        return GridRef(self.kind, self.number)

    @property
    def label(self) -> str:
        return f"{'Vehicle' if self.kind is GridKind.VEHICLE else 'Structure'} {self.ref}"

    @property
    def keywords(self) -> str:
        if self.own_keywords is not None:
            return self.own_keywords
        layout = self.layout
        return layout.keywords if layout is not None else ""

    @property
    def short_description(self) -> str:
        if self.own_short is not None:
            return self.own_short
        layout = self.layout
        name = layout.short_description if layout is not None else ""
        return name or ("a vehicle" if self.kind is GridKind.VEHICLE else "a structure")

    @property
    def long_description(self) -> str:
        if self.own_long is not None:
            return self.own_long
        layout = self.layout
        return (
            layout.long_description if layout is not None else ""
        ) or f"{self.short_description.capitalize()} is here."

    @property
    def outside_description(self) -> str:
        layout = self.layout
        return layout.outside_description if layout is not None else ""

    @property
    def hatch(self) -> Hatch:
        flags = self.hatch_exit.exit_info
        return Hatch.LOCKED if ExitFlag.LOCKED in flags else Hatch.CLOSED if ExitFlag.CLOSED in flags else Hatch.OPEN

    @hatch.setter
    def hatch(self, v: Hatch) -> None:
        self.hatch_exit.exit_info = _HATCH_FLAGS[v]

    def place_at(self, where: Location) -> None:
        """Stands it there (its hatch leads there)."""
        self.standing = where
        self.hatch_exit.to_room = where

    def holders(self) -> list[Structure]:
        """The Structures and Vehicles it stands in, the nearest first (cut short at DEEPEST)."""
        out: list[Structure] = []
        where = self.standing
        while where.grid is not None and len(out) <= DEEPEST:
            grid = self.world.grid(where.grid)
            if not isinstance(grid, Structure):
                break
            out.append(grid)
            where = grid.standing
        return out

    def would_hold_itself(self, where: Location) -> bool:
        """Whether standing there would put it inside itself (or in what's inside it)."""
        while where.grid is not None:
            grid = self.world.grid(where.grid)
            if grid is self:
                return True
            if not isinstance(grid, Structure):
                return False
            where = grid.standing
        return False

    def outermost(self) -> Location:
        """Where the outermost of what it stands in stands: not in a Structure or a Vehicle (NOWHERE in a loop)."""
        holders = self.holders()
        last = holders[-1] if holders else self
        if len(holders) > DEEPEST:
            return NOWHERE
        return last.standing

    @property
    def zone(self) -> Zone | None:
        """Where it stands' zone, however deeply nested."""
        place = self.outermost().place
        return place.zone if place is not None else None

    @property
    def destination(self) -> Coordinates:
        layout = self.layout
        return layout.destination if layout is not None else Coordinates()

    @property
    def wrap(self) -> tuple[int, int]:
        layout = self.layout
        return layout.wrap if layout is not None else (0, 0)

    def normal(self, at: Coordinates) -> Coordinates:
        layout = self.layout
        return layout.normal(at) if layout is not None else at

    def has_tile(self, at: Coordinates) -> bool:
        layout = self.layout
        return layout is not None and layout.has_tile(at)

    def look(self, at: Coordinates) -> TileLook | None:
        layout = self.layout
        return layout.look(at) if layout is not None else None

    def way(self, at: Coordinates, way: Direction) -> Exit | Coordinates | None:
        """As its Layout's, but its own copy of an exit (its own door), leading into it where the prototype's leads to
        "#S:x:y:z"; and its hatch, out of the tile it's entered at; one a script made or took away first."""
        at = self.normal(at)
        if (at, way) in self.changed_exits:
            return self.changed_exits[(at, way)]
        if way is Direction.OUTSIDE and at == self.destination:
            return self.hatch_exit
        layout = self.layout
        out = layout.way(at, way) if layout is not None else None
        if not isinstance(out, Exit):
            return out
        return bound_exit(self._exits, at, way, out, self.ref)

    def tile(self, at: Coordinates) -> Tile | None:
        return tile_of(self, at)

    def override(self, at: Coordinates) -> TileOverride | None:
        layout = self.layout
        return layout.override(at) if layout is not None else None

    def sweep(self) -> int:
        return sweep_grid(self)

    def note_contents_changed(self) -> None:
        self.contents_changed = True

    def entrance(self) -> Tile | None:
        """The tile it's entered at."""
        return self.tile(self.destination)


class Instances(dict[int, Structure]):
    """One kind's Structures (or Vehicles), by number, and the next new one's number."""

    __slots__ = ("kind", "next")

    def __init__(self, kind: GridKind) -> None:
        super().__init__()
        self.kind = kind
        self.next = 1  # one is never used again


def standing_at(g: GameWorld, where: Location) -> list[Structure]:
    """The Structures, then the Vehicles, standing there, each in number order."""
    if not where:
        return []
    return [s for kind in (GridKind.STRUCTURE, GridKind.VEHICLE) for _, s in sorted(g.instances(kind).items())
            if s.standing == where]  # fmt: skip

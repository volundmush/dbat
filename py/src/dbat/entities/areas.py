"""Areas (PYTHON_PORT.md, "Places"): Grids that belong to a zone. Like a zone with its rooms, an Area gives many
room-like places, one at each coordinate of a contiguous space: its tiles.

What tile is at a coordinate, and what it is like, comes from the Area's Shapes (Boxes and Rounds, the highest priority
winning, and the later one between equals) and its TileOverrides (one coordinate each, taking what they don't set from
the Shape under them). With a default sector, every coordinate is a tile; without one, only those in a Shape or with an
override. A tile's exits are worked out when asked for: one each of the ten ways to a tile next door, unless an
override says otherwise (only an override has In and Out).

    area.look(Coordinates(3, 4, 0))        # what the tile there is like, or None if there's none
    area.exits(Coordinates(3, 4, 0))       # its ways out"""

from __future__ import annotations

import enum
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from dbat.consts import Direction, RoomFlag, Sector

if TYPE_CHECKING:
    from dbat.entities import Zone
    from dbat.entities.room import Exit
    from dbat.structs import ExtraDescription, GameWorld
    from dbat.vnum import zone_vnum

__all__ = ["STEPS", "Area", "Coordinates", "Shape", "ShapeKind", "TileLook", "TileOverride"]


@dataclass(frozen=True, slots=True, order=True)
class Coordinates:
    x: int = 0  # east
    y: int = 0  # north
    z: int = 0  # up

    def __str__(self) -> str:
        return f"{self.x}:{self.y}:{self.z}"

    def step(self, way: Direction) -> Coordinates | None:
        """The coordinates next door that way; None for In and Out, which lead nowhere by themselves."""
        d = STEPS.get(way)
        return None if d is None else Coordinates(self.x + d[0], self.y + d[1], self.z + d[2])


# The ten ways a tile leads to the one next door, as (east, north, up)
STEPS: dict[Direction, tuple[int, int, int]] = {
    Direction.NORTH: (0, 1, 0),
    Direction.EAST: (1, 0, 0),
    Direction.SOUTH: (0, -1, 0),
    Direction.WEST: (-1, 0, 0),
    Direction.UP: (0, 0, 1),
    Direction.DOWN: (0, 0, -1),
    Direction.NORTHWEST: (-1, 1, 0),
    Direction.NORTHEAST: (1, 1, 0),
    Direction.SOUTHEAST: (1, -1, 0),
    Direction.SOUTHWEST: (-1, -1, 0),
}

# The six ways a Shape reaches from its centre
REACHES = (Direction.NORTH, Direction.EAST, Direction.SOUTH, Direction.WEST, Direction.UP, Direction.DOWN)


class ShapeKind(enum.Enum):
    BOX = "box"
    ROUND = "round"


@dataclass(slots=True, eq=False)
class Shape:
    """Tiles of one kind: a Box, or a Round (an ellipsoid, each half as far as its reach that way)."""

    kind: ShapeKind = ShapeKind.BOX
    centre: Coordinates = Coordinates()
    reach: dict[Direction, int] = field(
        default_factory=lambda: {}
    )  # north, east, south, west, up, down; 0 if not given
    priority: int = 0
    sector: Sector = Sector.INSIDE
    name: str = ""  # these four: the Area's, if not given
    description: str = ""
    flags: RoomFlag | None = None
    gravity: int | None = None

    def holds(self, at: Coordinates) -> bool:
        dx, dy, dz = at.x - self.centre.x, at.y - self.centre.y, at.z - self.centre.z
        rx = self.reach.get(Direction.EAST if dx >= 0 else Direction.WEST, 0)
        ry = self.reach.get(Direction.NORTH if dy >= 0 else Direction.SOUTH, 0)
        rz = self.reach.get(Direction.UP if dz >= 0 else Direction.DOWN, 0)
        if abs(dx) > rx or abs(dy) > ry or abs(dz) > rz:
            return False
        if self.kind is ShapeKind.BOX:
            return True
        return sum((d / r) ** 2 for d, r in ((dx, rx), (dy, ry), (dz, rz)) if r) <= 1


@dataclass(slots=True, eq=False)
class TileOverride:
    """One coordinate's own: whatever isn't set comes from the Shape under it (or the Area). An exit set to None is
    blocked."""

    sector: Sector | None = None
    name: str | None = None
    description: str | None = None
    flags: RoomFlag | None = None
    gravity: int | None = None
    extra_descriptions: list[ExtraDescription] | None = None
    exits: dict[Direction, Exit | None] = field(default_factory=lambda: {})


@dataclass(frozen=True, slots=True)
class TileLook:
    """What a tile is like."""

    sector: Sector
    name: str
    description: str
    flags: RoomFlag
    gravity: int
    extra_descriptions: tuple[ExtraDescription, ...] = ()


@dataclass(slots=True, eq=False)
class Area:
    world: GameWorld = field(repr=False)
    number: int = 0
    name: str = ""
    zone_number: zone_vnum | None = None  # the zone it belongs to: who may edit it, and (later) what resets it
    description: str = ""  # a tile's, where nothing else gives one
    tile_name: str = ""
    sector: Sector | None = None  # the default sector: with one, every coordinate is a tile
    flags: RoomFlag = field(default_factory=lambda: RoomFlag(0))
    destination: Coordinates = Coordinates()  # where "#A<number>" leads
    shapes: list[Shape] = field(default_factory=lambda: [])  # in order: between equal priorities, the later wins
    overrides: dict[Coordinates, TileOverride] = field(default_factory=lambda: {})

    @property
    def zone(self) -> Zone | None:
        return self.world.zone(self.zone_number) if self.zone_number is not None else None

    def shape_at(self, at: Coordinates) -> Shape | None:
        """The Shape that decides the tile there: the highest priority, and the later of equals."""
        best: Shape | None = None
        for s in self.shapes:
            if (best is None or s.priority >= best.priority) and s.holds(at):
                best = s
        return best

    def has_tile(self, at: Coordinates) -> bool:
        return self.sector is not None or at in self.overrides or self.shape_at(at) is not None

    def look(self, at: Coordinates) -> TileLook | None:
        """What the tile there is like; None if there's no tile there."""
        over = self.overrides.get(at)
        shape = self.shape_at(at)
        if over is None and shape is None and self.sector is None:
            return None
        sector = self.sector if self.sector is not None else Sector.INSIDE
        name, description, flags, gravity = self.tile_name, self.description, self.flags, 0
        if shape is not None:
            sector = shape.sector
            name = shape.name or name
            description = shape.description or description
            flags = shape.flags if shape.flags is not None else flags
            gravity = shape.gravity if shape.gravity is not None else gravity
        extras: tuple[ExtraDescription, ...] = ()
        if over is not None:
            sector = over.sector if over.sector is not None else sector
            name = over.name if over.name is not None else name
            description = over.description if over.description is not None else description
            flags = over.flags if over.flags is not None else flags
            gravity = over.gravity if over.gravity is not None else gravity
            extras = tuple(over.extra_descriptions or ())
        return TileLook(sector, name, description, flags, gravity, extras)

    def ways(self, at: Coordinates) -> dict[Direction, Exit | Coordinates]:
        """Its ways out: an override's exit, or the coordinates of the tile next door; a blocked one is left out."""
        over = self.overrides.get(at)
        out: dict[Direction, Exit | Coordinates] = {}
        for way in Direction:
            if over is not None and way in over.exits:
                own = over.exits[way]
                if own is not None:
                    out[way] = own
                continue
            there = at.step(way)
            if there is not None and self.has_tile(there):
                out[way] = there
        return out

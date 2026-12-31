"""Areas (PYTHON_PORT.md, "Places"): Grids that belong to a zone. Like a zone with its rooms, an Area gives many
room-like places, one at each coordinate of a contiguous space: its tiles. (Structures and Vehicles are Grids too, whose
layout is their prototype's: a Grid is what has tiles in play; a Layout, what says which tiles there are.)

What tile is at a coordinate, and what it is like, comes from the Layout's Shapes (Boxes and Rounds, the highest
priority winning, and the later one between equals) and its TileOverrides (one coordinate each, taking what they
don't set from the Shape under them). With a default sector, every coordinate is a tile; without one, only those in a
Shape or with an override. A tile's exits are worked out when asked for: one each of the ten ways to a tile next door,
unless an override says otherwise (only an override has In and Out).

    area.look(Coordinates(3, 4, 0))        # what the tile there is like, or None if there's none
    area.ways(Coordinates(3, 4, 0))        # its ways out

A Tile is a tile in play: who and what is there, and what has been changed. It is made when first asked for
(`location.place`), and forgotten by the sweep once nothing there matters, so an empty Area costs nothing."""

from __future__ import annotations

import copy
import dataclasses
import enum
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Protocol

from dbat.consts import Direction, PlaceSpecial, RoomFlag, Sector
from dbat.dg.owners import TileOwner
from dbat.entities.place import PlaceBehaviour
from dbat.registry import IdList
from dbat.util.stringutils import count_color_chars

if TYPE_CHECKING:
    from dbat.dg.scripts import ScriptData
    from dbat.entities import Room, Zone
    from dbat.entities.location import GridRef, Location
    from dbat.entities.resets import Reset
    from dbat.entities.room import Exit
    from dbat.structs import ExtraDescription, GameWorld
    from dbat.vnum import room_vnum, trig_vnum, zone_vnum
lazy from dbat.commands.informative.look import look_at_room
lazy from dbat.entities.location import NOWHERE, GridKind
lazy from dbat.entities.location import GridRef as Ref
lazy from dbat.entities.room import Exit

__all__ = [
    "STEPS",
    "Area",
    "Coordinates",
    "Grid",
    "Layout",
    "Shape",
    "ShapeKind",
    "Tile",
    "TileLook",
    "TileOverride",
    "bound_exit",
    "bound_place",
    "copy_area",
    "delete_area",
    "is_map_mark",
    "put_area",
    "refresh_tiles",
    "take_out_tile",
    "tile_triggers",
    "unbound",
    "wake_tiles",
]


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


def is_map_mark(text: str) -> bool:
    """Whether text is a tile's mark on a map: one character shown, with any colour codes ("@GE", "@b*", "@@")."""
    return "\n" not in text and "\r" not in text and len(text) - count_color_chars(text) == 1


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
    display: str | None = None  # its tiles' mark on a map: one character, with its colour ("@GE"); None: none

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
    blocked; one to "#A:x:y:z" (no number) leads to that tile of the Grid it's in. An Area's tile also has resets, run
    by its zone's reset as a room's are; a prototype's tile, resets run once, when a Structure or Vehicle is made of
    it. Its triggers are the tile's, as a room's proto_script is the room's: a prototype's, each Structure's or
    Vehicle's own copy of the tile's."""

    sector: Sector | None = None
    name: str | None = None
    description: str | None = None
    flags: RoomFlag | None = None
    gravity: int | None = None
    extra_descriptions: list[ExtraDescription] | None = None
    exits: dict[Direction, Exit | None] = field(default_factory=lambda: {})
    # an Area's: what its zone's reset puts back here; a prototype's: what is put here when one is made
    resets: list[Reset] = field(default_factory=lambda: [])
    triggers: list[trig_vnum] = field(default_factory=lambda: [])
    display: str | None = None  # its mark on a map, as a Shape's
    special: PlaceSpecial | None = None  # its special procedure, as a room's (systems/spec_assign.py place_special)


@dataclass(frozen=True, slots=True)
class TileLook:
    """What a tile is like."""

    sector: Sector
    name: str
    description: str
    flags: RoomFlag
    gravity: int
    extra_descriptions: tuple[ExtraDescription, ...] = ()
    display: str | None = None  # its mark on a map: its override's, else its Shape's; None: none


@dataclass(slots=True, eq=False)
class Layout:
    """Which tiles there are, and what each is like: an Area's own, or a prototype's (shared by the Structures or
    Vehicles made from it)."""

    world: GameWorld = field(repr=False)
    name: str = ""
    description: str = ""  # a tile's, where nothing else gives one
    tile_name: str = ""
    sector: Sector | None = None  # the default sector: with one, every coordinate is a tile
    flags: RoomFlag = field(default_factory=lambda: RoomFlag(0))
    destination: Coordinates = Coordinates()  # where "#A<number>" leads
    shapes: list[Shape] = field(default_factory=lambda: [])  # in order: between equal priorities, the later wins
    overrides: dict[Coordinates, TileOverride] = field(default_factory=lambda: {})
    # how wide it is east to west and north to south where it wraps (a step off one edge comes in at the other, its
    # tiles from 0:0); 0: it doesn't wrap that way
    wrap: tuple[int, int] = (0, 0)

    def normal(self, at: Coordinates) -> Coordinates:
        """The coordinates where it wraps, taken back within it: those of the tile that is there."""
        width, height = self.wrap
        x = at.x % width if width else at.x
        y = at.y % height if height else at.y
        return at if (x, y) == (at.x, at.y) else Coordinates(x, y, at.z)

    def _seen_from(self, at: Coordinates) -> list[Coordinates]:
        """Where it wraps, the tile there as a Shape near an edge sees it: across the seam too."""
        width, height = self.wrap
        xs = [at.x] + ([at.x - width, at.x + width] if width else [])
        ys = [at.y] + ([at.y - height, at.y + height] if height else [])
        return [Coordinates(x, y, at.z) for x in xs for y in ys]

    def shape_at(self, at: Coordinates) -> Shape | None:
        """The Shape that decides the tile there: the highest priority, and the later of equals."""
        best: Shape | None = None
        if self.wrap == (0, 0):
            for s in self.shapes:
                if (best is None or s.priority >= best.priority) and s.holds(at):
                    best = s
            return best
        seen = self._seen_from(self.normal(at))
        for s in self.shapes:
            if (best is None or s.priority >= best.priority) and any(s.holds(p) for p in seen):
                best = s
        return best

    def has_tile(self, at: Coordinates) -> bool:
        at = self.normal(at)
        return self.sector is not None or at in self.overrides or self.shape_at(at) is not None

    def override(self, at: Coordinates) -> TileOverride | None:
        return self.overrides.get(self.normal(at))

    def look(self, at: Coordinates) -> TileLook | None:
        """What the tile there is like; None if there's no tile there."""
        at = self.normal(at)
        over = self.overrides.get(at)
        shape = self.shape_at(at)
        if over is None and shape is None and self.sector is None:
            return None
        sector = self.sector if self.sector is not None else Sector.INSIDE
        name, description, flags, gravity = self.tile_name, self.description, self.flags, 0
        display: str | None = None
        if shape is not None:
            sector = shape.sector
            name = shape.name or name
            description = shape.description or description
            flags = shape.flags if shape.flags is not None else flags
            gravity = shape.gravity if shape.gravity is not None else gravity
            display = shape.display
        extras: tuple[ExtraDescription, ...] = ()
        if over is not None:
            sector = over.sector if over.sector is not None else sector
            name = over.name if over.name is not None else name
            description = over.description if over.description is not None else description
            flags = over.flags if over.flags is not None else flags
            gravity = over.gravity if over.gravity is not None else gravity
            extras = tuple(over.extra_descriptions or ())
            display = over.display if over.display is not None else display
        return TileLook(sector, name, description, flags, gravity, extras, display)

    def way(self, at: Coordinates, way: Direction) -> Exit | Coordinates | None:
        """Its way out in one direction: an override's exit, or the coordinates of the tile next door; None if blocked
        or there's none."""
        at = self.normal(at)
        over = self.overrides.get(at)
        if over is not None and way in over.exits:
            return over.exits[way]
        there = at.step(way)
        if there is None:
            return None
        there = self.normal(there)
        return there if self.has_tile(there) else None

    def ways(self, at: Coordinates) -> dict[Direction, Exit | Coordinates]:
        """Its ways out, as way() gives them; a blocked one is left out."""
        return {way: out for way in Direction if (out := self.way(at, way)) is not None}


class Grid(Protocol):
    """What has tiles in play, made from a Layout: an Area, a Structure or a Vehicle. A Tile asks its Grid what it is
    like and where its ways lead."""

    @property
    def world(self) -> GameWorld: ...
    @property
    def ref(self) -> GridRef: ...
    @property
    def zone(self) -> Zone | None: ...
    @property
    def tiles(self) -> dict[Coordinates, Tile]: ...
    @property
    def destination(self) -> Coordinates: ...
    @property
    def wrap(self) -> tuple[int, int]: ...
    def normal(self, at: Coordinates) -> Coordinates: ...
    def has_tile(self, at: Coordinates) -> bool: ...
    def look(self, at: Coordinates) -> TileLook | None: ...
    def way(self, at: Coordinates, way: Direction) -> Exit | Coordinates | None: ...
    def tile(self, at: Coordinates) -> Tile | None: ...
    def override(self, at: Coordinates) -> TileOverride | None: ...
    def note_contents_changed(self) -> None: ...
    @property
    def changed_exits(self) -> dict[tuple[Coordinates, Direction], Exit | None]: ...


def tile_of(grid: Grid, at: Coordinates) -> Tile | None:
    """The Grid's tile there in play, made if it isn't yet, with its override's triggers; None if there's no tile
    there."""
    at = grid.normal(at)
    made = grid.tiles.get(at)
    if made is None and grid.has_tile(at):
        made = grid.tiles[at] = Tile(grid, at)
        if made.proto_script:
            made.scripts.assign_from_prototype()
    return made


def wake_tiles(grid: Grid) -> None:
    """The Grid's tiles with triggers put in play, as it comes into play (an Area at boot, a Structure or Vehicle as it
    is made or loaded), so that their random, time and reset triggers run with nobody there, as a room's do."""
    for at, over in sorted(_overrides(grid).items()):
        if over.triggers:
            grid.tile(at)


def _overrides(grid: Grid | Layout) -> dict[Coordinates, TileOverride]:
    """An Area's overrides, or a Structure's or Vehicle's layout's."""
    from dbat.entities.structures import Structure

    if isinstance(grid, Layout):
        return grid.overrides
    layout = grid.layout if isinstance(grid, Structure) else None
    return layout.overrides if layout is not None else {}


def tile_triggers(grid: Grid | Layout) -> dict[Coordinates, list[trig_vnum]]:
    """The triggers a Grid's (or a prototype's) tiles are given, by coordinates (to tell, after an edit, which
    changed)."""
    return {at: list(o.triggers) for at, o in _overrides(grid).items() if o.triggers}


def refresh_tiles(grid: Grid, before: dict[Coordinates, list[trig_vnum]]) -> None:
    """After an edit of the Grid's layout (before: tile_triggers() of it then): each tile in play whose triggers
    changed made again from them (its script's variables and waits gone, as redit does to a room), and the tiles with
    triggers now put in play."""
    for at, tile in list(grid.tiles.items()):
        if before.get(at, []) != tile.proto_script:
            tile.scripts.extract()
            if tile.proto_script:
                tile.scripts.assign_from_prototype()
    wake_tiles(grid)


def take_out_tile(tile: Tile) -> None:
    """A tile taken out of play (its Grid edited or gone): its triggers with it."""
    tile.scripts.extract()
    tile.grid.tiles.pop(tile.at, None)


def sweep_grid(grid: Grid) -> int:
    """Forgets the Grid's tiles where nothing matters any more; how many."""
    idle = [at for at, t in grid.tiles.items() if not t.matters()]
    for at in idle:
        del grid.tiles[at]
    return len(idle)


def bound_place(where: Location, ref: GridRef) -> Location:
    """A place as a Layout's exit has it, in the Grid of ref: "#A:1:0:0" (no number, the Grid's own kind) is that
    tile of it."""
    if where.grid is not None and where.grid.number is None and where.at is not None and where.grid.kind is ref.kind:
        return where.world.grid_tile(ref, where.at)
    return where


def unbound(e: Exit) -> bool:
    """Whether the exit leads anywhere by coordinates alone, in the Grid it's in."""
    return any(p.grid is not None and p.grid.number is None for p in (e.to_room, e.failroom, e.totalfailroom))


def bound_exit(
    cache: dict[tuple[Coordinates, Direction], tuple[Exit, Exit]],
    at: Coordinates,
    way: Direction,
    out: Exit,
    ref: GridRef,
) -> Exit:
    """The Grid's own copy of its Layout's exit (its own door), leading into it where the Layout's leads by coordinates
    alone; made once, kept in cache."""
    made = cache.get((at, way))
    if made is None or made[0] is not out:
        copied = dataclasses.replace(
            out,
            to_room=bound_place(out.to_room, ref),
            failroom=bound_place(out.failroom, ref),
            totalfailroom=bound_place(out.totalfailroom, ref),
        )
        made = cache[(at, way)] = (out, copied)
    return made[1]


@dataclass(slots=True, eq=False)
class Area(Layout):
    """A Grid of its own Layout, belonging to a zone."""

    number: int = 0
    zone_number: zone_vnum | None = None  # the zone it belongs to: who may edit it, and (later) what resets it
    # the room each tile was, where it was made from rooms (dbat.convert_space): kept for when the rooms go, unused till
    old_rooms: dict[Coordinates, room_vnum] = field(default_factory=lambda: {})
    tiles: dict[Coordinates, Tile] = field(default_factory=lambda: {}, repr=False, compare=False)  # those in play
    _bound: dict[tuple[Coordinates, Direction], tuple[Exit, Exit]] = field(
        default_factory=lambda: {}, repr=False, compare=False
    )  # its exits by coordinates alone, bound to it (bound_exit())
    # its tiles' exits a script made or took away (wdoor), in play, not saved: None, taken away
    changed_exits: dict[tuple[Coordinates, Direction], Exit | None] = field(
        default_factory=lambda: {}, repr=False, compare=False
    )

    @property
    def ref(self) -> GridRef:
        return Ref(GridKind.AREA, self.number)

    def way(self, at: Coordinates, way: Direction) -> Exit | Coordinates | None:
        """As its Layout's, an exit to "#A:x:y:z" leading to that tile of it (its own exit otherwise, door and all); one
        a script made or took away first."""
        at = self.normal(at)
        if (at, way) in self.changed_exits:
            return self.changed_exits[(at, way)]
        out = Layout.way(self, at, way)
        if isinstance(out, Exit) and unbound(out):
            return bound_exit(self._bound, at, way, out, self.ref)
        return out

    @property
    def zone(self) -> Zone | None:
        return self.world.zone(self.zone_number) if self.zone_number is not None else None

    def tile(self, at: Coordinates) -> Tile | None:
        """The tile there in play, made if it isn't yet; None if there's no tile there."""
        return tile_of(self, at)

    def sweep(self) -> int:
        """Forgets the tiles where nothing matters any more; how many."""
        return sweep_grid(self)

    def note_contents_changed(self) -> None:
        """(What lies on an Area's tiles isn't saved.)"""


_NO_TILE = TileLook(Sector.INSIDE, "", "", RoomFlag(0), 0)


@dataclass(slots=True, eq=False)
class Tile(PlaceBehaviour, TileOwner):
    """A tile in play: a place in a Grid, answering what a Room does (entities/place.py). What it is like comes from
    its Grid, unless changed here; who and what is there, its light and its damage are its own, and its script (its
    triggers, from its override, with their variables and waits)."""

    grid: Grid
    at: Coordinates
    contents: IdList = field(default_factory=lambda: IdList())
    people: IdList = field(default_factory=lambda: IdList())
    light: int = 0
    dmg: int = 0
    timed: int = 0
    geffect: int = 0
    changed_sector: Sector | None = None  # these three: changed here, in play; None: as its Area has it
    changed_flags: RoomFlag | None = None
    changed_gravity: int | None = None
    script: ScriptData | None = None
    _exits: dict[Direction, Exit] = field(default_factory=lambda: {}, repr=False)  # the worked-out ones, made once

    @property
    def proto_script(self) -> list[trig_vnum]:
        """The triggers its override gives it (a copy: they're changed in its Area or prototype)."""
        over = self.grid.override(self.at)
        return list(over.triggers) if over is not None else []

    @property
    def world(self) -> GameWorld:
        return self.grid.world

    @property
    def location(self) -> Location:
        """The place this tile is, for what takes one, or is sent there."""
        return self.grid.world.grid_tile(self.grid.ref, self.at)

    def _look(self) -> TileLook:
        """What its Grid says it's like (if an edit took the tile away, a plain one)."""
        return self.grid.look(self.at) or _NO_TILE

    def matters(self) -> bool:
        """Whether it is to stay in play: someone or something is there, it has been changed, or it has a script."""
        return bool(
            self.script is not None
            or len(self.people)
            or len(self.contents)
            or self.light
            or self.dmg
            or self.timed
            or self.geffect
            or self.changed_sector is not None
            or self.changed_flags is not None
            or self.changed_gravity is not None
        )

    @property
    def name(self) -> str:
        return self._look().name

    @property
    def description(self) -> str:
        return self._look().description

    @property
    def ex_description(self) -> list[ExtraDescription]:
        """(A copy: a tile's are changed in its Area.)"""
        return list(self._look().extra_descriptions)

    @property
    def zone(self) -> Zone | None:
        return self.grid.zone

    @property
    def sector_type(self) -> Sector:
        return self.changed_sector if self.changed_sector is not None else self._look().sector

    @sector_type.setter
    def sector_type(self, v: Sector) -> None:
        self.changed_sector = v

    @property
    def room_flags(self) -> RoomFlag:
        return self.changed_flags if self.changed_flags is not None else self._look().flags

    @room_flags.setter
    def room_flags(self, v: RoomFlag) -> None:
        self.changed_flags = v

    @property
    def gravity(self) -> int:
        return self.changed_gravity if self.changed_gravity is not None else self._look().gravity

    @gravity.setter
    def gravity(self, v: int) -> None:
        self.changed_gravity = v

    def exit(self, d: Direction) -> Exit | None:
        """Its exit that way: an override's own (its door's state kept there), or one worked out to the tile next
        door."""
        way = self.grid.way(self.at, d)
        if way is None or isinstance(way, Exit):
            return way
        made = self._exits.get(d)
        if made is None or made.to_room.at != way:
            made = self._exits[d] = Exit(to_room=self.grid.world.grid_tile(self.grid.ref, way))
        return made

    def set_exit(self, d: Direction, exit_: Exit | None) -> None:
        """Its exit that way made (or, None, taken away) by a script, for its Grid alone: kept by the Grid, in play."""
        self.grid.changed_exits[(self.at, d)] = exit_
        self._exits.pop(d, None)

    def make_exit(self, d: Direction, to: Location) -> Exit:
        made = Exit(to_room=to)
        self.set_exit(d, made)
        return made

    def own_exit(self, d: Direction) -> Exit | None:
        """Its exit that way, for a script to change in place (wdoor): its Grid's own (an override's, or its Structure's
        copy of its prototype's), one worked out to the tile next door kept by the Grid first, so the change outlives
        the tile in play."""
        made = self.exit(d)
        if made is not None and self._exits.get(d) is made:
            self.set_exit(d, made)
        return made


def copy_area(area: Area) -> Area:
    """A copy of the Area to edit: its Shapes and overrides copied (their exits' places shared), no tiles in play."""
    return dataclasses.replace(
        area, shapes=copy.deepcopy(area.shapes), overrides=copy.deepcopy(area.overrides), tiles={}
    )


def put_area(g: GameWorld, edited: Area) -> Area:
    """The edited copy put into the world, keeping the tiles in play of the Area it replaces. Whoever and whatever is on
    a tile it no longer has (or one beyond where it now wraps) goes to its destination (or the Void)."""
    live = g.areas.get(edited.number)
    before = tile_triggers(live) if live is not None else {}
    if live is None:
        live = g.areas[edited.number] = copy_area(edited)
    else:
        for f in dataclasses.fields(Area):
            if f.name not in ("world", "number", "tiles"):
                setattr(live, f.name, getattr(edited, f.name))
    gone = [at for at in live.tiles if live.normal(at) != at or not live.has_tile(at)]
    if gone:
        there = g.tile_at(live.number, live.destination)
        if not there.exists():
            there = g.at(0)
        for at in gone:
            _move_off(live.tiles[at], there)
            take_out_tile(live.tiles[at])
    refresh_tiles(live, before)
    return live


def _move_off(tile: Tile, there: Location) -> None:
    """Whoever and whatever is on the tile taken there. (It is forgotten once they're off it: leaving asks it.)"""
    for obj in list(tile.inventory):
        obj.leave()
        obj.put_at(there)
    for ch in list(tile.occupants):
        ch.leave()
        ch.put_at(there)
        ch.send("The world shifts around you!\r\n")
        look_at_room(there, ch, 0)


def delete_area(g: GameWorld, number: int) -> tuple[list[Room], list[Area]] | None:
    """The Area taken out of the world, as delete_room() takes a room: whoever and whatever is on its tiles goes to the
    Void, and an exit to it leads nowhere, or is taken away if it had nothing to show. The rooms and Areas whose exits
    were changed (their files to be saved); None if there is no such Area."""
    area = g.areas.get(number)
    if area is None:
        return None
    void = g.at(0)
    for at in list(area.tiles):
        _move_off(area.tiles[at], void)
        take_out_tile(area.tiles[at])
    del g.areas[number]

    def leads_there(e: Exit | None) -> bool:
        return e is not None and e.to_room.area == number

    rooms: list[Room] = []
    for room in g.rooms.all():
        ways = [way for way, e in room.exits.items() if leads_there(e)]
        for way in ways:
            e = room.exits[way]
            if not e.keyword and not e.general_description:
                room.set_exit(way, None)
            else:
                e.to_room = NOWHERE
        if ways:
            rooms.append(room)
    areas: list[Area] = []
    for other in g.areas.values():
        changed = False
        for over in other.overrides.values():
            for way, e in list(over.exits.items()):
                if e is not None and leads_there(e):
                    if not e.keyword and not e.general_description:
                        del over.exits[way]
                    else:
                        e.to_room = NOWHERE
                    changed = True
        if changed:
            areas.append(other)
    return rooms, areas

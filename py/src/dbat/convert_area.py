"""Makes an Area of a region's rooms, exactly: every tile as its room was, in everything (PYTHON_PORT.md, "Places").
The migration (dbat.migrate) makes them for real, with place(), make_area() and check(); run on its own, this only
reports on what it would make, and writes nothing.

    python -m dbat.convert_area DATA_DIR FIRST LAST START X Y [--wrap WIDTH HEIGHT] [--fix ROOM WAY]... [--zone N]

The rooms FIRST to LAST are laid out by their compass exits from START, which is put at X:Y (place()); where the region
wraps, each place is taken within it, so an exit off one edge that leads in at the other agrees. A room that can't be
placed stops it, and so does a compass exit to a room of the region that isn't next door that way (disagreements()),
unless the rule fixes it to the grid (--fix: the tile's way that way leads next door, as the grid has it).

The look most of the rooms have (their sector, name, description, flags and gravity) is the Area's; each look's rooms
are covered by Boxes, the largest first, each of SMALLEST_BOX tiles or more and none over another of its look (the
Area's look's, under the others', over rooms of any look; never over a place with no room). A tile that differs from
its Box in anything (its look, its extra descriptions, its exits: a door, a way out of the region), or that no Box
gives, has an override with what differs (from the Area, where no Box gives it), and its room's resets, triggers and
special procedure (a pet shop stops it).
Every tile's old room number is kept in the Area's file. Before it is used, the Area is read back from its file and
every tile is checked against its room (check()). The world must be in the database (dbat.convert_world) first."""

from __future__ import annotations

import argparse
import contextlib
import copy
import dataclasses
import io
import os
import sys
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

from dbat.consts import Direction, PlaceSpecial, RoomFlag, Sector
from dbat.convert_space import ConvertFailed, exit_fields, plain_exit, read_back, room_exit
from dbat.entities import Room
from dbat.entities.areas import Area, Coordinates, Shape, ShapeKind, TileLook, TileOverride
from dbat.entities.game_world import game_world_create
from dbat.entities.location import GridKind, GridRef
from dbat.entities.room import Exit
from dbat.load_error import LoadError
from dbat.storage.world import NOT_IMPORTED, load_areas, load_content, load_zones
from dbat.structs import GameWorld
from dbat.systems.room_layout import COMPASS
from dbat.systems.spec_assign import assign_rooms, special_named
from dbat.util.log import set_logfile
from dbat.vnum import room_vnum, zone_vnum
lazy from dbat.database.engine import DATABASE_FILE, DatabaseError, open_database  # lazy: SQLAlchemy
lazy from dbat.database.world import SqlWorld

__all__ = [
    "MOST_SHAPES",
    "SMALLEST_BOX",
    "AreaReport",
    "ConvertFailed",
    "Region",
    "boxes",
    "check",
    "convert_area",
    "disagreements",
    "exits_in",
    "main",
    "make_area",
    "place",
]

SMALLEST_BOX = 4  # a look's run of fewer tiles is overrides
MOST_SHAPES = 200  # (each tile looks through every Shape: more would want an index)


@dataclass(frozen=True, slots=True)
class Region:
    """Rooms to be one Area: laid out from start, put at at; wrapping (width, height; 0, not that way) if wrap says;
    to_grid, compass exits that disagree with the layout and are to lead next door, as the grid has it."""

    name: str
    rooms: frozenset[room_vnum]
    start: room_vnum
    at: Coordinates
    wrap: tuple[int, int] = (0, 0)
    to_grid: frozenset[tuple[room_vnum, Direction]] = frozenset()

    def normal(self, at: Coordinates) -> Coordinates:
        """As the Area's Layout.normal()."""
        width, height = self.wrap
        return Coordinates(at.x % width if width else at.x, at.y % height if height else at.y, at.z)

    def next_door(self, at: Coordinates, way: Direction) -> Coordinates | None:
        there = at.step(way)
        return self.normal(there) if there is not None else None


@dataclass(slots=True)
class AreaReport:
    name: str = ""
    zone: int = 0
    tiles: int = 0
    shapes: int = 0  # Boxes
    overrides: int = 0
    exits_in: int = 0  # other rooms' exits that lead to the region's rooms (the migration rewrites them)
    exits_out: int = 0  # the tiles' exits that lead out of the Area
    resets: int = 0  # the rooms' resets, on their tiles
    triggers: int = 0  # the rooms' triggers, on their tiles
    fixed: list[str] = field(default_factory=list[str])  # the exits fixed to the grid


def _room(g: GameWorld, n: room_vnum) -> Room:
    room = g.room(n)
    if room is None:
        raise ConvertFailed(f"there is no room {n.value}")
    return room


def place(g: GameWorld, region: Region) -> dict[Coordinates, room_vnum]:
    """The region's rooms by their coordinates: start at region.at, each other where the first compass exit to reach
    it says (breadth first, by the exits that lead back, then by any; never one to_grid fixes), within the wrap;
    ConvertFailed if a room isn't, or can't be, placed."""
    for n in sorted(region.rooms, key=lambda r: r.value):
        _room(g, n)
    if region.start not in region.rooms:
        raise ConvertFailed(f"room {region.start.value}, the start, isn't one of the region's")
    first = region.normal(region.at)
    if first != region.at:
        raise ConvertFailed(f"{region.at}, where room {region.start.value} goes, is beyond the wrap")
    where: dict[room_vnum, Coordinates] = {region.start: first}
    taken: dict[Coordinates, room_vnum] = {first: region.start}

    def leads_back(to: room_vnum, way: Direction, n: room_vnum) -> bool:
        e = _room(g, to).exits.get(way.reverse())
        return e is not None and e.to_room.vnum == n

    for both_ways in (True, False):  # (first by the exits that lead back: a stray one-way exit puts nothing amiss)
        queue = sorted(where, key=lambda r: r.value)
        while queue:
            n = queue.pop(0)
            room = _room(g, n)
            for way in COMPASS:
                e = room.exits.get(way)
                to = e.to_room.vnum if e is not None else None
                if to is None or to not in region.rooms or to in where or (n, way) in region.to_grid:
                    continue
                there = region.next_door(where[n], way)
                if there is None or there in taken or (both_ways and not leads_back(to, way, n)):
                    continue
                where[to], taken[there] = there, to
                queue.append(to)
    left = sorted((n for n in region.rooms if n not in where), key=lambda r: r.value)
    if left:
        shown = ", ".join(str(n.value) for n in left[:10]) + (", ..." if len(left) > 10 else "")
        raise ConvertFailed(f"{_count(len(left), 'room')} can't be placed: {shown}")
    return dict(sorted(taken.items()))


def disagreements(g: GameWorld, region: Region, rooms: Mapping[Coordinates, room_vnum]) -> list[str]:
    """The compass exits to a room of the region that isn't next door that way (but those to_grid fixes), and each
    to_grid exit that needn't be or can't be fixed."""
    where = {n: at for at, n in rooms.items()}
    wrong: list[str] = []
    for at, n in rooms.items():
        room = _room(g, n)
        for way in COMPASS:
            e = room.exits.get(way)
            to = e.to_room.vnum if e is not None else None
            if to is None or to not in where:
                continue
            there = region.next_door(at, way)
            if (n, way) in region.to_grid:
                if where[to] == there:
                    wrong.append(f"room {n.value}'s exit {way.label} leads next door already: nothing to fix")
                elif there not in rooms:
                    wrong.append(f"room {n.value}'s exit {way.label} can't be fixed: no room of the region next door")
            elif where[to] != there:
                to_where = f"room {to.value}, at {where[to]}"
                wrong.append(f"room {n.value}'s exit {way.label} leads to {to_where}, not next door ({there})")
    for n, way in sorted(region.to_grid, key=lambda f: (f[0].value, f[1].id)):
        if n not in region.rooms or way not in _room(g, n).exits:
            wrong.append(f"room {n.value} has no exit {way.label} of the region's to fix")
        elif way not in COMPASS:
            wrong.append(f"room {n.value}'s exit {way.label} can't be fixed: it leads nowhere next door")
    return wrong


def _look(room: Room) -> TileLook:
    return TileLook(room.sector_type, room.name, room.description, room.room_flags, room.gravity,
                    tuple(room.ex_description))  # fmt: skip


type Body = tuple[Sector, str, str, RoomFlag, int]  # what a Box gives: a look but its extra descriptions


def _body(look: TileLook) -> Body:
    return (look.sector, look.name, look.description, look.flags, look.gravity)


def _largest(cells: set[Coordinates]) -> tuple[Coordinates, Coordinates] | None:
    """The largest rectangle of the cells (all of one z), its south-west and north-east corners; of equals, the most
    southerly, then westerly."""
    if not cells:
        return None
    z = next(iter(cells)).z
    x0, x1 = min(c.x for c in cells), max(c.x for c in cells)
    y0, y1 = min(c.y for c in cells), max(c.y for c in cells)
    heights = [0] * (x1 - x0 + 2)  # (one more, 0, to end each row's stack)
    best: tuple[tuple[int, int, int], tuple[Coordinates, Coordinates]] | None = None
    for y in range(y1, y0 - 1, -1):  # (from the north: a height reaches north from row y)
        for i in range(x1 - x0 + 1):
            heights[i] = heights[i] + 1 if Coordinates(x0 + i, y, z) in cells else 0
        stack: list[int] = []
        for i, h in enumerate(heights):
            while stack and heights[stack[-1]] >= h:
                top = heights[stack.pop()]
                left = stack[-1] + 1 if stack else 0
                if top:
                    size = top * (i - left)
                    rank = (size, -y, -(x0 + left))
                    if best is None or rank > best[0]:
                        best = (rank, (Coordinates(x0 + left, y, z), Coordinates(x0 + i - 1, y + top - 1, z)))
            stack.append(i)
    return best[1] if best is not None else None


def boxes(cells: Mapping[Coordinates, Body], base: Body | None = None) -> list[tuple[Body, Coordinates, Coordinates]]:
    """Each look's cells covered by rectangles, the largest first, while one of SMALLEST_BOX cells or more is left:
    (the look, the south-west and north-east corners); none over another of its look. The base look's (the Area's,
    under the others) cover every cell, of any look."""
    out: list[tuple[Body, Coordinates, Coordinates]] = []
    by_look: dict[tuple[Body, int], set[Coordinates]] = {}
    for at, body in sorted(cells.items()):
        by_look.setdefault((body, at.z), set()).add(at)
        if base is not None and body != base:
            by_look.setdefault((base, at.z), set()).add(at)
    for (body, _), left in by_look.items():
        while (found := _largest(left)) is not None:
            sw, ne = found
            if (ne.x - sw.x + 1) * (ne.y - sw.y + 1) < SMALLEST_BOX:
                break
            out.append((body, sw, ne))
            left -= {Coordinates(x, y, sw.z) for x in range(sw.x, ne.x + 1) for y in range(sw.y, ne.y + 1)}
    return out


def _target(g: GameWorld, region: Region, rooms: Mapping[Coordinates, room_vnum], at: Coordinates, way: Direction,
            e: Exit) -> Exit:  # fmt: skip
    """The room's exit as the tile's is to be: one to_grid fixes, to the room next door."""
    if (rooms[at], way) not in region.to_grid:
        return e
    there = region.next_door(at, way)
    assert there is not None
    return dataclasses.replace(e, to_room=g.at(rooms[there]))


def _expected_ways(g: GameWorld, region: Region, rooms: Mapping[Coordinates, room_vnum], at: Coordinates,
                   where: Mapping[room_vnum, Coordinates]) -> dict[Direction, object]:  # fmt: skip
    """The room's exits as the tile should have them: the coordinates next door, or the exit (its fields)."""
    out: dict[Direction, object] = {}
    for way, e in _room(g, rooms[at]).exits.items():
        e = _target(g, region, rooms, at, way, e)
        to = e.to_room.vnum
        there = region.next_door(at, way) if way in COMPASS else None
        if to is not None and to in where and where[to] == there and plain_exit(e):
            out[way] = there
        else:
            out[way] = exit_fields(e)
    return out


_NOTHING = TileOverride()
_LOOK_FIELDS = ("sector", "name", "description", "flags", "gravity")


def _special(g: GameWorld, room: Room) -> PlaceSpecial | None:
    """The room's special procedure, as its tile's override names it: none where it is a death trap's dump, which a
    tile flagged so has too; ConvertFailed for one a tile can't have (the pet shop's)."""
    if room.func is None or (RoomFlag.DEATH in room.room_flags and g.config_info.play.dts_are_dumps):
        return None
    special = special_named(room.func)
    if special is None:
        raise ConvertFailed(f"room {room.number.value}'s special procedure needs a room (a pet shop's pets wait in "
                            "the room numbered after it)")  # fmt: skip
    return special


def make_area(g: GameWorld, region: Region, rooms: Mapping[Coordinates, room_vnum], number: int,
              zone: zone_vnum | None) -> Area:  # fmt: skip
    """The Area of the region's rooms (as place() put them, disagreements() found none): every tile as its room is.
    ConvertFailed if a room has a special procedure a tile can't have, or it would take more than MOST_SHAPES."""
    specials = {at: _special(g, _room(g, n)) for at, n in rooms.items()}
    looks = {at: _look(_room(g, n)) for at, n in rooms.items()}
    base = Counter(_body(look) for look in looks.values()).most_common(1)[0][0]
    _, name, description, flags, _ = base  # (the Area's; the Boxes give the sector and gravity)
    made = boxes({at: _body(look) for at, look in looks.items()}, base)
    if len(made) > MOST_SHAPES:
        raise ConvertFailed(f"it would take {len(made)} Boxes, more than {MOST_SHAPES}")
    area = Area(g, number=number, name=region.name, zone_number=zone, description=description, tile_name=name,
                flags=flags, destination=region.normal(region.at), wrap=region.wrap,
                old_rooms=dict(sorted(rooms.items())))  # fmt: skip
    for body, sw, ne in made:
        b_sector, b_name, b_description, b_flags, b_gravity = body
        reach = {Direction.EAST: ne.x - sw.x, Direction.NORTH: ne.y - sw.y}
        area.shapes.append(
            Shape(
                ShapeKind.BOX,
                sw,
                {w: r for w, r in reach.items() if r},
                0 if body == base else 1,  # (the Area's look under the others)
                b_sector,
                b_name if b_name != name else "",
                b_description if b_description != description else "",
                b_flags if b_flags != flags else None,
                b_gravity or None,
            )
        )
    overrides: dict[Coordinates, TileOverride] = {}
    for at, want in looks.items():  # (first the looks: a tile no Box gives is there before its neighbours' exits)
        got, o = area.look(at), TileOverride()
        if got is None:  # (no Box gives it: the Area's look, but its sector, which only a Box has)
            got = TileLook(Sector.INSIDE, area.tile_name, area.description, area.flags, 0)
            o.sector = want.sector
        for f in _LOOK_FIELDS:
            if getattr(got, f) != getattr(want, f):
                setattr(o, f, getattr(want, f))
        if want.extra_descriptions:
            o.extra_descriptions = list(want.extra_descriptions)
        overrides[at] = o
        if o.sector is not None and area.shape_at(at) is None:
            area.overrides[at] = o
    where = {n: at for at, n in rooms.items()}
    for at, o in overrides.items():
        room = _room(g, rooms[at])
        ways = _expected_ways(g, region, rooms, at, where)
        for way in Direction:
            worked_out = area.way(at, way)
            if way not in ways:
                if worked_out is not None:
                    o.exits[way] = None  # blocked
            elif ways[way] != worked_out:
                e = _target(g, region, rooms, at, way, room.exits[way])
                to = e.to_room.vnum
                if to is not None and to in where:  # to another tile, with a door, say: by its coordinates alone
                    e = dataclasses.replace(e, to_room=g.grid_tile(GridRef(GridKind.AREA, None), where[to]))
                o.exits[way] = dataclasses.replace(e)
        o.resets = [copy.deepcopy(r) for r in room.resets]
        o.triggers = list(room.proto_script)
        o.special = specials[at]
        if any(getattr(o, f.name) != getattr(_NOTHING, f.name) for f in dataclasses.fields(o)):
            area.overrides[at] = o
    area.overrides = dict(sorted(area.overrides.items()))
    return area


def check(area: Area, g: GameWorld, region: Region, rooms: Mapping[Coordinates, room_vnum]) -> list[str]:
    """Where a tile of the Area isn't as its room is, in anything; and where the Area has a tile with no room (beside
    or above or below the rooms; across the seam, where it wraps, the tile is the room's)."""
    where = {n: at for at, n in rooms.items()}
    wrong: list[str] = []
    for at, n in rooms.items():
        room = _room(g, n)
        look = area.look(at)
        if look is None:
            wrong.append(f"{at} (room {n.value}) has no tile")
            continue
        want = _look(room)
        for f in _LOOK_FIELDS:
            if getattr(look, f) != getattr(want, f):
                wrong.append(f"{at} (room {n.value}): its {f} {'differ' if f == 'flags' else 'differs'}")
        extras = [(x.keyword, x.description) for x in look.extra_descriptions]
        if extras != [(x.keyword, x.description) for x in want.extra_descriptions]:
            wrong.append(f"{at} (room {n.value}): its extra descriptions differ")
        got = {
            way: out if isinstance(out, Coordinates) else exit_fields(room_exit(out, area, dict(rooms)))
            for way, out in area.ways(at).items()
        }
        if got != _expected_ways(g, region, rooms, at, where):
            wrong.append(f"{at} (room {n.value}): its exits differ")
        over = area.override(at)
        if (over.triggers if over is not None else []) != room.proto_script:
            wrong.append(f"{at} (room {n.value}): its triggers differ")
        if (over.resets if over is not None else []) != room.resets:
            wrong.append(f"{at} (room {n.value}): its resets differ")
        if (over.special if over is not None else None) != _special(g, room):
            wrong.append(f"{at} (room {n.value}): its special procedure differs")
        if area.old_rooms.get(at) != n:
            wrong.append(f"{at} (room {n.value}): its old room number is {_number(area.old_rooms.get(at))}")
    wrong += [
        f"{at}, where no room was, is a tile"
        for at in _around(rooms)
        if region.normal(at) not in rooms and area.has_tile(at)
    ]
    return wrong


def _around(rooms: Iterable[Coordinates]) -> list[Coordinates]:
    """The places beside, above and below the rooms, and between them, that no room is at (as a wrap takes them)."""
    rooms = set(rooms)
    if not rooms:
        return []
    xs, ys, zs = [c.x for c in rooms], [c.y for c in rooms], [c.z for c in rooms]
    return [
        at
        for z in range(min(zs) - 1, max(zs) + 2)
        for y in range(min(ys) - 1, max(ys) + 2)
        for x in range(min(xs) - 1, max(xs) + 2)
        if (at := Coordinates(x, y, z)) not in rooms
    ]


def _number(n: room_vnum | None) -> str:
    return str(n.value) if n is not None else "none"


def _count(n: int, what: str) -> str:
    return f"{n} {what}{'s' if n != 1 else ''}"


def exits_in(g: GameWorld, members: frozenset[room_vnum]) -> int:
    """How many exits of other rooms lead into the region."""
    return sum(
        1
        for n in g.rooms.vnums()
        if n not in members and (room := g.room(n)) is not None
        for e in room.exits.values()
        if e.to_room.vnum in members
    )


def _convert(region: Region, zone: int | None, report: AreaReport) -> None:
    """In the data folder."""
    g = game_world_create()
    if not os.path.isfile(DATABASE_FILE):
        raise ConvertFailed(NOT_IMPORTED)
    engine = open_database(DATABASE_FILE)
    try:
        g.world_store = SqlWorld(engine)
        load_content(g, "triggers")
        load_zones(g)
        load_areas(g)
        assign_rooms(g)
        _make(g, region, zone, report)
    finally:
        engine.dispose()


def _make(g: GameWorld, region: Region, zone: int | None, report: AreaReport) -> None:
    rooms = place(g, region)
    wrong = disagreements(g, region, rooms)
    if wrong:
        raise ConvertFailed(f"{_count(len(wrong), 'exit')} disagree with the layout: {'; '.join(wrong[:5])}")
    if zone is None:  # the zone of the start room
        start = _room(g, region.start).zone
        zone = start.number.value if start is not None else None
    if zone is not None and g.zone(zone_vnum(zone)) is None:
        raise ConvertFailed(f"there is no zone {zone}")
    area = make_area(g, region, rooms, g.next_area, None if zone is None else zone_vnum(zone))
    wrong = check(read_back(g, area), g, region, rooms)
    if wrong:
        raise ConvertFailed(f"{len(wrong)} tiles didn't come back as their rooms are: {'; '.join(wrong[:5])}")
    report.name, report.zone, report.tiles, report.shapes = region.name, zone or 0, len(rooms), len(area.shapes)
    report.overrides = len(area.overrides)
    report.exits_in = exits_in(g, region.rooms)
    report.exits_out = sum(
        1 for o in area.overrides.values() for e in o.exits.values() if e is not None and e.to_room.grid is None
    )
    report.resets = sum(len(o.resets) for o in area.overrides.values())
    report.triggers = sum(len(o.triggers) for o in area.overrides.values())
    fixes = sorted(region.to_grid, key=lambda f: (f[0].value, f[1].id))
    report.fixed = [f"room {n.value}'s exit {way.label}" for n, way in fixes]


def convert_area(data_dir: Path, region: Region, zone: int | None = None) -> AreaReport:
    """What the Area would be, made and checked; nothing is written. ConvertFailed if it can't be made."""
    report = AreaReport()
    with contextlib.chdir(data_dir):
        before = set_logfile(io.StringIO())
        try:
            _convert(region, zone, report)
        except (LoadError, DatabaseError) as e:
            raise ConvertFailed(str(e)) from e
        finally:
            set_logfile(before)
    return report


def _way(text: str) -> Direction:
    try:
        return next(d for d in Direction if text.lower() in (d.label, d.abbr))
    except StopIteration:
        raise argparse.ArgumentTypeError(f"{text!r} isn't a way") from None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m dbat.convert_area", description=(__doc__ or "").split(":")[0])
    parser.add_argument("data_dir", type=Path)
    parser.add_argument("first", type=int, help="the region's lowest room number")
    parser.add_argument("last", type=int, help="its highest")
    parser.add_argument("start", type=int, help="the room the layout starts from")
    parser.add_argument("x", type=int, help="where the start room goes")
    parser.add_argument("y", type=int)
    parser.add_argument("--wrap", type=int, nargs=2, metavar=("WIDTH", "HEIGHT"), default=(0, 0))
    parser.add_argument("--fix", nargs=2, action="append", metavar=("ROOM", "WAY"), default=[],
                        help="an exit to lead next door, as the grid has it")  # fmt: skip
    parser.add_argument("--zone", type=int, help="the zone it belongs to: the start room's if not given")
    parser.add_argument("--name", default="Region", help="the Area's name")
    args = parser.parse_args(argv)
    try:
        fixes = frozenset((room_vnum(int(n)), _way(w)) for n, w in args.fix)
    except (ValueError, argparse.ArgumentTypeError) as e:
        parser.error(str(e))
    members = frozenset(room_vnum(n) for n in range(args.first, args.last + 1))
    at, wrap = Coordinates(args.x, args.y), (args.wrap[0], args.wrap[1])
    region = Region(args.name, members, room_vnum(args.start), at, wrap, fixes)
    try:
        report = convert_area(args.data_dir, region, args.zone)
    except ConvertFailed as e:
        print(f"No Area could be made: {e}.", file=sys.stderr)
        return 1
    print(f"{report.name}, in zone {report.zone}, would be {report.tiles} tiles, every one checked against its room:")
    print(f"{report.shapes} Box{'es' if report.shapes != 1 else ''}, {_count(report.overrides, 'override')}, "
          f"{_count(report.exits_out, 'exit')} out, {_count(report.exits_in, 'exit')} in (to be rewritten), "
          f"{_count(report.resets, 'reset')} and {_count(report.triggers, 'trigger')}.")  # fmt: skip
    if report.fixed:
        print(f"Fixed to the grid: {', '.join(report.fixed)}.")
    print("Nothing was written: the migration (python -m dbat.migrate) makes it.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

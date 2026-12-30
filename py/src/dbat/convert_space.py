"""Makes "Space", the Area of the space rooms: the 40,000 rooms that surface.map places on a 200 by 200 grid
(PYTHON_PORT.md, "Places"). The migration (dbat.migrate) makes it for real, with make_area() and check(); run on its
own, this only reports on what it would make, and writes nothing.

    python -m dbat.convert_space DATA_DIR [--zone NUMBER]

The map's column is x, and its row from the bottom is y (north is up, as the rooms' exits agree). One Box gives the
tile most of space is; each run of rooms of one name (a nebula, a planet's ring, a star) of 5 or more becomes a plain
Round near it, the smaller above the larger; each tile that must differ from them becomes an override, with only what
differs, and the exits that lead out of space. The old radar's marks are the Shapes' and overrides' displays now, and
the flags it read for them (the orbits, STAR, ASTEROID, WORMHOLE, SSTATION) go. Every tile's old room number is kept in
the Area's file. Before it is used, the Area is read back from its file and every tile is checked against its room
(check()): what the Rounds reshaped is counted (reshaped()), what must stay (exits, resets, triggers...) is compared.

A room's resets and triggers go to its tile. The scripts aren't changed here (the migration's rewriting does that): one
comparing its room's own number (%self.vnum% == N) is counted, since a tile's is -1. The world must be in the database
(dbat.convert_world) first."""

from __future__ import annotations

import argparse
import contextlib
import copy
import dataclasses
import io
import os
import sys
from collections import Counter
from collections.abc import Mapping, Set
from dataclasses import dataclass
from pathlib import Path

from dbat.consts import AREA_FILES, MAP_COLS, MAP_ROWS, Direction, RoomFlag, Sector
from dbat.entities import Room
from dbat.entities.areas import Area, Coordinates, Shape, ShapeKind, TileLook, TileOverride
from dbat.entities.game_world import game_world_create
from dbat.entities.location import GridKind, GridRef
from dbat.entities.room import Exit
from dbat.load_error import LoadError
from dbat.storage import files
from dbat.storage.world import NOT_IMPORTED, load_areas, load_content, load_zones
from dbat.structs import GameWorld
from dbat.util.log import set_logfile
from dbat.vnum import room_vnum, zone_vnum
lazy from dbat.database.engine import DATABASE_FILE, DatabaseError, open_database  # lazy: SQLAlchemy
lazy from dbat.database.world import SqlWorld
lazy from dbat.migrate.rewrite import SELF_COMPARED, script_rooms  # lazy: pydantic
lazy from dbat.storage import world_json  # lazy: pydantic

__all__ = [
    "DISPLAY_FLAGS",
    "NAME",
    "SMALLEST_ROUND",
    "ConvertFailed",
    "SpaceReport",
    "check",
    "convert_space",
    "exit_fields",
    "fit",
    "groups",
    "main",
    "make_area",
    "old_mark",
    "plain_exit",
    "read_back",
    "read_map",
    "reshaped",
    "room_exit",
]

NAME = "Space"
MAP_FILE = "surface.map"


class ConvertFailed(Exception):
    """Why no Area was made."""


@dataclass(slots=True)
class SpaceReport:
    zone: int = 0
    tiles: int = 0
    shapes: int = 0  # the Rounds, and the Box under them
    overrides: int = 0
    exits_out: int = 0  # exits that lead out of space
    resets: int = 0  # the rooms' resets, on their tiles
    triggers: int = 0  # the rooms' triggers, on their tiles
    own_numbers: int = 0  # those triggers' lines comparing their room's own number with a space room's
    reshaped: list[str] = dataclasses.field(default_factory=list[str])  # reshaped()


def read_map(text: str, rows: int = MAP_ROWS + 1, cols: int = MAP_COLS + 1) -> dict[Coordinates, room_vnum]:
    """The rooms surface.map places, by their coordinates; ConvertFailed unless it is rows by cols room numbers, each
    once."""
    words = text.split()
    if len(words) != rows * cols or not all(w.isdecimal() for w in words):
        raise ConvertFailed(f"{MAP_FILE} isn't {rows} rows of {cols} room numbers")
    out: dict[Coordinates, room_vnum] = {}
    seen: dict[int, Coordinates] = {}
    for i, w in enumerate(words):
        row, col = divmod(i, cols)
        at, n = Coordinates(col, rows - 1 - row), int(w)
        if n in seen:
            raise ConvertFailed(f"room {n} is on the map twice, at {seen[n]} and {at}")
        seen[n] = at
        out[at] = room_vnum(n)
    return out


# the flags only the old radar read, for its marks: a tile's display now (RoomFlag keeps them, for the old files)
DISPLAY_FLAGS = (
    RoomFlag.EORBIT | RoomFlag.CORBIT | RoomFlag.FORBIT | RoomFlag.KORBIT | RoomFlag.NORBIT | RoomFlag.VORBIT
    | RoomFlag.AORBIT | RoomFlag.YORBIT | RoomFlag.KANORB | RoomFlag.ARLORB | RoomFlag.ASTERO | RoomFlag.WORMHO
    | RoomFlag.STATION | RoomFlag.STAR
)  # fmt: skip
_EXACT_FLAGS = RoomFlag.SPACE | RoomFlag.NOMOB  # (what a tile must keep wherever the Shapes are reshaped)
_FIRST_MARKS = (
    (RoomFlag.EORBIT, "@GE"), (RoomFlag.CORBIT, "@MC"), (RoomFlag.FORBIT, "@CF"), (RoomFlag.KORBIT, "@mK"),
    (RoomFlag.NORBIT, "@gN"),
)  # fmt: skip
_ZENITH, _BLASTED = 50772, 38028  # the two rooms the old radar marked by number
_LATER_MARKS = (
    (RoomFlag.VORBIT, "@YV"), (RoomFlag.AORBIT, "@BA"), (RoomFlag.YORBIT, "@MY"), (RoomFlag.KANORB, "@CK"),
    (RoomFlag.ARLORB, "@mA"), (RoomFlag.NEBULA, "@m&"),
)  # fmt: skip
_LAST_MARKS = (
    (RoomFlag.ASTERO, "@y:"),
    (RoomFlag.WORMHO, "@b@1*@n"),
    (RoomFlag.STATION, "@DS"),
    (RoomFlag.STAR, "@6 @n"),
)
_FLAT = (Direction.NORTH, Direction.EAST, Direction.SOUTH, Direction.WEST)  # (the map's neighbours)
SMALLEST_ROUND = 5  # a group of fewer tiles is overrides (a Round of reach 1 is 5 tiles)


def old_mark(flags: RoomFlag, number: int) -> str | None:
    """What the old radar drew for a room, as one character: its first mark by flag (or Zenith's and the Blasted
    Asteroid's, by number), in its order; None: space (a star, perhaps)."""
    if (mark := next((m for f, m in _FIRST_MARKS if f in flags), None)) is not None:
        return mark
    if number == _ZENITH:
        return "@cZ"
    if (mark := next((m for f, m in _LATER_MARKS if f in flags), None)) is not None:
        return mark
    if number == _BLASTED:
        return "@yQ"
    return next((m for f, m in _LAST_MARKS if f in flags), None)


def _look(room: Room) -> TileLook:
    """What the room's tile is to be: as the room is, but the display flags, which are its mark."""
    return TileLook(
        room.sector_type,
        room.name,
        room.description,
        room.room_flags & ~DISPLAY_FLAGS,
        room.gravity,
        tuple(room.ex_description),
        old_mark(room.room_flags, room.number.value),
    )


def _body(look: TileLook) -> tuple[object, ...]:
    """What a Shape gives: all but the extra descriptions."""
    return (look.sector, look.name, look.description, look.flags, look.gravity, look.display)


_PLACES = ("to_room", "failroom", "totalfailroom")


def exit_fields(e: Exit) -> tuple[object, ...]:
    """An exit's fields, its places as written (Exits and Locations' worlds aren't compared)."""
    return tuple(str(getattr(e, f.name)) if f.name in _PLACES else getattr(e, f.name) for f in dataclasses.fields(e))


def plain_exit(e: Exit) -> bool:
    """Nothing but the way to the room next door: what a tile works out. (Its fail rooms aren't asked: the game never
    uses them, and a worked-out exit has none where a room's has room 0.)"""
    plain = Exit()
    return all(getattr(e, f.name) == getattr(plain, f.name) for f in dataclasses.fields(e) if f.name not in _PLACES)


def _expected_ways(room: Room, at: Coordinates, where: dict[room_vnum, Coordinates]) -> dict[Direction, object]:
    """The room's exits as the tile should have them: the coordinates next door, or the exit (its fields)."""
    out: dict[Direction, object] = {}
    for way, e in room.exits.items():
        to = e.to_room.vnum
        if to is not None and to in where and where[to] == at.step(way) and plain_exit(e):
            out[way] = where[to]
        else:
            out[way] = exit_fields(e)
    return out


def groups(looks: Mapping[Coordinates, TileLook], plain: str) -> list[list[Coordinates]]:
    """The tiles that go together: each run of neighbours (north, east, south and west) of one name, but the plain
    tiles'; in the map's order."""
    seen: set[Coordinates] = set()
    out: list[list[Coordinates]] = []
    for start in sorted(looks):
        if start in seen or looks[start].name == plain:
            continue
        group: list[Coordinates] = []
        todo = [start]
        seen.add(start)
        while todo:
            at = todo.pop()
            group.append(at)
            for way in _FLAT:
                there = at.step(way)
                if there is not None and there not in seen and there in looks and looks[there].name == looks[at].name:
                    seen.add(there)
                    todo.append(there)
        out.append(sorted(group))
    return out


def _filled(cells: Set[Coordinates]) -> set[Coordinates]:
    """The cells and what they surround (a planet's outer ring holds the inner one)."""
    xs, ys = [c.x for c in cells], [c.y for c in cells]
    lo, hi = Coordinates(min(xs) - 1, min(ys) - 1, 0), Coordinates(max(xs) + 1, max(ys) + 1, 0)
    outside, todo = {lo}, [lo]
    while todo:
        at = todo.pop()
        for way in _FLAT:
            there = at.step(way)
            if (
                there is not None
                and lo.x <= there.x <= hi.x
                and lo.y <= there.y <= hi.y
                and there not in outside
                and there not in cells
            ):
                outside.add(there)
                todo.append(there)
    z = next(iter(cells)).z
    return {Coordinates(x, y, z) for x in range(lo.x, hi.x + 1) for y in range(lo.y, hi.y + 1)} - outside


def _reach(r: int) -> dict[Direction, int]:
    return {Direction.EAST: r, Direction.WEST: r, Direction.NORTH: r, Direction.SOUTH: r}


def _round(centre: Coordinates, r: int) -> set[Coordinates]:
    shape = Shape(ShapeKind.ROUND, centre=centre, reach=_reach(r))
    return {
        at
        for x in range(centre.x - r, centre.x + r + 1)
        for y in range(centre.y - r, centre.y + r + 1)
        if shape.holds(at := Coordinates(x, y, centre.z))
    }


def _nearest(target: Set[Coordinates], covered: Set[Coordinates], top: Coordinates) -> tuple[Coordinates, int]:
    """The plain Round nearest to target (what covered, already covered, leaves aside): the fewest cells of one not
    the other's; then the fewest beyond target; then nearer its middle. Within the map, 0:0 to top."""
    xs, ys = [c.x for c in target], [c.y for c in target]
    mx, my = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    z = next(iter(target)).z
    best: tuple[tuple[float, ...], tuple[Coordinates, int]] | None = None
    for cx in range(int(mx) - 1, int(mx) + 3):
        for cy in range(int(my) - 1, int(my) + 3):
            for r in range(max(max(xs) - min(xs), max(ys) - min(ys)) + 1):
                if cx - r < 0 or cy - r < 0 or cx + r > top.x or cy + r > top.y:
                    continue
                new = _round(Coordinates(cx, cy, z), r) - covered
                score = (len(new ^ target), len(new - target), abs(cx - mx) + abs(cy - my), cx, cy, r)
                if best is None or score < best[0]:
                    best = (score, (Coordinates(cx, cy, z), r))
    assert best is not None
    return best[1]


def fit(cells: Set[Coordinates], top: Coordinates) -> list[tuple[Coordinates, int]]:
    """The plain Rounds (each a centre and a reach, the same every way: nothing stretched) for a group of tiles: the
    nearest to them and what they surround, then the nearest to what that leaves, and so on while one covers
    SMALLEST_ROUND or more of them (or of what they surround) not covered yet. Within the map, 0:0 to top."""
    target = _filled(cells)
    covered: set[Coordinates] = set()
    out: list[tuple[Coordinates, int]] = []
    while cells - covered:
        centre, r = _nearest(target - covered, covered, top)
        round_ = _round(centre, r)
        if len(round_ & (target - covered)) < SMALLEST_ROUND:
            break
        out.append((centre, r))
        covered |= round_
    return out


_NOTHING = TileOverride()


def make_area(g: GameWorld, rooms: dict[Coordinates, room_vnum], number: int, zone: zone_vnum | None) -> Area:
    """The Area of those rooms: a Box over them of the look most of them have; for each group of SMALLEST_ROUND tiles
    or more (groups()), plain Rounds (fit()) of the look most of its tiles have, the smaller group's above the
    larger's; and an override for each tile that must differ from what they give, a tile of a group its Rounds leave
    out (or of a smaller group) as its room is. A tile whose room's name its Shape gives is as its room is in
    everything (its mark the old radar's: the display flags go); one reshaped (with another name: plain space a
    Round takes) keeps its room's exits, resets, triggers, extra descriptions, sector, gravity and SPACE and NOMOB
    flags. ConvertFailed if one isn't a room, or the rooms aren't a box from (0, 0, 0)."""
    space: dict[Coordinates, Room] = {}
    for at, n in rooms.items():
        room = g.room(n)
        if room is None:
            raise ConvertFailed(f"the map has room {n} at {at}, and there is no such room")
        space[at] = room
    top = max(rooms, default=Coordinates())
    if min(rooms, default=Coordinates()) != Coordinates() or len(rooms) != (top.x + 1) * (top.y + 1) or top.z:
        raise ConvertFailed("the map's rooms aren't a box from 0:0:0")
    looks = {at: _look(r) for at, r in space.items()}
    plain = Counter(_body(look) for look in looks.values()).most_common(1)[0][0]
    sector, name, description, flags, gravity, _ = plain
    assert isinstance(sector, Sector) and isinstance(name, str) and isinstance(description, str)
    assert isinstance(flags, RoomFlag) and isinstance(gravity, int)
    area = Area(
        g,
        number=number,
        name=NAME,
        zone_number=zone,
        description=description,
        tile_name=name,
        flags=flags,
        shapes=[
            Shape(
                ShapeKind.BOX,
                reach={Direction.EAST: top.x, Direction.NORTH: top.y},
                sector=sector,
                gravity=gravity or None,
            )
        ],
        old_rooms=dict(sorted(rooms.items())),
    )
    rounds: list[tuple[int, Shape]] = []
    exact: set[Coordinates] = set()  # (a small group's tiles, and those its Rounds leave out: overrides)
    for group in groups(looks, name):
        made = fit(set(group), top) if len(group) >= SMALLEST_ROUND else []
        covered = {at for centre, r in made for at in _round(centre, r)}
        exact.update(at for at in group if at not in covered)
        if not made:
            continue
        common = Counter(_body(looks[at]) for at in group).most_common(1)[0][0]
        look = next(looks[at] for at in group if _body(looks[at]) == common)
        size = len(_filled(set(group)))
        for centre, r in made:
            shape = Shape(ShapeKind.ROUND, centre, _reach(r), 0, look.sector, look.name, look.description, look.flags,
                          look.gravity if look.gravity != gravity else None, look.display)  # fmt: skip
            rounds.append((size, shape))
    sizes = sorted({size for size, _ in rounds}, reverse=True)  # (the larger group's under the smaller's)
    for size, shape in rounds:
        shape.priority = sizes.index(size) + 1
    area.shapes += [shape for _, shape in sorted(rounds, key=lambda r: -r[0])]
    where = {n: at for at, n in rooms.items()}
    for at, room in sorted(space.items()):
        want, o = looks[at], TileOverride()
        got = area.look(at)
        assert got is not None
        if at in exact:
            o.name = want.name
        if want.name == (o.name if o.name is not None else got.name):  # as its room is in everything
            o.description = want.description if want.description != got.description else None
            o.flags = want.flags if want.flags != got.flags else None
            o.display = want.display if want.display != got.display else None
        elif (want.flags & _EXACT_FLAGS) != (got.flags & _EXACT_FLAGS):  # reshaped: only what must be kept
            o.flags = (got.flags & ~_EXACT_FLAGS) | (want.flags & _EXACT_FLAGS)
        o.sector = want.sector if want.sector != got.sector else None
        o.gravity = want.gravity if want.gravity != got.gravity else None
        if want.extra_descriptions:
            o.extra_descriptions = list(want.extra_descriptions)
        ways = _expected_ways(room, at, where)
        for way in Direction:
            worked_out = area.way(at, way)
            if way not in ways:
                if worked_out is not None:
                    o.exits[way] = None  # blocked
            elif ways[way] != worked_out:
                e = room.exits[way]
                to = e.to_room.vnum
                if to is not None and to in where:  # to another tile, with a door, say: by its coordinates alone
                    e = dataclasses.replace(e, to_room=g.grid_tile(GridRef(GridKind.AREA, None), where[to]))
                o.exits[way] = dataclasses.replace(e)
        o.resets = [copy.deepcopy(r) for r in room.resets]
        o.triggers = list(room.proto_script)
        if any(getattr(o, f.name) != getattr(_NOTHING, f.name) for f in dataclasses.fields(o)):
            area.overrides[at] = o
    return area


def check(area: Area, g: GameWorld, rooms: dict[Coordinates, room_vnum]) -> list[str]:
    """Where a tile of the Area isn't as its room is (and where the Area has a tile without a room): in everything,
    where it has its room's name (but a mark where the old radar drew none, counted by reshaped()); else in its exits,
    resets, triggers, extra descriptions, sector, gravity and SPACE and NOMOB flags."""
    where = {n: at for at, n in rooms.items()}
    wrong: list[str] = []
    for at, n in sorted(rooms.items()):
        room = g.room(n)
        assert room is not None
        look = area.look(at)
        if look is None:
            wrong.append(f"{at} (room {n}) has no tile")
            continue
        want = _look(room)
        kept = look.name == want.name
        for name in ("sector", "description", "flags", "gravity") if kept else ("sector", "gravity"):
            if getattr(look, name) != getattr(want, name):
                wrong.append(f"{at} (room {n}): its {name} {'differ' if name == 'flags' else 'differs'}")
        if kept and look.display != want.display and want.display is not None:
            wrong.append(f"{at} (room {n}): its mark differs")
        if not kept and (look.flags & _EXACT_FLAGS) != (want.flags & _EXACT_FLAGS):
            wrong.append(f"{at} (room {n}): its SPACE or NOMOB flag differs")
        extras = [(x.keyword, x.description) for x in look.extra_descriptions]
        if extras != [(x.keyword, x.description) for x in want.extra_descriptions]:
            wrong.append(f"{at} (room {n}): its extra descriptions differ")
        got = {
            way: out if isinstance(out, Coordinates) else exit_fields(room_exit(out, area, rooms))
            for way, out in area.ways(at).items()
        }
        if got != _expected_ways(room, at, where):
            wrong.append(f"{at} (room {n}): its exits differ")
        over = area.override(at)
        if (over.triggers if over is not None else []) != room.proto_script:
            wrong.append(f"{at} (room {n}): its triggers differ")
        if (over.resets if over is not None else []) != room.resets:
            wrong.append(f"{at} (room {n}): its resets differ")
        if area.old_rooms.get(at) != n:
            wrong.append(f"{at} (room {n}): its old room number is {area.old_rooms.get(at)}")
    top = max(rooms, default=Coordinates())
    for at in (
        Coordinates(-1, 0),
        Coordinates(0, -1),
        Coordinates(top.x + 1, 0),
        Coordinates(0, top.y + 1),
        Coordinates(0, 0, 1),
    ):
        if area.has_tile(at):
            wrong.append(f"{at}, beyond the map, is a tile")
    return wrong


def reshaped(area: Area, g: GameWorld, rooms: dict[Coordinates, room_vnum]) -> list[str]:
    """Each name the Shapes reshaped: how many rooms had it, how many tiles have it now and how many of those were
    rooms of it ("Earth's orbit: 21 rooms; 13 tiles now, 13 of them as before"); then the tiles marked where the old
    radar drew space, and those whose NEBULA flag (which hides ships) differs. A name with no tile now is "none now"."""
    had: Counter[str] = Counter()
    has: Counter[str] = Counter()
    kept: Counter[str] = Counter()
    marked = nebula = 0
    for at, n in rooms.items():
        room, look = g.room(n), area.look(at)
        assert room is not None and look is not None
        want = _look(room)
        had[want.name] += 1
        has[look.name] += 1
        if look.name == want.name:
            kept[want.name] += 1
            marked += look.display is not None and want.display is None
        nebula += (RoomFlag.NEBULA in look.flags) != (RoomFlag.NEBULA in want.flags)
    out = [
        f"{name}: {_count(had[name], 'room')}; "
        + (f"{_count(has[name], 'tile')} now, {kept[name]} of them as before" if has[name] else "none now")
        for name in sorted(had | has, key=lambda name: (-had[name], name))
        if not (had[name] == has[name] == kept[name])
    ]
    if marked:
        out.append(f"{_count(marked, 'tile')} of a room's name marked where the old radar drew space")
    if nebula:
        out.append(f"{_count(nebula, 'tile')} in or out of a nebula (which hides ships) as their rooms weren't")
    return out


def room_exit(e: Exit, area: Area, rooms: dict[Coordinates, room_vnum]) -> Exit:
    """An override's exit as the room's was: one to a tile of this Area leads to the tile's room."""
    to = e.to_room
    if to.area == area.number and to.at is not None and to.at in rooms:
        return dataclasses.replace(e, to_room=area.world.at(rooms[to.at]))
    return e


def _count(n: int, what: str) -> str:
    return f"{n} {what}{'s' if n != 1 else ''}"


def _own_numbers(g: GameWorld, rooms: dict[Coordinates, room_vnum]) -> int:
    """The lines of the space rooms' triggers comparing their room's own number with a space room's."""
    space = {n.value for n in rooms.values()}
    triggers = {t for n in rooms.values() if (r := g.room(n)) is not None for t in r.proto_script}
    return sum(
        1
        for t in triggers
        if (proto := g.trigger_prototypes.find(t)) is not None
        for r in script_rooms(proto.program.script() if proto.program else "", "room")
        if r.number in space and r.what == SELF_COMPARED
    )


def _convert(zone: int | None, size: tuple[int, int], report: SpaceReport) -> None:
    """In the data folder."""
    g = game_world_create()
    if not os.path.isfile(DATABASE_FILE):
        raise ConvertFailed(NOT_IMPORTED)
    engine = open_database(DATABASE_FILE)
    try:
        g.world_store = SqlWorld(engine)
        _make(g, size, zone, report)
    finally:
        engine.dispose()


def _make(g: GameWorld, size: tuple[int, int], zone: int | None, report: SpaceReport) -> None:
    load_content(g, "triggers")
    load_zones(g)
    load_areas(g)
    try:
        text = files.read(MAP_FILE)
    except OSError as e:
        raise ConvertFailed(f"{MAP_FILE} can't be read: {e.strerror}") from None
    rooms = read_map(text, *size)
    if zone is None:  # the zone with the most space rooms, the lowest of equals
        held = Counter(r.zone.number.value for n in rooms.values() if (r := g.room(n)) is not None and r.zone)
        zone = min(held, key=lambda z: (-held[z], z)) if held else None
    if zone is not None and g.zone(zone_vnum(zone)) is None:
        raise ConvertFailed(f"there is no zone {zone}")
    area = make_area(g, rooms, g.next_area, None if zone is None else zone_vnum(zone))
    again = read_back(g, area)
    wrong = check(again, g, rooms)
    if wrong:
        raise ConvertFailed(f"{len(wrong)} tiles didn't come back as their rooms are: {'; '.join(wrong[:5])}")
    report.zone, report.tiles, report.shapes = zone or 0, len(rooms), len(area.shapes)
    report.overrides = len(area.overrides)
    report.exits_out = sum(
        1 for o in area.overrides.values() for e in o.exits.values() if e is not None and e.to_room.grid is None
    )
    report.resets = sum(len(o.resets) for o in area.overrides.values())
    report.triggers = sum(len(o.triggers) for o in area.overrides.values())
    report.own_numbers = _own_numbers(g, rooms)
    report.reshaped = reshaped(again, g, rooms)


def read_back(g: GameWorld, area: Area) -> Area:
    """The Area as its file has it, read back (its exits' places as written, in g)."""
    written = world_json.area_dumps(area)
    apart = game_world_create()
    apart.trigger_prototypes = g.trigger_prototypes  # (its tiles' triggers are read as there)
    again = world_json.area_loads(apart, f"{AREA_FILES}{area.number}.json", written)
    again.world = g  # (its exits' places are compared as written)
    return again


def convert_space(
    data_dir: Path, zone: int | None = None, size: tuple[int, int] = (MAP_ROWS + 1, MAP_COLS + 1)
) -> SpaceReport:
    """What the Area would be, made and checked; nothing is written. ConvertFailed if it can't be made. size: the
    map's rows and columns (the tests' is smaller)."""
    report = SpaceReport()
    with contextlib.chdir(data_dir):
        before = set_logfile(io.StringIO())
        try:
            _convert(zone, size, report)
        except (LoadError, DatabaseError) as e:
            raise ConvertFailed(str(e)) from e
        finally:
            set_logfile(before)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m dbat.convert_space", description=(__doc__ or "").split(":")[0])
    parser.add_argument("data_dir", type=Path)
    parser.add_argument("--zone", type=int, help="the zone it belongs to (who may edit it): that of most space rooms")
    args = parser.parse_args(argv)
    try:
        report = convert_space(args.data_dir, args.zone)
    except ConvertFailed as e:
        print(f"No Area could be made: {e}.", file=sys.stderr)
        return 1
    print(f"{NAME}, in zone {report.zone}, would be {report.tiles} tiles, every one checked against its room:")
    print(f"{_count(report.shapes, 'Shape')}, {_count(report.overrides, 'override')}, "
          f"{_count(report.exits_out, 'exit')} out of space, {_count(report.resets, 'reset')} "
          f"and {_count(report.triggers, 'trigger')}.")  # fmt: skip
    if report.own_numbers:
        print(f"{_count(report.own_numbers, 'line')} of the triggers compare their room's own number (%self.vnum%).")
    if report.reshaped:
        print("What the Rounds reshaped (names, descriptions and NEBULA follow them):")
        print("".join(f"  {line}\n" for line in report.reshaped), end="")
    print("Nothing was written: the migration (python -m dbat.migrate) makes it.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Makes a TEST Area, "Space (test)", from the space rooms: the 40,000 rooms that surface.map places on a 200 by 200
grid (PYTHON_PORT.md, "Places"). It is made beside them, and nothing uses it yet: the rooms, the zones, the map and
everything that goes by them stay as they are.

    python -m dbat.convert_space DATA_DIR [--zone NUMBER]

The map's column is x, and its row from the bottom is y (north is up, as the rooms' exits agree). One Box gives the
tile most of space is; each room that differs from it becomes an override at its coordinates, with only what differs,
and the exits that lead out of space. Every tile's old room number is kept in the Area's file, for when space is
converted for real. Before anything is written, the Area is read back from its file and every tile is checked against
its room: name, description, sector, flags, gravity, extra descriptions, triggers, and where each exit leads.

A room's resets and triggers go to its tile. The scripts aren't changed, as the rooms still run them: one comparing its
room's own number (%self.vnum% == N) is counted, since a tile's is -1 (the migration makes it %self.place%). The world
must be in JSON (dbat.convert_world) first. Shut the game down first, too: it writes world/areas/<number>.json and the
index of Areas."""

from __future__ import annotations

import argparse
import contextlib
import copy
import dataclasses
import io
import os
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from dbat.consts import AREA_FILES, MAP_COLS, MAP_ROWS, Direction
from dbat.entities import Room
from dbat.entities.areas import Area, Coordinates, Shape, ShapeKind, TileLook, TileOverride
from dbat.entities.game_world import game_world_create
from dbat.entities.location import GridKind, GridRef
from dbat.entities.room import Exit
from dbat.load_error import LoadError
from dbat.storage import files
from dbat.storage.world import NOT_IMPORTED, load_areas, load_content, load_zones, save_area
from dbat.structs import GameWorld
from dbat.util.log import set_logfile
from dbat.vnum import room_vnum, zone_vnum
lazy from dbat.database.engine import DATABASE_FILE, DatabaseError, open_database  # lazy: SQLAlchemy
lazy from dbat.database.world import SqlWorld
lazy from dbat.migrate.rewrite import SELF_COMPARED, script_rooms  # lazy: pydantic
lazy from dbat.storage import world_json  # lazy: pydantic

__all__ = [
    "NAME",
    "ConvertFailed",
    "SpaceReport",
    "check",
    "convert_space",
    "exit_fields",
    "main",
    "make_area",
    "plain_exit",
    "read_map",
]

NAME = "Space (test)"
MAP_FILE = "surface.map"


class ConvertFailed(Exception):
    """Why no Area was made."""


@dataclass(slots=True)
class SpaceReport:
    number: int = 0
    zone: int = 0
    tiles: int = 0
    overrides: int = 0
    exits_out: int = 0  # exits that lead out of space
    triggers: int = 0  # the rooms' triggers, on their tiles
    own_numbers: int = 0  # those triggers' lines comparing their room's own number with a space room's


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


def _look(room: Room) -> TileLook:
    return TileLook(
        room.sector_type, room.name, room.description, room.room_flags, room.gravity, tuple(room.ex_description)
    )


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


_NOTHING = TileOverride()


def make_area(g: GameWorld, rooms: dict[Coordinates, room_vnum], number: int, zone: zone_vnum | None) -> Area:
    """The Area of those rooms: a Box over them of the look most of them have, an override for each that differs from
    it. ConvertFailed if one isn't a room, or the rooms aren't a box from (0, 0, 0)."""
    space: dict[Coordinates, Room] = {}
    for at, n in rooms.items():
        room = g.room(n)
        if room is None:
            raise ConvertFailed(f"the map has room {n} at {at}, and there is no such room")
        space[at] = room
    top = max(rooms, default=Coordinates())
    if min(rooms, default=Coordinates()) != Coordinates() or len(rooms) != (top.x + 1) * (top.y + 1) or top.z:
        raise ConvertFailed("the map's rooms aren't a box from 0:0:0")
    plain = Counter(_look(r) for r in space.values()).most_common(1)[0][0]
    area = Area(
        g,
        number=number,
        name=NAME,
        zone_number=zone,
        description=plain.description,
        tile_name=plain.name,
        flags=plain.flags,
        shapes=[
            Shape(
                ShapeKind.BOX,
                reach={Direction.EAST: top.x, Direction.NORTH: top.y},
                sector=plain.sector,
                gravity=plain.gravity or None,
            )
        ],
        old_rooms=dict(sorted(rooms.items())),
    )
    where = {n: at for at, n in rooms.items()}
    for at, room in sorted(space.items()):
        look, o = _look(room), TileOverride()
        if look.sector != plain.sector:
            o.sector = look.sector
        if look.name != plain.name:
            o.name = look.name
        if look.description != plain.description:
            o.description = look.description
        if look.flags != plain.flags:
            o.flags = look.flags
        if look.gravity != plain.gravity:
            o.gravity = look.gravity
        if look.extra_descriptions:
            o.extra_descriptions = list(look.extra_descriptions)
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
    """Where a tile of the Area isn't as its room is (and where the Area has a tile without a room)."""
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
        for name in ("sector", "name", "description", "flags", "gravity"):
            if getattr(look, name) != getattr(want, name):
                wrong.append(f"{at} (room {n}): its {name} differs")
        extras = [(x.keyword, x.description) for x in look.extra_descriptions]
        if extras != [(x.keyword, x.description) for x in want.extra_descriptions]:
            wrong.append(f"{at} (room {n}): its extra descriptions differ")
        got = {
            way: out if isinstance(out, Coordinates) else exit_fields(_room_exit(out, area, rooms))
            for way, out in area.ways(at).items()
        }
        if got != _expected_ways(room, at, where):
            wrong.append(f"{at} (room {n}): its exits differ")
        over = area.override(at)
        if (over.triggers if over is not None else []) != room.proto_script:
            wrong.append(f"{at} (room {n}): its triggers differ")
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


def _room_exit(e: Exit, area: Area, rooms: dict[Coordinates, room_vnum]) -> Exit:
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
    if any(a.name == NAME for a in g.areas.values()):
        raise ConvertFailed(f"there is a {NAME} Area already: to make it again, delete it")
    if zone is None:  # the zone with the most space rooms, the lowest of equals
        held = Counter(r.zone.number.value for n in rooms.values() if (r := g.room(n)) is not None and r.zone)
        zone = min(held, key=lambda z: (-held[z], z)) if held else None
    if zone is not None and g.zone(zone_vnum(zone)) is None:
        raise ConvertFailed(f"there is no zone {zone}")
    area = make_area(g, rooms, g.next_area, None if zone is None else zone_vnum(zone))
    written = world_json.area_dumps(area)
    apart = game_world_create()
    apart.trigger_prototypes = g.trigger_prototypes  # (its tiles' triggers are read as there)
    again = world_json.area_loads(apart, f"{AREA_FILES}{area.number}.json", written)
    again.world = g  # (its exits' places are compared as written)
    wrong = check(again, g, rooms)
    if wrong:
        raise ConvertFailed(f"{len(wrong)} tiles didn't come back as their rooms are: {'; '.join(wrong[:5])}")
    g.next_area += 1
    g.areas[area.number] = area
    if not save_area(g, area):
        raise ConvertFailed(f"Area {area.number} can't be written")
    report.number, report.zone, report.tiles = area.number, zone or 0, len(rooms)
    report.overrides = len(area.overrides)
    report.exits_out = sum(
        1 for o in area.overrides.values() for e in o.exits.values() if e is not None and e.to_room.grid is None
    )
    report.triggers = sum(len(o.triggers) for o in area.overrides.values())
    report.own_numbers = _own_numbers(g, rooms)


def convert_space(
    data_dir: Path, zone: int | None = None, size: tuple[int, int] = (MAP_ROWS + 1, MAP_COLS + 1)
) -> SpaceReport:
    """ConvertFailed if no Area could be made, with nothing written. size: the map's rows and columns (the tests'
    is smaller)."""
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
        print(f"No Area was made: {e}.", file=sys.stderr)
        return 1
    print(f"Area {report.number}, {NAME}, made in zone {report.zone}: {report.tiles} tiles, every one as its room is,")
    print(f"with {report.overrides} overrides and {report.exits_out} exits out of space.")
    print(f"Its tiles have the rooms' {_count(report.triggers, 'trigger')}: {report.own_numbers} lines of theirs")
    print("compare their room's own number (%self.vnum%), a tile's -1; the migration makes them %self.place%.")
    print(f"It is in {args.data_dir / AREA_FILES / f'{report.number}.json'}.")
    print("The space rooms are as they were, and the game still uses them: nothing uses the Area yet.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""The survey: what else of a migrated world could be an Area, for picking the spec's next regions (RegionArea).

    python -m dbat.migrate.survey DATABASE [--out FILE]

It reads the database (nothing is written to it) and writes FILE (survey.txt beside it): world content only, no
players.

- **Open ground** is a room whose look (its name and description) REPEATED rooms or more have.
- **A cluster** is open ground's rooms joined by compass exits that lead back, laid out by them from its lowest-numbered
  room (each where the first such exit to reach it says, if that place is free), of SMALLEST_CLUSTER rooms or more. It
  wraps a way if two of its exits or more lead off one edge to the room at the other, as Namek's did.
- **Each cluster, and each zone** (its rooms laid out as the admin panel shows them, every piece), is measured as
  dbat.convert_area would make it: the exits that disagree with the layout, the Boxes and the overrides it would
  take, the exits in and out, the resets and triggers on its tiles, and whether its room numbers are a lattice (each
  the first's and so many a step east and north). A pet shop, which a tile can't be, refuses it.

- **A passage** is rooms of any look joined by compass exits that lead back and have no door, laid out as a cluster
  is, of SMALLEST_CLUSTER rooms or more: the paths, roads and halls open ground misses (their rooms each described).
  It is measured as a cluster is, with the exits between its rooms an Area would make its grid's.
- **Each override is counted by what needs it:** what it holds (resets, triggers, extra descriptions, a special
  procedure: needed anyway, as a room's), else an exit out or a door (needed anyway), else a look no Box gives
  (a Box has 4 tiles or more), else only a way blocked (a neighbour on the grid it didn't lead to). The last two are
  what a narrow, winding passage costs: a Shape along a path would need neither.

The clusters come first, ranked by the rooms each override stands for: the most rooms a tile with nothing of its own
first; then the passages, the most exits an Area would drop first. Picking one is a spec change
(dbat/migrate/spec.py, a RegionArea)."""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

from dbat.consts import Direction, ExitFlag
from dbat.convert_area import MOST_SHAPES, Region, disagreements, make_area
from dbat.convert_space import ConvertFailed
from dbat.entities import Room
from dbat.entities.areas import STEPS, Area, Coordinates, TileOverride
from dbat.migrate.areas import in_database
from dbat.net.colour import colourize
from dbat.storage.world import load_areas, load_content, load_zones
from dbat.storage.world_store import WorldStore
from dbat.structs import GameWorld
from dbat.systems.room_layout import COMPASS, ExitFit, study
from dbat.systems.spec_assign import assign_rooms
from dbat.vnum import room_vnum

__all__ = ["REPEATED", "SMALLEST_CLUSTER", "Measured", "Survey", "main", "needed_for", "survey", "survey_text"]

REPEATED = 5  # a look so many rooms have, or more, is open ground's
SMALLEST_CLUSTER = 25  # fewer rooms aren't worth an Area
_WRAPS = 2  # exits off an edge to the room at the other that make a cluster wrap that way


@dataclass(slots=True)
class Measured:
    """A cluster or a zone, as an Area would be made of it."""

    name: str  # "zone 8 (The South Ocean)", "rooms from 795 (The Ocean)"
    rooms: int
    zones: list[int] = field(default_factory=list[int])  # the zones its rooms are in
    size: tuple[int, int] = (0, 0)  # east-west and north-south
    pieces: int = 1
    open_ground: int = 0
    disagree: int = 0
    wrap: tuple[int, int] = (0, 0)
    lattice: str = ""  # "east +1, north -40", or "" if it isn't one
    shapes: int = 0
    overrides: int = 0
    exits_in: int = 0
    exits_out: int = 0
    resets: int = 0
    triggers: int = 0
    exits_dropped: int = 0  # the exits between its rooms, its grid's on an Area (but those an override keeps)
    for_contents: int = 0  # overrides for what they hold (resets, triggers, extra descriptions, a special)
    for_exits: int = 0  # else for an exit out, or a door
    for_looks: int = 0  # else for a look no Box gives
    to_block: int = 0  # else only to block a way
    refused: str = ""  # why no Area can be made of it
    clusters: list[int] = field(default_factory=list[int])  # for a zone, the clusters (by rank) its rooms are in
    zone: bool = False  # a zone's (else a cluster's)

    @property
    def per_override(self) -> float:
        return self.rooms / max(1, self.overrides)


@dataclass(slots=True)
class Survey:
    rooms: int = 0
    open_ground: int = 0
    clusters: list[Measured] = field(default_factory=list[Measured])  # by rank
    passages: list[Measured] = field(default_factory=list[Measured])  # by rank
    zones: list[Measured] = field(default_factory=list[Measured])  # by number
    errors: list[str] = field(default_factory=list[str])  # what the game logged as wrong, reading it


def _key(room: Room) -> tuple[str, str]:
    return (room.name, room.description)


def _to(room: Room, way: Direction) -> room_vnum | None:
    e = room.exits.get(way)
    return e.to_room.vnum if e is not None else None


def _leads_back(g: GameWorld, n: room_vnum, way: Direction, to: room_vnum) -> bool:
    there = g.room(to)
    return there is not None and _to(there, way.reverse()) == n


def _door(room: Room, way: Direction) -> bool:
    e = room.exits.get(way)
    return e is not None and ExitFlag.ISDOOR in e.exit_info


def _cluster(g: GameWorld, start: room_vnum, open_rooms: set[room_vnum], *, doorless: bool = False
             ) -> dict[room_vnum, Coordinates]:  # fmt: skip
    """The open rooms reached from start by compass exits that lead back (doorless: and have no door), each where the
    first to reach it says (if free); taken from open_rooms."""
    where = {start: Coordinates()}
    taken = {Coordinates(): start}
    open_rooms.discard(start)
    queue = [start]
    while queue:
        n = queue.pop(0)
        room = g.room(n)
        assert room is not None
        for way in COMPASS:
            to = _to(room, way)
            step = where[n].step(way)
            if to is None or to not in open_rooms or step is None or step in taken or not _leads_back(g, n, way, to):
                continue
            if doorless and (_door(room, way) or _door(_room(g, to), way.reverse())):
                continue
            where[to], taken[step] = step, to
            open_rooms.discard(to)
            queue.append(to)
    return where


def _span(where: Iterable[Coordinates]) -> tuple[Coordinates, tuple[int, int]]:
    """The south-west corner, and the width and height."""
    cs = list(where)
    x0, y0 = min(c.x for c in cs), min(c.y for c in cs)
    return Coordinates(x0, y0, 0), (max(c.x for c in cs) - x0 + 1, max(c.y for c in cs) - y0 + 1)


def _wrap(g: GameWorld, where: Mapping[room_vnum, Coordinates]) -> tuple[int, int]:
    """The width and height it wraps by (0, not that way): where _WRAPS exits or more lead off an edge to the room
    at the other."""
    corner, (width, height) = _span(where.values())
    seen = Counter[str]()
    for n, at in where.items():
        room = g.room(n)
        assert room is not None
        for way in STEPS:
            to = _to(room, way)
            step = at.step(way)
            if to is None or to not in where or step is None or where[to] == step:
                continue
            x = (step.x - corner.x) % width + corner.x
            y = (step.y - corner.y) % height + corner.y
            if where[to] == Coordinates(x, y, step.z):
                if x != step.x:
                    seen["x"] += 1
                if y != step.y:
                    seen["y"] += 1
    return (width if seen["x"] >= _WRAPS else 0, height if seen["y"] >= _WRAPS else 0)


def _lattice(g: GameWorld, where: Mapping[room_vnum, Coordinates], wrap: tuple[int, int]) -> str:
    """ "east +A, north +B" if every room's number is the first's and A for each step east, B north; else "". Where
    it wraps, the layout's seam may be anywhere: across it, a number may be off by A times the width or B times the
    height."""
    east, north = Counter[int](), Counter[int]()
    for n, at in where.items():
        room = g.room(n)
        assert room is not None
        for way, counts in ((Direction.EAST, east), (Direction.NORTH, north)):
            to = _to(room, way)
            if to is not None and to in where and where[to] == at.step(way):
                counts[to.value - n.value] += 1
    if not east or not north:
        return ""
    a, b = east.most_common(1)[0][0], north.most_common(1)[0][0]
    if a == 0 or b == 0:
        return ""
    base = Counter(n.value - a * at.x - b * at.y for n, at in where.items())
    first = base.most_common(1)[0][0]
    width, height = wrap
    seams = {first + i * a * width + j * b * height for i in (-1, 0, 1) for j in (-1, 0, 1)}
    if not set(base) <= seams:
        return ""
    return f"east {a:+d}, north {b:+d}"


def needed_for(o: TileOverride) -> str:
    """What needs the override, as the module says."""
    if o.resets or o.triggers or o.extra_descriptions or o.special is not None:
        return "contents"
    if any(e is not None for e in o.exits.values()):
        return "exits"
    if any(getattr(o, f) is not None for f in ("sector", "name", "description", "flags", "gravity", "display")):
        return "looks"
    return "block"


def _count_needs(done: Measured, area: Area) -> None:
    needs = Counter(needed_for(o) for o in area.overrides.values())
    done.for_contents, done.for_exits, done.for_looks, done.to_block = (
        needs["contents"], needs["exits"], needs["looks"], needs["block"]
    )  # fmt: skip


def _measure(g: GameWorld, done: Measured, where: Mapping[room_vnum, Coordinates], wrap: tuple[int, int],
             incoming: Mapping[room_vnum, list[room_vnum]]) -> None:  # fmt: skip
    """What an Area of the rooms laid out so would take (convert_area's make_area), into done."""
    corner, done.size = _span(where.values())
    shift = {n: Coordinates(at.x - corner.x, at.y - corner.y, at.z) for n, at in where.items()}
    start = min(shift, key=lambda n: n.value)
    members = frozenset(shift)
    region = Region(done.name, members, start, shift[start], wrap)
    rooms = {at: n for n, at in sorted(shift.items(), key=lambda item: item[1])}
    done.wrap = wrap
    done.disagree = len(disagreements(g, region, rooms))
    done.lattice = _lattice(g, where, wrap)
    done.zones = sorted(Counter(z.number.value for n in members if (z := _room(g, n).zone) is not None))
    done.exits_in = sum(1 for n in members for f in incoming.get(n, []) if f not in members)
    try:
        area = make_area(g, region, rooms, 0, None)
    except ConvertFailed as e:
        done.refused = str(e)
        return
    done.shapes, done.overrides = len(area.shapes), len(area.overrides)
    done.exits_out = sum(
        1 for o in area.overrides.values() for e in o.exits.values() if e is not None and e.to_room.grid is None
    )
    done.resets = sum(len(o.resets) for o in area.overrides.values())
    done.triggers = sum(len(o.triggers) for o in area.overrides.values())
    kept = sum(
        1 for o in area.overrides.values() for e in o.exits.values() if e is not None and e.to_room.grid is not None
    )
    within = sum(1 for n in members for e in _room(g, n).exits.values() if e.to_room.vnum in members)
    done.exits_dropped = within - kept
    _count_needs(done, area)


def _plain(g: GameWorld, text: str) -> str:
    """The text without its colour codes."""
    return colourize(g, text, False, {}, len(text) + 2).text


def _room(g: GameWorld, n: room_vnum) -> Room:
    room = g.room(n)
    assert room is not None
    return room


def _survey(g: GameWorld, _store: WorldStore) -> Survey:
    load_content(g, "triggers")
    load_zones(g)
    load_areas(g)
    assign_rooms(g)
    rooms = [_room(g, n) for n in sorted(g.rooms.vnums(), key=lambda n: n.value)]
    looks = Counter(_key(r) for r in rooms)
    open_rooms = {r.number for r in rooms if looks[_key(r)] >= REPEATED}
    incoming: dict[room_vnum, list[room_vnum]] = {}
    for r in rooms:
        for e in r.exits.values():
            if (to := e.to_room.vnum) is not None:
                incoming.setdefault(to, []).append(r.number)
    done = Survey(rooms=len(rooms), open_ground=len(open_rooms))
    left = set(open_rooms)
    clusters: list[tuple[Measured, set[room_vnum]]] = []
    for r in rooms:
        if r.number not in left:
            continue
        where = _cluster(g, r.number, left)
        if len(where) < SMALLEST_CLUSTER:
            continue
        name = _plain(g, Counter(_room(g, n).name for n in where).most_common(1)[0][0])
        measured = Measured(f"rooms from {r.number.value} ({name})", len(where), open_ground=len(where))
        _measure(g, measured, where, _wrap(g, where), incoming)
        clusters.append((measured, set(where)))
    clusters.sort(key=lambda c: (c[0].refused != "", -c[0].per_override, -c[0].rooms))
    done.clusters = [m for m, _ in clusters]
    left = set(r.number for r in rooms)
    passages: list[Measured] = []
    for r in rooms:
        if r.number not in left:
            continue
        where = _cluster(g, r.number, left, doorless=True)
        if len(where) < SMALLEST_CLUSTER:
            continue
        name = _plain(g, Counter(_room(g, n).name for n in where).most_common(1)[0][0])
        measured = Measured(f"rooms from {r.number.value} ({name})", len(where))
        measured.open_ground = sum(1 for n in where if n in open_rooms)
        _measure(g, measured, where, _wrap(g, where), incoming)
        members = set(where)
        measured.clusters = [i + 1 for i, (_, c) in enumerate(clusters) if c & members]
        passages.append(measured)
    passages.sort(key=lambda m: (m.refused != "", -m.exits_dropped, -m.rooms))
    done.passages = passages
    for _, zone in g.zones.visit():
        zone_rooms = sorted(zone.rooms(), key=lambda r: r.number.value)
        if not zone_rooms:
            continue
        laid = study(g, zone_rooms)
        measured = Measured(f"zone {zone.number.value} ({_plain(g, zone.name)})", len(zone_rooms), zone=True)
        measured.pieces = len(set(laid.layout.piece.values()))
        measured.open_ground = sum(1 for r in zone_rooms if r.number in open_rooms)
        _measure(g, measured, laid.layout.at, (0, 0), incoming)
        measured.disagree = laid.count(ExitFit.DISAGREES)  # (study's: between the pieces too)
        numbers = {r.number for r in zone_rooms}
        measured.clusters = [i + 1 for i, (_, members) in enumerate(clusters) if members & numbers]
        done.zones.append(measured)
    return done


def survey(database: Path) -> Survey:
    """The survey of the migrated database (read, never written)."""
    done, errors = in_database(database.parent, database, _survey)
    done.errors = errors
    return done


def _count(n: int, what: str, many: str = "") -> str:
    return f"{n} {what if n == 1 else (many or what + 's')}"


def _line(m: Measured) -> list[str]:
    width, height = m.size
    wraps = {(0, 0): "", (width, 0): ", wraps east-west", (0, height): ", wraps north-south"}.get(
        m.wrap, ", wraps every way"
    )
    zones = ", ".join(map(str, m.zones))
    in_zones = f"; zone{'s' if len(m.zones) != 1 else ''} {zones}" if not m.zone else ""
    lines = [f"{m.name}: {_count(m.rooms, 'room')}, {width}x{height}{wraps}{in_zones}"]
    laid = [f"{_count(m.pieces, 'piece')}"] if m.pieces != 1 else []
    laid.append(f"{_count(m.disagree, 'exit')} disagree{'s' if m.disagree == 1 else ''}")
    laid.append(f"numbers a lattice ({m.lattice})" if m.lattice else "numbers no lattice")
    if m.open_ground != m.rooms:
        laid.insert(0, f"{m.open_ground} open ground")
    lines.append("    " + "; ".join(laid))
    if m.refused:
        lines.append(f"    no Area: {m.refused}")
    else:
        lines.append(f"    {_count(m.shapes, 'Box', 'Boxes')}, {_count(m.overrides, 'override')} "
                     f"({m.per_override:.1f} rooms an override); {m.exits_in} exits in, {m.exits_out} out; "
                     f"{_count(m.resets, 'reset')}, {_count(m.triggers, 'trigger')}")  # fmt: skip
        if m.overrides:
            lines.append(
                f"    overrides for: {m.for_contents} what they hold, {m.for_exits} exits out or doors, "
                f"{m.for_looks} looks, {m.to_block} only to block; {m.exits_dropped} exits dropped"
            )
    if m.clusters:
        lines.append(f"    in cluster{'s' if len(m.clusters) != 1 else ''} {', '.join(map(str, m.clusters))}")
    return lines


def survey_text(done: Survey, database: Path) -> str:
    out = [
        f"The survey of {database.name}: what else could be an Area (python -m dbat.migrate.survey).",
        "",
        f"{_count(done.rooms, 'room')}, {done.open_ground} of them open ground (a look {REPEATED} rooms or more have).",
        f"A cluster is open ground's rooms joined by compass exits that lead back, {SMALLEST_CLUSTER} rooms or more.",
        f"Each is measured as an Area of it would be made (dbat.convert_area); with over {MOST_SHAPES} Boxes, or a",
        "pet shop, none can be. Picking one is a spec change (a RegionArea in dbat/migrate/spec).",
        "",
        f"Clusters ({len(done.clusters)}), the most rooms an override first:",
    ]
    for i, m in enumerate(done.clusters, 1):
        out += [f"{i:4}. " + (lines := _line(m))[0], *lines[1:]]
    out += [
        "",
        f"Passages ({len(done.passages)}): rooms of any look joined by compass exits that lead back, with no door,",
        f"{SMALLEST_CLUSTER} rooms or more; the most exits an Area would drop first. An override only for a look or to",
        "block is what a Shape along a path would save:",
    ]
    for i, m in enumerate(done.passages, 1):
        out += [f"{i:4}. " + (lines := _line(m))[0], *lines[1:]]
    out += ["", f"Zones ({len(done.zones)}), by number, their rooms laid out as the admin panel shows them:"]
    for m in done.zones:
        out += ["  " + (lines := _line(m))[0], *lines[1:]]
    if done.errors:
        out += [
            "",
            f"What the game logged as wrong, reading it ({len(done.errors)}):",
            *(f"  {e}" for e in done.errors),
        ]
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m dbat.migrate.survey", description=(__doc__ or "").split(":")[0])
    parser.add_argument("database", type=Path, help="a migrated database (python -m dbat.migrate)")
    parser.add_argument("--out", type=Path, help="where the survey goes (survey.txt beside the database)")
    args = parser.parse_args(argv)
    if not args.database.is_file():
        print(f"There is no database {args.database}.", file=sys.stderr)
        return 1
    out = args.out or args.database.with_name("survey.txt")
    done = survey(args.database.resolve())
    out.write_text(survey_text(done, args.database), encoding="utf-8")
    print(
        f"{_count(len(done.clusters), 'cluster')}, {_count(len(done.passages), 'passage')} and "
        f"{_count(len(done.zones), 'zone')} surveyed: {out}."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

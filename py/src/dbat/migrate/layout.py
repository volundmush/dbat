"""The zone layout (dbat/migrate/zones.toml, Andrew's to change): the zones the world is to have, as a tree, and which
rooms and Areas each takes. Every zone is renumbered; room numbers stay.

    leftovers = 9000          # where the zones for rooms no zone picks are numbered from

    [[zone]]
    number = 100
    name = "Earth"
    planet = "earth"          # a planet's zone: it takes the old one's planet settings

      [[zone.zone]]           # a zone in it
      number = 110
      name = "Nexus City"
      places = ["Nexus City", { place = "Gero's Lab", room = 7701 }]
                              # the rooms named "Nexus City: ..." (colour codes and case aside); of a place that
                              # comes in separate groups, the group joined to that room
      connected = true        # and the unnamed rooms reached from them without a door
      rooms = [1716, "1720-1729"]  # rooms placed by hand (the zone studio writes these), before anything else
      numbers = [1100, 1199]  # where a new room in it is numbered
      lifespan = 10           # and reset_mode, builders, flags, gravity, min_level, max_level: else as below

    [[zone]]
    number = 200
    name = "Space"
    areas = ["Space"]         # Areas by name

Which rooms a zone gets, in this order:

0. **By hand:** the rooms of its `rooms` (numbers, and runs "a-b"), which the zone studio (zones_studio.py) writes
   when a room is given to a zone that no place or pick would give it. A room in two zones' `rooms`, or one that isn't
   in the world (the C++ may have deleted it since), is refused.
1. **By place:** each room whose place (systems/zone_tree.py's place_of: its name before its first colon) is one of
   the zone's `places`. A place may come in separate groups, its rooms joined among themselves by exits (any, doors
   too) into several (three Gero's Labs): `{ place = ..., room = N }` takes only the group room N is in, and a plain
   name the place's rooms that no such pick takes (none, if every group is picked). Two zones may not name one place
   plainly, nor pick one group, and a place no room has is refused.
2. **By connection:** the `connected` zones grow together, a step at a time, from the rooms they have, through exits
   that lead back and have no door, into rooms no zone has yet, never across a planet's edge (the room reached is on
   the planet the room it's reached from was on, or both on none): each goes to the nearest, ties to the one first in
   the file.
3. **Leftovers:** what's left stays together by old zone, each a zone "Unsorted: <its old name>", numbered from
   `leftovers` in old zones' order, under the zone that is its old planet's (at the top if none is).

What a zone doesn't say it takes from the old zone most of its rooms came from (builders, flags, levels, gravity),
and its reset timing from its rooms' most common; a planet's zone, from the old zone that was that planet. plan()
works it all out on the world's documents without changing them; dbat/migrate/zones.py applies it."""

from __future__ import annotations

import tomllib
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from itertools import count
from pathlib import Path
from typing import ClassVar, cast

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from dbat.consts import Direction
from dbat.storage.world_json import AreaFile, FileModel, ZoneFile
from dbat.storage.world_store import WorldKind
from dbat.systems.zone_tree import number_runs, place_of

__all__ = [
    "LAYOUT_FILE",
    "Layout",
    "LayoutError",
    "LayoutZone",
    "PlacePick",
    "Planned",
    "layout_zones",
    "parse_layout",
    "place_groups",
    "plan",
    "planet_of",
    "read_layout",
    "room_numbers",
]

LAYOUT_FILE = Path(__file__).with_name("zones.toml")

_WAYS = {d.name.lower(): d for d in Direction}


class PlacePick(FileModel):
    """One group of a place's rooms: those joined to the room, among the place's, by any exit."""

    place: str
    room: int


class LayoutZone(FileModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(extra="forbid", strict=True, validate_by_name=True)
    number: int
    name: str
    planet: str | None = None
    places: list[str | PlacePick] = []
    grows: bool = Field(default=False, validation_alias="connected")  # the file says `connected = true`
    areas: list[str] = []
    rooms: list[int | str] = []  # by hand: numbers, and runs "a-b"
    numbers: tuple[int, int] | None = None
    lifespan: int | None = None
    reset_mode: int | None = None
    builders: str | None = None
    flags: list[str] | None = None
    gravity: int | None = None
    min_level: int | None = None
    max_level: int | None = None
    zone: list[LayoutZone] = []  # the zones in it


class Layout(FileModel):
    leftovers: int = 9000
    zone: list[LayoutZone] = []


class LayoutError(Exception):
    """What is wrong with a layout: each problem."""

    def __init__(self, problems: Sequence[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = list(problems)


def layout_zones(layout: Layout) -> Iterator[tuple[LayoutZone, LayoutZone | None]]:
    """Every zone of the layout with the one it is in, in the file's order (a zone before the zones in it)."""

    def walk(zone: LayoutZone, parent: LayoutZone | None) -> Iterator[tuple[LayoutZone, LayoutZone | None]]:
        yield zone, parent
        for child in zone.zone:
            yield from walk(child, zone)

    for top in layout.zone:
        yield from walk(top, None)


def room_numbers(entries: Sequence[int | str]) -> Iterator[int]:
    """The rooms of a zone's `rooms`: each number, and each number of each run "a-b" (ValueError if one isn't)."""
    for entry in entries:
        if isinstance(entry, int):
            yield entry
            continue
        low, dash, high = entry.partition("-")
        if not dash or not low.strip().isdigit() or not high.strip().isdigit() or int(low) > int(high):
            raise ValueError(entry)
        yield from range(int(low), int(high) + 1)


def _check(layout: Layout) -> list[str]:
    problems: list[str] = []
    seen: dict[int, str] = {}
    spans: list[tuple[int, int, str]] = []
    by_hand: dict[int, int] = {}
    for z, _ in layout_zones(layout):
        what = f"zone {z.number} ({z.name})"
        for entry in z.rooms:
            try:
                numbers = list(room_numbers([entry]))
            except ValueError:
                problems.append(f"{what}: {entry!r} in its rooms is neither a number nor a run a-b")
                continue
            for n in numbers:
                if n in by_hand:
                    problems.append(f"{what}: room {n} is zone {by_hand[n]}'s too")
                by_hand.setdefault(n, z.number)
        if z.number in seen:
            problems.append(f"{what}: number {z.number} is {seen[z.number]}'s too")
        seen.setdefault(z.number, z.name)
        if z.numbers is not None:
            low, high = z.numbers
            if low > high:
                problems.append(f"{what}: its numbers {low}-{high} run backwards")
            for a, b, other in spans:
                if low <= b and a <= high:
                    problems.append(f"{what}: its numbers {low}-{high} overlap {other}'s {a}-{b}")
            spans.append((low, high, what))
    return problems


def read_layout(path: Path = LAYOUT_FILE) -> Layout:
    """The layout in the file (an empty one if there is none); LayoutError for what is wrong with it alone."""
    if not path.is_file():
        return Layout()
    return parse_layout(path.read_text(encoding="utf-8"), path.name)


def parse_layout(text: str, name: str = LAYOUT_FILE.name) -> Layout:
    """The layout a file's text holds; LayoutError for what is wrong with it alone (each problem named after name)."""
    try:
        layout = Layout.model_validate(tomllib.loads(text), strict=False)
    except tomllib.TOMLDecodeError as e:
        raise LayoutError([f"{name}: {e}"]) from e
    except ValidationError as e:
        raise LayoutError([f"{name}: {'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors()]) from e
    if problems := _check(layout):
        raise LayoutError(problems)
    return layout


@dataclass(slots=True)
class Planned:
    """Where the layout puts everything: each room's new zone and how it got there ("hand", "place", "connection",
    "leftover"), each Area's, the leftover zones made, and what stood in the way."""

    zone_of: dict[int, int] = field(default_factory=dict[int, int])  # room: its new zone
    how: dict[int, str] = field(default_factory=dict[int, str])  # room: "hand", "place", "connection" or "leftover"
    area_zone: dict[int, int] = field(default_factory=dict[int, int])  # Area: its new zone
    old_area_zone: dict[int, int] = field(default_factory=dict[int, int])  # Area: its old zone
    leftovers: list[LayoutZone] = field(default_factory=list[LayoutZone])  # made for the rooms left
    leftover_parent: dict[int, int | None] = field(default_factory=dict[int, int | None])  # leftover zone: its parent
    old_zone: dict[int, int] = field(default_factory=dict[int, int])  # room: its old zone
    problems: list[str] = field(default_factory=list[str])

    def __bool__(self) -> bool:
        return not self.problems

    def moved(self) -> dict[int, Counter[int]]:
        """Each old zone: how many of its rooms went to each new one."""
        out: dict[int, Counter[int]] = {}
        for room, new in self.zone_of.items():
            out.setdefault(self.old_zone[room], Counter())[new] += 1
        return out


def _neighbours(zones: Sequence[ZoneFile]) -> dict[int, list[int]]:
    """Each room's rooms next door: through an exit with no door, to a room whose exit back leads to it."""
    exits: dict[int, dict[Direction, int]] = {}
    doors: set[tuple[int, Direction]] = set()
    for z in zones:
        for r in z.rooms:
            for name, e in r.exits.items():
                way = _WAYS.get(name)
                if way is not None and isinstance(e.to, int):
                    exits.setdefault(r.number, {})[way] = e.to
                    if e.door:
                        doors.add((r.number, way))
    out: dict[int, list[int]] = {}
    for n, ways in exits.items():
        for way, to in ways.items():
            back = way.reverse()
            if (n, way) in doors or (to, back) in doors or exits.get(to, {}).get(back) != n:
                continue
            out.setdefault(n, []).append(to)
    return out


def plan(layout: Layout, documents: Mapping[WorldKind, list[BaseModel]]) -> Planned:
    """Where the layout puts every room and Area of the documents, as the module says (they aren't changed)."""
    done = Planned()
    zones = cast("list[ZoneFile]", documents.get("zones", []))
    areas = cast("list[AreaFile]", documents.get("areas", []))
    names = {r.number: r.name for z in zones for r in z.rooms}
    done.old_zone = {r.number: z.number for z in zones for r in z.rooms}
    done.old_area_zone = {a.number: a.zone for a in areas if a.zone is not None}
    planets = {z.planet: z for z in zones if z.planet}
    everything = list(layout_zones(layout))
    # 0. by hand (read_layout refused a room twice)
    for z, _ in everything:
        missing = [n for n in room_numbers(z.rooms) if n not in names]
        if missing:
            done.problems.append(f"zone {z.number} ({z.name}): rooms {number_runs(missing)} aren't in the world")
        for n in room_numbers(z.rooms):
            if n in names:
                done.zone_of.setdefault(n, z.number)
                done.how.setdefault(n, "hand")
    # 1. by place: the groups picked first, then the places named plainly
    groups = place_groups(zones)
    claimed: dict[str, int] = {}
    for z, _ in everything:
        what = f"zone {z.number} ({z.name})"
        if z.planet is not None and z.planet not in planets:
            done.problems.append(f"{what}: there is no planet {z.planet!r}")
        for pick in (p for p in z.places if isinstance(p, PlacePick)):
            key = pick.place.strip().lower()
            group = next((g for g in groups.get(key, []) if pick.room in g), None)
            if group is None:
                done.problems.append(f"{what}: room {pick.room} isn't of place {pick.place!r}")
                continue
            for n in group:
                if done.how.get(n) == "hand":
                    continue
                if n in done.zone_of:
                    done.problems.append(f"{what}: place {pick.place!r}'s group of room {pick.room} is zone "
                                         f"{done.zone_of[n]}'s too")  # fmt: skip
                    break
                done.zone_of[n], done.how[n] = z.number, "place"
        for place in (p for p in z.places if isinstance(p, str)):
            key = place.strip().lower()
            if key in claimed:
                done.problems.append(f"{what}: place {place!r} is zone {claimed[key]}'s too")
            claimed.setdefault(key, z.number)
    for n, name in names.items():
        place = place_of(name)
        if place is not None and place.lower() in claimed and n not in done.zone_of:
            done.zone_of[n], done.how[n] = claimed[place.lower()], "place"
    for z, _ in everything:
        done.problems += [f"zone {z.number} ({z.name}): no room is of place {p!r}" for p in z.places
                          if isinstance(p, str) and p.strip().lower() not in groups]  # fmt: skip
    # 2. by connection: every connected zone a step at a time, in the file's order
    growing = {z.number for z, _ in everything if z.grows}
    order = {z.number: i for i, (z, _) in enumerate(everything)}
    old_by_number = {z.number: z for z in zones}
    room_planet = {r.number: planet_of(z, old_by_number) for z in zones for r in z.rooms}
    next_door = _neighbours(zones)
    edge = sorted((n for n, zn in done.zone_of.items() if zn in growing), key=lambda n: (order[done.zone_of[n]], n))
    while edge:
        step: dict[int, int] = {}
        for n in edge:
            for to in sorted(next_door.get(n, [])):
                if to not in done.zone_of and to not in step and room_planet.get(to) == room_planet.get(n):
                    step[to] = done.zone_of[n]
        for to, zn in step.items():
            done.zone_of[to], done.how[to] = zn, "connection"
        edge = sorted(step, key=lambda n: (order[step[n]], n))
    # 3. leftovers, by old zone
    top_of_planet = {z.planet: z.number for z, _ in everything if z.planet}
    old = {z.number: z for z in zones}
    taken = {z.number for z, _ in everything}
    made_for: dict[int, int] = {}  # old zone: its leftover zone
    number = layout.leftovers

    def leftover(zone: ZoneFile) -> int:
        nonlocal number
        if zone.number not in made_for:
            number = next(n for n in count(number) if n not in taken)
            taken.add(number)
            done.leftovers.append(LayoutZone(number=number, name=f"Unsorted: {zone.name}"))
            planet = planet_of(zone, old)
            done.leftover_parent[number] = top_of_planet.get(planet) if planet is not None else None
            made_for[zone.number] = number
        return made_for[zone.number]

    for z in sorted(zones, key=lambda z: z.number):
        for n in [r.number for r in z.rooms if r.number not in done.zone_of]:
            done.zone_of[n], done.how[n] = leftover(z), "leftover"
    # the Areas
    wanted: dict[str, int] = {}
    for z, _ in everything:
        for name in z.areas:
            if name.strip().lower() in wanted:
                done.problems.append(f"zone {z.number} ({z.name}): Area {name!r} is zone {wanted[name.lower()]}'s too")
            wanted.setdefault(name.strip().lower(), z.number)
    by_name = {a.name.strip().lower(): a for a in areas}
    done.problems += [f"there is no Area {name!r}" for name in wanted if name not in by_name]
    for a in areas:  # (one the layout doesn't name goes where most of its old zone's rooms went, or with its zone)
        if a.name.strip().lower() in wanted:
            done.area_zone[a.number] = wanted[a.name.strip().lower()]
        elif a.zone is not None and a.zone in old:
            went = Counter(zn for n, zn in done.zone_of.items() if done.old_zone[n] == a.zone).most_common(1)
            done.area_zone[a.number] = went[0][0] if went else leftover(old[a.zone])
    return done


def place_groups(zones: Sequence[ZoneFile]) -> dict[str, list[list[int]]]:
    """Each place (by its name in lower case): its rooms in groups, each joined among themselves by exits (any, either
    way, doors too), the largest first (then by first room)."""
    of_place: dict[str, set[int]] = {}
    for z in zones:
        for r in z.rooms:
            if (place := place_of(r.name)) is not None:
                of_place.setdefault(place.lower(), set()).add(r.number)
    joined: dict[int, set[int]] = {}
    place_of_room = {n: key for key, ns in of_place.items() for n in ns}
    for z in zones:
        for r in z.rooms:
            for e in r.exits.values():
                to, mine = e.to, place_of_room.get(r.number)
                if isinstance(to, int) and mine is not None and place_of_room.get(to) == mine:
                    joined.setdefault(r.number, set()).add(to)
                    joined.setdefault(to, set()).add(r.number)
    out: dict[str, list[list[int]]] = {}
    for key, ns in of_place.items():
        left, found = set(ns), list[list[int]]()
        while left:
            stack, group = [min(left)], set[int]()
            while stack:
                n = stack.pop()
                if n not in group:
                    group.add(n)
                    stack += [m for m in joined.get(n, ()) if m not in group]
            left -= group
            found.append(sorted(group))
        out[key] = sorted(found, key=lambda g: (-len(g), g[0]))
    return out


def planet_of(zone: ZoneFile, old: Mapping[int, ZoneFile]) -> str | None:
    """The planet the old zone is on: its own, or the nearest of its parents'."""
    seen: set[int] = set()
    z: ZoneFile | None = zone
    while z is not None and z.number not in seen:
        if z.planet:
            return z.planet
        seen.add(z.number)
        z = old.get(z.parent) if z.parent is not None else None
    return None

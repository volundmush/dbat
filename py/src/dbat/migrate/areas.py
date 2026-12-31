"""The migration's Areas made of rooms: each region of the spec's (RegionArea) made one Area of its zone, exactly, by
dbat.convert_area, checked tile by tile against its rooms; and space (dbat/migrate/space.py), by the same steps here.
Then the rooms are deleted, and everything that named one names its tile.

- **The Area:** every tile as its room was, in everything: its look, its exits (a door, a way out of the region), its
  resets, triggers, extra descriptions and special procedure (convert_area's make_area and check). An exit that
  disagrees with the layout stops it, unless the rule fixes it to the grid; and so does a pet shop (its pets wait in
  the room numbered after it).
- **What named a room** (dbat/migrate/rewrite.py): the exits into the region, the zones' orbits and warp points, the
  landing sites, a Structure's or Vehicle's standing, the scripts, and the players' places and buoys and the shadow
  dragons'. What can hold a room's number only (an object's values) is left, and listed.
- **A script's `%random.N%`** where it names a room and N reaches the region's first room can pick a room that's gone:
  listed.
- **The zones:** each that held the region's rooms, the Area's own but, is deleted if it's then left with no rooms and
  holds no zone or Area; else kept.
- **A Save Room in the region** would lose what it keeps: it stops the migration.
- **A STAY_ZONE mob** a tile resets stays in the Area's zone, which is the whole Area now: they're listed.

What it made, and what became of each, is in the report."""

from __future__ import annotations

import contextlib
import io
import re
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import cast

from pydantic import BaseModel

from dbat.consts import Direction
from dbat.convert_area import Region, check, disagreements, exits_in, make_area, place
from dbat.convert_space import ConvertFailed, read_back
from dbat.database.engine import open_database
from dbat.database.world import SqlWorld
from dbat.entities.areas import Area, Coordinates
from dbat.entities.game_world import game_world_create
from dbat.entities.location import GridKind, GridRef
from dbat.entities.resets import LoadMob, each_reset
from dbat.migrate.rewrite import NAMING, Rewritten, rewrite
from dbat.migrate.rules import PlaceSlot, RegionArea, room_number, state_place_slots
from dbat.storage.content_json import MobPrototypeFile, TriggerPrototypeFile
from dbat.storage.etc_json import TimeDocument
from dbat.storage.kept_json import SavedRoomDocument
from dbat.storage.world import load_areas, load_content, load_zones, save_area
from dbat.storage.world_json import AreaFile, ZoneFile
from dbat.storage.world_store import WorldKind, WorldStore
from dbat.structs import GameWorld
from dbat.systems.spec_assign import assign_rooms
from dbat.util.log import set_logfile
from dbat.vnum import room_vnum, zone_vnum

__all__ = [
    "AreaFailed",
    "AreaMoved",
    "RegionMoved",
    "area_shown",
    "in_database",
    "move_region",
    "no_save_rooms",
    "put_area",
    "region_of",
]


class AreaFailed(Exception):
    """Why the rooms couldn't be made an Area (nothing of it was written)."""


@dataclass
class AreaMoved:
    """What a step making rooms an Area did."""

    area: int = 0  # the Area's number
    tiles: int = 0
    shapes: int = 0
    overrides: int = 0
    exits_out: list[str] = field(default_factory=list[str])  # each tile's exit out of the Area, with both ends
    resets: list[str] = field(default_factory=list[str])  # each tile's resets, its room's
    rooms_deleted: int = 0
    zones_deleted: list[int] = field(default_factory=list[int])  # the zones that held them, left with nothing
    zones_kept: list[str] = field(default_factory=list[str])  # a zone that held its rooms, kept: why
    rewritten: Rewritten = field(default_factory=Rewritten)  # what named a room, now a tile
    players_moved: list[str] = field(default_factory=list[str])  # a player's place or buoy, a shadow dragon's
    random_rooms: list[str] = field(default_factory=list[str])  # a script's %random.N% that can pick a room gone
    log: list[str] = field(default_factory=list[str])  # what the game logged as wrong meanwhile (SYSERR)


@dataclass
class RegionMoved(AreaMoved):
    """What became of a region (the spec's RegionArea)."""

    name: str = ""
    zone: int = 0
    exits_in: int = 0  # exits of other rooms into it: each rewritten
    triggers: int = 0  # its rooms' triggers, on their tiles
    fixed: list[str] = field(default_factory=list[str])  # the exits fixed to the grid
    stay_zone: list[str] = field(default_factory=list[str])  # a STAY_ZONE mob a tile resets: the Area is its zone


def _tiles(area: Area, rooms: dict[Coordinates, room_vnum]) -> dict[int, str]:
    grid = GridRef(GridKind.AREA, area.number)
    return {n.value: f"{grid}:{at}" for at, n in rooms.items()}


def area_shown(area: Area, rooms: dict[Coordinates, room_vnum], done: AreaMoved) -> None:
    """The Area's counts, its exits out and its resets, in done."""
    done.area, done.tiles, done.shapes, done.overrides = area.number, len(rooms), len(area.shapes), len(area.overrides)
    for at, o in sorted(area.overrides.items()):
        for way, e in o.exits.items():
            if e is not None and e.to_room.grid is None:
                done.exits_out.append(f"tile {at} (room {rooms[at].value}) {way.name.lower()} to {e.to_room}")
        if o.resets:
            done.resets.append(f"tile {at} (room {rooms[at].value}): {len(o.resets)}")


def _owns(store: WorldStore, zone: ZoneFile, zones: list[ZoneFile]) -> str | None:
    """What a zone with no rooms still holds, if anything: a zone in it, or an Area. (Mobs, objects and the rest
    belong to no zone: a zone's range numbering them doesn't keep it.)"""
    if any(z.parent == zone.number for z in zones):
        return "a zone is in it"
    if any(a.zone == zone.number for a in cast("list[AreaFile]", store.all("areas"))):
        return "an Area is in it"
    return None


def _zones(store: WorldStore, keep: int, members: set[int], done: AreaMoved) -> tuple[list[ZoneFile], set[int]]:
    """The zones, the rooms taken out of them, but those then left to delete (keep, the Area's, is kept); the zones
    changed so."""
    zones = cast("list[ZoneFile]", store.all("zones"))
    emptied: list[ZoneFile] = []
    changed: set[int] = set()
    for z in zones:
        kept = [r for r in z.rooms if r.number not in members]
        if len(kept) != len(z.rooms):
            done.rooms_deleted += len(z.rooms) - len(kept)
            z.rooms = kept
            changed.add(z.number)
            if not kept and z.number != keep:
                emptied.append(z)
    for z in emptied:
        why = _owns(store, z, [z2 for z2 in zones if z2.number not in done.zones_deleted])
        if why is None:
            done.zones_deleted.append(z.number)
        else:
            done.zones_kept.append(f"#{z.number} {z.name}: {why}")
    return [z for z in zones if z.number not in done.zones_deleted], changed


def _time_slots(documents: Iterable[BaseModel]) -> Iterator[PlaceSlot]:
    for doc in cast("Iterable[TimeDocument]", documents):
        for i in range(1, 8):
            name = f"shadow_dragon_{i}"
            yield PlaceSlot(
                f"shadow dragon {i}",
                lambda doc=doc, name=name: cast("str | None", getattr(doc, name)),
                lambda v, doc=doc, name=name: setattr(doc, name, None if v is None else str(v)),
            )


def _move_players(store: WorldStore, tiles: dict[int, str], done: AreaMoved) -> None:
    """The players' places and buoys, and the shadow dragons', in a room now a tile: that tile."""
    for kind in cast("tuple[WorldKind, ...]", ("characters", "player_index", "time")):
        docs = store.all(kind)
        changed: dict[int, BaseModel] = {}
        for doc in docs:
            slots = _time_slots([doc]) if kind == "time" else state_place_slots({kind: [doc]})
            for slot in slots:
                n = room_number(slot.get())
                if n is not None and n in tiles:
                    slot.set(tiles[n])
                    done.players_moved.append(f"{slot.where}, room {n}, is {tiles[n]}")
                    changed[id(doc)] = doc
        if changed:
            store.save(kind, list(changed.values()))


_RANDOM = re.compile(r"%random\.(\d+)%")
_ROOM_COMMAND = re.compile(r"^\s*(?:[mow]?(?:goto|teleport|at)\b|%(?:teleport|at)%)", re.IGNORECASE)
_SET_RANDOM = re.compile(r"^\s*(?:set|eval)\s+(\w+)\s+%random\.(\d+)%\s*$", re.IGNORECASE)


def _random_rooms(triggers: Iterable[TriggerPrototypeFile], first: int, of: str) -> Iterator[str]:
    """A room command's %random.N%, or a variable's set to one that a room command uses, N reaching first."""
    for t in triggers:
        lines = t.script.split("\n")
        commands = [line for line in lines if _ROOM_COMMAND.match(line)]
        for n, line in enumerate(lines, 1):
            found: list[str] = []
            if (m := _SET_RANDOM.match(line)) and int(m.group(2)) >= first:
                if any(f"%{m.group(1)}%" in c for c in commands):
                    found.append(f"%random.{m.group(2)}%")
            elif _ROOM_COMMAND.match(line):
                found += [m.group(0) for m in _RANDOM.finditer(line) if int(m.group(1)) >= first]
            for what in found:
                yield (f"trigger {t.number} ({t.name}), line {n}: {what} can pick a room of {of} (from {first}), "
                       "which is gone")  # fmt: skip


def in_database[T](work: Path, database: Path, step: Callable[[GameWorld, WorldStore], T]) -> tuple[T, list[str]]:
    """step's, run in work on a world reading the new database (nothing loaded yet); and what the game logged as
    wrong meanwhile."""
    from dbat.migrate.pipeline import syserrs

    log = io.StringIO()
    engine = open_database(str(database))
    before = set_logfile(log)
    try:
        with contextlib.chdir(work):
            g = game_world_create()
            g.world_store = store = SqlWorld(engine)
            done = step(g, store)
    finally:
        set_logfile(before)
        engine.dispose()
    return done, syserrs(log.getvalue())


def no_save_rooms(store: WorldStore, members: set[int], of: str) -> None:
    """AreaFailed if a Save Room is among the rooms: what it keeps would be lost."""
    kept = sorted(d.room for d in cast("list[SavedRoomDocument]", store.all("saved_rooms")) if d.room in members)
    if kept:
        raise AreaFailed(f"rooms {', '.join(map(str, kept))} are Save Rooms in {of}: what they keep is lost")


def put_area(g: GameWorld, store: WorldStore, area: Area, rooms: dict[Coordinates, room_vnum], done: AreaMoved, *,
             zone: int, of: str, space_from: int | None = None) -> None:  # fmt: skip
    """The Area made of the rooms saved, the rooms deleted (their zones left with nothing too, but zone, the Area's)
    and everything that named one naming its tile; what it did, in done. of: what they were, for the report ("space");
    space_from: space's first room, when they're space's (the old test of being in space compares with it)."""
    members = {n.value for n in rooms.values()}
    tiles = _tiles(area, rooms)
    zones, emptied = _zones(store, zone, members, done)
    documents: dict[WorldKind, list[BaseModel]] = {kind: store.all(kind) for kind in NAMING if kind != "zones"}
    documents["zones"] = list(zones)
    done.rewritten, changed = rewrite(documents, tiles, set(), space_from=space_from)
    rewritten = {id(z) for z in changed.get("zones", [])}
    changed["zones"] = [z for z in zones if z.number in emptied or id(z) in rewritten]
    g.next_area = area.number + 1
    if not save_area(g, area):
        raise AreaFailed("the Area couldn't be saved")
    for kind, docs in changed.items():
        store.save(kind, docs)
    for n in done.zones_deleted:
        store.delete("zones", n)
    _move_players(store, tiles, done)
    first = space_from if space_from is not None else min(members)
    triggers = cast("list[TriggerPrototypeFile]", documents.get("triggers", []))
    done.random_rooms = list(_random_rooms(triggers, first, of))


def region_of(rule: RegionArea) -> Region:
    """The rule as convert_area has a region (its ways checked by the spec: apply_spec)."""
    members = frozenset(room_vnum(n) for n in range(rule.rooms.first, rule.rooms.last + 1))
    fixes = frozenset(
        (room_vnum(n), next(d for d in Direction if way.lower() in (d.label, d.abbr))) for n, way in rule.to_grid
    )
    return Region(rule.name, members, room_vnum(rule.start), Coordinates(*rule.at), rule.wrap, fixes)


def _stay_zone(store: WorldStore, area: Area, done: RegionMoved) -> None:
    for at, o in sorted(area.overrides.items()):
        for reset, _ in each_reset(o.resets):
            if not isinstance(reset, LoadMob):
                continue
            mob = cast("MobPrototypeFile | None", store.get("mobs", reset.mob.value))
            if mob is not None and "stay_zone" in mob.flags:
                done.stay_zone.append(f"mob {mob.number} ({mob.short_description}), reset at tile {at}")


def _region(g: GameWorld, store: WorldStore, rule: RegionArea) -> RegionMoved:
    done = RegionMoved(name=rule.name, zone=rule.zone)
    load_content(g, "triggers")
    load_zones(g)
    load_areas(g)
    assign_rooms(g)
    region = region_of(rule)
    members = {n.value for n in region.rooms if g.room(n) is not None}
    no_save_rooms(store, members, rule.name)
    try:
        rooms = place(g, region)
        if wrong := disagreements(g, region, rooms):
            raise AreaFailed(f"{len(wrong)} exits disagree with the layout: {'; '.join(wrong[:5])}")
        if g.zone(zone_vnum(rule.zone)) is None:
            raise AreaFailed(f"there is no zone {rule.zone}")
        area = make_area(g, region, rooms, g.next_area, zone_vnum(rule.zone))
    except ConvertFailed as e:
        raise AreaFailed(str(e)) from None
    if wrong := check(read_back(g, area), g, region, rooms):
        raise AreaFailed(f"{len(wrong)} tiles wouldn't be as their rooms are: {'; '.join(wrong[:5])}")
    area_shown(area, rooms, done)
    done.exits_in = exits_in(g, region.rooms)
    done.triggers = sum(len(o.triggers) for o in area.overrides.values())
    done.fixed = [f"room {n.value}'s exit {way.label}" for n, way in sorted(region.to_grid, key=lambda f: f[0].value)]
    _stay_zone(store, area, done)
    put_area(g, store, area, rooms, done, zone=rule.zone, of=rule.name)
    return done


def move_region(work: Path, database: Path, rule: RegionArea) -> RegionMoved:
    """The region of the old data in work made an Area in its new database, as the module says; AreaFailed (nothing
    of it written) if it can't be."""
    done, log = in_database(work, database, lambda g, store: _region(g, store, rule))
    done.log += log
    return done

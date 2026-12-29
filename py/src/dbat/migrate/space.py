"""The migration's space (the spec's SpaceArea): the rooms the old map places (surface.map) made one Area of the spec's
zone, by dbat.convert_space, checked tile by tile against its rooms; then the rooms deleted, and everything that
named one names its tile.

- **The Area:** a Box of plain space, plain Rounds for the planets, stars and nebulae, and overrides for the rest:
  every exit out of space, reset, extra description and NOMOB tile as its room had it (convert_space's make_area and
  check). A tile that isn't as its room was, where it must be, stops the migration.
- **What named a room** (dbat/migrate/rewrite.py): the exits into space, the zones' orbits and warp points, the
  landing sites, a Structure's or Vehicle's standing, the scripts (a route's `set route1s1 35780`, and the old test
  of being in space, `%actor.room.vnum% >= 20000`, now the SPACE flag's), and the players' places, buoys and the
  shadow dragons'. What can hold a room's number only (an object's values: the ships' hatches) is left, and listed.
- **A script's `%random.N%`** where it names a room (`mgoto %random.20000%`, or `eval dest %random.20000%` and then
  `mgoto %dest%`) and N reaches space's first room can pick a room that's gone: listed.
- **The zones:** each that held space's rooms, the Area's own but, is deleted if it's then left with no rooms and
  owns nothing (no mob, object, trigger, shop or guild numbered in it, no zone or Area in it); else kept.
- **A Save Room in space** would lose what it keeps: it stops the migration.

What it made, and what became of each, is in the report."""

from __future__ import annotations

import contextlib
import io
import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import cast

from pydantic import BaseModel

from dbat.convert_space import MAP_FILE, ConvertFailed, check, make_area, read_back, read_map, reshaped
from dbat.database.engine import open_database
from dbat.database.world import SqlWorld
from dbat.entities.areas import Area, Coordinates
from dbat.entities.game_world import game_world_create
from dbat.entities.location import GridKind, GridRef
from dbat.migrate.rewrite import NAMING, Rewritten, rewrite
from dbat.migrate.rules import PlaceSlot, SpaceArea, room_number, state_place_slots
from dbat.storage import files
from dbat.storage.content_json import TriggerPrototypeFile
from dbat.storage.etc_json import TimeDocument
from dbat.storage.kept_json import SavedRoomDocument
from dbat.storage.world import load_areas, load_content, load_zones, save_area
from dbat.storage.world_json import AreaFile, ZoneFile
from dbat.storage.world_store import WorldKind, WorldStore
from dbat.structs import GameWorld
from dbat.util.log import set_logfile
from dbat.vnum import room_vnum, zone_vnum

__all__ = ["SpaceFailed", "SpaceMoved", "move_space"]


class SpaceFailed(Exception):
    """Why space couldn't be made an Area (nothing of it was written)."""


@dataclass
class SpaceMoved:
    """What the step did."""

    area: int = 0  # the Area's number
    tiles: int = 0
    shapes: int = 0
    overrides: int = 0
    exits_out: list[str] = field(default_factory=list[str])  # each tile's exit out of space, with both ends
    resets: list[str] = field(default_factory=list[str])  # each tile's resets, its room's
    reshaped: list[str] = field(default_factory=list[str])  # what the Rounds reshaped (convert_space.reshaped)
    rooms_deleted: int = 0
    zones_deleted: list[int] = field(default_factory=list[int])  # the zones that held them, left with nothing
    zones_kept: list[str] = field(default_factory=list[str])  # a zone that held space's rooms, kept: why
    rewritten: Rewritten = field(default_factory=Rewritten)  # what named a room, now a tile
    players_moved: list[str] = field(default_factory=list[str])  # a player's place or buoy, a shadow dragon's
    random_rooms: list[str] = field(default_factory=list[str])  # a script's %random.N% that can pick a room gone
    log: list[str] = field(default_factory=list[str])  # what the game logged as wrong meanwhile (SYSERR)


def _tiles(area: Area, rooms: dict[Coordinates, room_vnum]) -> dict[int, str]:
    grid = GridRef(GridKind.AREA, area.number)
    return {n.value: f"{grid}:{at}" for at, n in rooms.items()}


def _area_shown(area: Area, rooms: dict[Coordinates, room_vnum], done: SpaceMoved) -> None:
    done.area, done.tiles, done.shapes, done.overrides = area.number, len(rooms), len(area.shapes), len(area.overrides)
    for at, o in sorted(area.overrides.items()):
        for way, e in o.exits.items():
            if e is not None and e.to_room.grid is None:
                done.exits_out.append(f"tile {at} (room {rooms[at].value}) {way.name.lower()} to {e.to_room}")
        if o.resets:
            done.resets.append(f"tile {at} (room {rooms[at].value}): {len(o.resets)}")


def _rooms(rule: SpaceArea) -> dict[Coordinates, room_vnum]:
    """The rooms the old map places (in the data folder)."""
    try:
        return read_map(files.read(MAP_FILE), *rule.size)
    except OSError as e:
        raise SpaceFailed(f"{MAP_FILE} can't be read: {e.strerror}") from None
    except ConvertFailed as e:
        raise SpaceFailed(str(e)) from None


def _make(g: GameWorld, rule: SpaceArea, rooms: dict[Coordinates, room_vnum], done: SpaceMoved) -> Area:
    """The Area, checked tile by tile against its rooms."""
    load_content(g, "triggers")
    load_zones(g)
    load_areas(g)
    if g.zone(zone_vnum(rule.zone)) is None:
        raise SpaceFailed(f"there is no zone {rule.zone}")
    try:
        area = make_area(g, rooms, g.next_area, zone_vnum(rule.zone))
    except ConvertFailed as e:
        raise SpaceFailed(str(e)) from None
    again = read_back(g, area)
    wrong = check(again, g, rooms)
    if wrong:
        raise SpaceFailed(f"{len(wrong)} tiles wouldn't be as their rooms are: {'; '.join(wrong[:5])}")
    done.reshaped = reshaped(again, g, rooms)
    _area_shown(area, rooms, done)
    return area


_OWNING: tuple[WorldKind, ...] = ("mobs", "objects", "triggers", "shops", "guilds")


def _owns(store: WorldStore, zone: ZoneFile, zones: list[ZoneFile]) -> str | None:
    """What a zone with no rooms still owns, if anything."""
    if any(z.parent == zone.number for z in zones):
        return "a zone is in it"
    if any(a.zone == zone.number for a in cast("list[AreaFile]", store.all("areas"))):
        return "an Area is in it"
    if zone.lowest is None or zone.highest is None:
        return None
    lowest, highest = zone.lowest, zone.highest
    for kind in _OWNING:
        if any(lowest <= cast("int", getattr(d, "number")) <= highest for d in store.all(kind)):  # noqa: B009
            return f"{kind} are numbered in it"
    return None


def _zones(store: WorldStore, rule: SpaceArea, space: set[int], done: SpaceMoved) -> tuple[list[ZoneFile], set[int]]:
    """The zones, space's rooms taken out of them, but those then left to delete; the zones changed so."""
    zones = cast("list[ZoneFile]", store.all("zones"))
    emptied: list[ZoneFile] = []
    changed: set[int] = set()
    for z in zones:
        kept = [r for r in z.rooms if r.number not in space]
        if len(kept) != len(z.rooms):
            done.rooms_deleted += len(z.rooms) - len(kept)
            z.rooms = kept
            changed.add(z.number)
            if not kept and z.number != rule.zone:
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


def _move_players(store: WorldStore, tiles: dict[int, str], done: SpaceMoved) -> None:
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


def _random_rooms(triggers: Iterable[TriggerPrototypeFile], first: int) -> Iterator[str]:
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
                yield (f"trigger {t.number} ({t.name}), line {n}: {what} can pick a room of space (from {first}), "
                       "which is gone")  # fmt: skip


def _save_rooms(store: WorldStore, space: set[int]) -> list[int]:
    return sorted(d.room for d in cast("list[SavedRoomDocument]", store.all("saved_rooms")) if d.room in space)


def move_space(work: Path, database: Path, rule: SpaceArea) -> SpaceMoved:
    """Space of the old data in work made an Area in its new database, as the module says; SpaceFailed (nothing of it
    written) if it can't be."""
    from dbat.migrate.pipeline import syserrs

    done = SpaceMoved()
    log = io.StringIO()
    engine = open_database(str(database))
    before = set_logfile(log)
    try:
        with contextlib.chdir(work):
            g = game_world_create()
            g.world_store = store = SqlWorld(engine)
            rooms = _rooms(rule)
            space = {n.value for n in rooms.values()}
            if kept := _save_rooms(store, space):
                raise SpaceFailed(f"rooms {', '.join(map(str, kept))} are Save Rooms in space: what they keep is lost")
            area = _make(g, rule, rooms, done)
            tiles = _tiles(area, rooms)
            zones, emptied = _zones(store, rule, space, done)
            documents: dict[WorldKind, list[BaseModel]] = {kind: store.all(kind) for kind in NAMING if kind != "zones"}
            documents["zones"] = list(zones)
            done.rewritten, changed = rewrite(documents, tiles, set(), space_from=rule.first)
            rewritten = {id(z) for z in changed.get("zones", [])}
            changed["zones"] = [z for z in zones if z.number in emptied or id(z) in rewritten]
            g.next_area = area.number + 1
            if not save_area(g, area):
                raise SpaceFailed("the Area couldn't be saved")
            for kind, docs in changed.items():
                store.save(kind, docs)
            for n in done.zones_deleted:
                store.delete("zones", n)
            _move_players(store, tiles, done)
            done.random_rooms = list(
                _random_rooms(cast("list[TriggerPrototypeFile]", documents.get("triggers", [])), rule.first)
            )
    finally:
        set_logfile(before)
        engine.dispose()
    done.log += syserrs(log.getvalue())
    return done

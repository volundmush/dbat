"""The migration's space (the spec's SpaceArea): the rooms the old map places (surface.map) made one Area of the spec's
zone, by dbat.convert_space, checked tile by tile against its rooms; then the rooms deleted, and everything that
named one names its tile, by the steps every Area made of rooms takes (dbat/migrate/areas.py).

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
  holds no zone or Area; else kept.
- **A Save Room in space** would lose what it keeps: it stops the migration.

What it made, and what became of each, is in the report."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from dbat.convert_space import MAP_FILE, ConvertFailed, check, make_area, read_back, read_map, reshaped
from dbat.entities.areas import Area, Coordinates
from dbat.migrate.areas import AreaFailed, AreaMoved, area_shown, in_database, no_save_rooms, put_area
from dbat.migrate.rules import SpaceArea
from dbat.storage import files
from dbat.storage.world import load_areas, load_content, load_zones
from dbat.storage.world_store import WorldStore
from dbat.structs import GameWorld
from dbat.vnum import room_vnum, zone_vnum

__all__ = ["SpaceFailed", "SpaceMoved", "move_space"]

SpaceFailed = AreaFailed  # why space couldn't be made an Area (nothing of it was written)


@dataclass
class SpaceMoved(AreaMoved):
    """What the step did."""

    reshaped: list[str] = field(default_factory=list[str])  # what the Rounds reshaped (convert_space.reshaped)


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
    area_shown(area, rooms, done)
    return area


def _space(g: GameWorld, store: WorldStore, rule: SpaceArea) -> SpaceMoved:
    done = SpaceMoved()
    rooms = _rooms(rule)
    no_save_rooms(store, {n.value for n in rooms.values()}, "space")
    area = _make(g, rule, rooms, done)
    put_area(g, store, area, rooms, done, zone=rule.zone, of="space", space_from=rule.first)
    return done


def move_space(work: Path, database: Path, rule: SpaceArea) -> SpaceMoved:
    """Space of the old data in work made an Area in its new database, as the module says; SpaceFailed (nothing of it
    written) if it can't be."""
    done, log = in_database(work, database, lambda g, store: _space(g, store, rule))
    done.log += log
    return done

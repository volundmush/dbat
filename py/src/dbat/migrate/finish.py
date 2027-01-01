"""The migration's last steps, on the new database once every room that becomes a tile has (dbat/migrate/pipeline.py):

- **The search's marks:** BFS_MARK, which the C++'s search left on the rooms it went through and OLC then saved, is
  taken off every room, before the world goes in (clear_marks): the search keeps no mark now.
- **Empty zones** (no rooms, no Areas, no zone in them: mobs, objects and the rest belong to no zone) are deleted, a
  zone whose last zone in it is deleted too. A player whose OLC zone (the one they were given to build) is deleted has
  none now: they're counted.
- **The resets** (Andrew's watch: they moved from the zones to the rooms, and the zones still have to run them): every
  room's of the old world must be where its room is now, a room or the tile made of it, as many as it had, and in a
  zone with the lifespan and reset mode its zone had (a merged region's zones had the same). One that isn't stops the
  migration, listed; but for the rooms deleted on purpose (the spec's, and the pods' and capsule houses', whose
  resets their prototypes have), and the rooms the zone layout put in a zone of another timing (dbat/migrate/zones.py
  lists them: the layout said so)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Set
from dataclasses import dataclass, field
from pathlib import Path
from typing import cast

from pydantic import BaseModel

from dbat.database.engine import open_database
from dbat.database.world import SqlWorld
from dbat.storage.world_json import AreaFile, ZoneFile
from dbat.storage.world_store import WorldKind

__all__ = ["Finished", "Interval", "clear_marks", "finish", "resets_of"]

_MARK = "bfs_mark"

type Interval = tuple[int, int, int]  # (resets, lifespan, reset mode)


@dataclass
class Finished:
    """What the last steps did."""

    zones_deleted: list[str] = field(default_factory=list[str])  # each empty zone deleted, with its builders
    olc_zones_cleared: int = 0  # players whose OLC zone was one of those
    resets_checked: int = 0  # rooms with resets, each found as it was
    resets_wrong: list[str] = field(default_factory=list[str])  # each stops the migration

    def __bool__(self) -> bool:
        return not self.resets_wrong


def clear_marks(documents: Mapping[WorldKind, list[BaseModel]]) -> int:
    """BFS_MARK taken off every room of the world's documents; how many had it."""
    cleared = 0
    for zone in cast("list[ZoneFile]", documents.get("zones", [])):
        for room in zone.rooms:
            if _MARK in room.flags:
                room.flags = [f for f in room.flags if f != _MARK]
                cleared += 1
    return cleared


def resets_of(zones: Iterable[ZoneFile]) -> dict[int, Interval]:
    """Each room with resets: how many, and its zone's lifespan and reset mode."""
    return {r.number: (len(r.resets), z.lifespan, z.reset_mode) for z in zones for r in z.rooms if r.resets}


def _resets_now(zones: list[ZoneFile], areas: list[AreaFile]) -> dict[int, tuple[str, Interval]]:
    """Each room's resets as the new world has them, by the old room: where they are, and as resets_of has them."""
    now = {n: (f"room {n}", interval) for n, interval in resets_of(zones).items()}
    by_number = {z.number: z for z in zones}
    for area in areas:
        zone = by_number.get(area.zone) if area.zone is not None else None
        for o in area.overrides:
            at = f"{o.at[0]}:{o.at[1]}:{o.at[2]}"
            if o.resets and (room := area.old_rooms.get(at)) is not None:
                lifespan, mode = (zone.lifespan, zone.reset_mode) if zone is not None else (0, 0)
                now[room] = (f"Area {area.number}'s tile {at}", (len(o.resets), lifespan, mode))
    return now


def _check_resets(before: Mapping[int, Interval], now: Mapping[int, tuple[str, Interval]], gone: Set[int],
                  done: Finished, retimed: Set[int] = frozenset()) -> None:  # fmt: skip
    for room, (resets, lifespan, mode) in sorted(before.items()):
        if room in gone:
            continue
        if room not in now:
            done.resets_wrong.append(f"room {room}'s {resets} resets are nowhere now")
            continue
        where, (resets_now, lifespan_now, mode_now) = now[room]
        if resets_now != resets:
            done.resets_wrong.append(f"room {room} had {resets} resets: {where} has {resets_now}")
        elif (lifespan_now, mode_now) != (lifespan, mode) and room not in retimed:
            done.resets_wrong.append(
                f"room {room}'s resets ran every {lifespan} minutes, reset mode {mode}: {where}'s run every "
                f"{lifespan_now}, reset mode {mode_now}"
            )
        else:
            done.resets_checked += 1


def _empty(zones: list[ZoneFile], areas: list[AreaFile]) -> list[ZoneFile]:
    """The zones with nothing in them, a zone left with nothing as those in it go."""
    held = {a.zone for a in areas}
    left = list(zones)
    gone: list[ZoneFile] = []
    while True:
        parents = {z.parent for z in left}
        empty = [z for z in left if not z.rooms and z.number not in held and z.number not in parents]
        if not empty:
            return gone
        gone += empty
        left = [z for z in left if z not in empty]


def finish(database: Path, before: Mapping[int, Interval], gone: Set[int], retimed: Set[int] = frozenset()
           ) -> Finished:  # fmt: skip
    """The last steps, as the module says, in the new database; before: the old world's resets (resets_of); gone: the
    rooms deleted on purpose; retimed: the rooms the zone layout put in a zone of another timing."""
    done = Finished()
    store = SqlWorld(open_database(str(database)))
    try:
        zones = cast("list[ZoneFile]", store.all("zones"))
        areas = cast("list[AreaFile]", store.all("areas"))
        empty = _empty(zones, areas)
        numbers = {z.number for z in empty}
        for z in empty:
            store.delete("zones", z.number)
            builders = " ".join(z.builders.split())
            done.zones_deleted.append(f"#{z.number} {z.name}" + (f" (builders: {builders})" if builders else ""))
        changed: list[BaseModel] = []
        for player in store.all("characters"):
            if getattr(player, "olc_zone", None) in numbers:
                setattr(player, "olc_zone", None)  # noqa: B010
                changed.append(player)
        if changed:
            store.save("characters", changed)
        done.olc_zones_cleared = len(changed)
        kept = [z for z in zones if z.number not in numbers]
        _check_resets(before, _resets_now(kept, areas), gone, done, retimed)
    finally:
        store.close()
    return done

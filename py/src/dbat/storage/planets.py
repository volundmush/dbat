"""The old world's planets made zones, as the world is imported (dbat.import_world): the planet room flags (EARTH and
the rest, and Zenith's numbers, dbat/legacy/planets.py) become a zone for each planet, and the zones they were in its
children. A room is never a planet itself, so:

- a zone most of whose rooms are on one planet is put in that planet's zone (the rest of its rooms are on it too);
- the rooms on another planet, or on one in a zone that is on none, go to a new zone of their own in that planet's,
  with their old zone's settings (its name with the planet's after it, its builders, its resets' timing and flags);
- an Area takes its own flag's planet the same way; a Shape's or tile's flag that says another planet is dropped, and
  so is a Structure's or Vehicle's prototype's, which is on the planet of where it stands.

Every planet flag is then gone. A world with none (one imported before) is left as it is, so it can be run again."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from typing import cast

from pydantic import BaseModel

from dbat.consts import RoomFlag
from dbat.legacy.planets import LEGACY_PLANETS, PLANET_FLAGS, legacy_planet_key
from dbat.storage.world_json import AreaFile, RoomFile, StructurePrototypeFile, ZoneFile
from dbat.storage.world_store import WorldKind

__all__ = ["PlanetsMade", "planets_from_flags"]

_FLAG_NAMES = {flag.name.lower(): key for flag, key in PLANET_FLAGS.items() if flag.name is not None}
_PLANETS = {p.key: p for p in LEGACY_PLANETS}


@dataclass
class PlanetsMade:
    """What planets_from_flags() did, in numbers."""

    planets: list[str] = field(default_factory=lambda: [])  # the keys of the planet zones it made
    zones_on_planets: int = 0  # zones put in a planet's
    zones_split: int = 0  # new zones for the rooms on another planet than theirs
    rooms_moved: int = 0  # the rooms in those
    rooms_gained: int = 0  # rooms on no planet, now on their zone's
    flags_dropped: int = 0  # a Shape's, tile's or prototype's planet flag that said another planet

    def __bool__(self) -> bool:
        return bool(self.planets or self.zones_on_planets or self.zones_split or self.flags_dropped)

    def text(self) -> str:
        return (
            f"{len(self.planets)} planets made ({', '.join(self.planets) or 'none'}), "
            f"{self.zones_on_planets} zones put on them, {self.zones_split} zones made for {self.rooms_moved} rooms "
            "on another planet than their zone's, "
            f"{self.rooms_gained} rooms on no planet now on their zone's, {self.flags_dropped} flags dropped"
        )


def _key(flags: Iterable[str] | None, number: int | None) -> str | None:
    """The planet flags (by name) or number say, as legacy_planet_key() reads them."""
    names = set(flags or ())
    found = RoomFlag(0)
    for flag in PLANET_FLAGS:
        if flag.name is not None and flag.name.lower() in names:
            found |= flag
    return legacy_planet_key(found, number)


def _without(flags: list[str] | None) -> list[str] | None:
    return None if flags is None else [f for f in flags if f not in _FLAG_NAMES]


class _Zones:
    """The zones as they are being changed, and the numbers new ones take."""

    def __init__(self, zones: list[ZoneFile]) -> None:
        self.zones = zones
        self.planet_zone = {z.planet: z for z in zones if z.planet is not None}
        self.split: dict[tuple[int, str], ZoneFile] = {}
        self._next = max((z.number for z in zones), default=-1) + 1
        self.made = PlanetsMade()

    def _new(self, **settings: object) -> ZoneFile:
        zone = ZoneFile.model_validate({"format": 1, "number": self._next, "builders": "", **settings})
        self._next += 1
        self.zones.append(zone)
        return zone

    def planet(self, key: str) -> ZoneFile:
        if key not in self.planet_zone:
            p = _PLANETS[key]
            self.planet_zone[key] = self._new(
                name=p.title, lifespan=30, reset_mode=0, planet=key, planet_name=p.name, gravity=p.gravity
            )
            self.made.planets.append(key)
        return self.planet_zone[key]

    def split_of(self, zone: ZoneFile, key: str) -> ZoneFile:
        """The zone for zone's rooms on planet key, made the first time."""
        if (zone.number, key) not in self.split:
            parent = self.planet(key)
            self.split[zone.number, key] = self._new(
                name=f"{zone.name} ({parent.name})",
                builders=zone.builders,
                lifespan=zone.lifespan,
                reset_mode=zone.reset_mode,
                flags=list(zone.flags),
                min_level=zone.min_level,
                max_level=zone.max_level,
                parent=parent.number,
            )
            self.made.zones_split += 1
        return self.split[zone.number, key]

    def on(self, zone: ZoneFile) -> str | None:
        """The planet zone is on, through its parents (loop-safe)."""
        seen: set[int] = set()
        by_number = {z.number: z for z in self.zones}
        at: ZoneFile | None = zone
        while at is not None and at.number not in seen:
            if at.planet is not None:
                return at.planet
            seen.add(at.number)
            at = by_number.get(at.parent) if at.parent is not None else None
        return None


def _majority(keys: list[str | None]) -> str | None:
    """The planet more than half of keys are on, or None."""
    counts = Counter(k for k in keys if k is not None)
    if not counts:
        return None
    key, n = counts.most_common(1)[0]
    return key if n * 2 > len(keys) else None


def planets_from_flags(documents: dict[WorldKind, list[BaseModel]]) -> PlanetsMade:
    """The world's documents changed in place: their planet flags made planet zones, as the module says."""
    zones = _Zones(cast("list[ZoneFile]", documents.get("zones", [])))
    for zone in list(zones.zones):
        keys = [_key(room.flags, room.number) for room in zone.rooms]
        if not any(keys):
            continue
        majority = _majority(keys) if zone.parent is None else None
        if majority is not None:
            zone.parent = zones.planet(majority).number
            zones.made.zones_on_planets += 1
        on = zones.on(zone)
        kept: list[RoomFile] = []
        for room, key in zip(zone.rooms, keys, strict=True):
            room.flags = _without(room.flags) or []
            if key is None or key == on:
                kept.append(room)
                zones.made.rooms_gained += int(key is None and on is not None)
            else:
                zones.split_of(zone, key).rooms.append(room)
                zones.made.rooms_moved += 1
        zone.rooms = kept
    for area in cast("list[AreaFile]", documents.get("areas", [])):
        key = _key(area.flags, None)
        zone = next((z for z in zones.zones if z.number == area.zone), None)
        on = zones.on(zone) if zone is not None else None
        if key is not None and key != on:
            area.zone = (zones.split_of(zone, key) if zone is not None else zones.planet(key)).number
            on = key
        area.flags = _without(area.flags) or []
        for part in (*area.shapes, *area.overrides):
            if _key(part.flags, None) not in (None, on):
                zones.made.flags_dropped += 1
            part.flags = _without(part.flags)
    for kind in ("structure_prototypes", "vehicle_prototypes"):
        for proto in cast("list[StructurePrototypeFile]", documents.get(kind, [])):
            zones.made.flags_dropped += sum(1 for f in _flagged(proto) if f in _FLAG_NAMES)
            proto.flags = _without(proto.flags) or []
            for part in (*proto.shapes, *proto.overrides):
                part.flags = _without(part.flags)
    zones.zones.sort(key=lambda z: z.number)
    return zones.made


def _flagged(proto: StructurePrototypeFile) -> Iterator[str]:
    yield from proto.flags
    for part in (*proto.shapes, *proto.overrides):
        yield from part.flags or ()

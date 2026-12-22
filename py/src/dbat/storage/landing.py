"""The old game's landing made data, as the world is imported (dbat.import_world), after its planets are zones
(storage/planets.py): the tables the code held (dbat/legacy/landing.py) become landing sites, and settings of the
planets' zones.

- Each planet's places become sites in their menus' order, numbered from 1: a place flyers and ships both land at, by
  the same name and room, is one site for both; one that differs (Satan City, Shadow Forest) is a site for flyers and
  another for ships, and one only ships know (Kemabra Wastes) is for ships alone (Andrew, 2026-12-22). A ship's random
  spread about the place is gone: it lands there.
- A ship's landing pads are sites of their own, for ships, named "Pad <code>", landed on by their code.
- A planet's zone is given its orbit, its warp point and the one place flyers fly off it from, where it had them; and
  the planets the shadow dragons scattered over may have them still.

A site whose room isn't there is left out (a room that names nothing is dropped, Andrew 2026-12-21), and so is a
setting naming one. A site on another planet than its table's (where its room is now) is counted, to be moved. A
world with landing sites or an orbit already (one imported before) is left as it is, so it can be run again."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from typing import cast

from pydantic import BaseModel

from dbat.legacy.landing import FLYER_SITES, LAUNCH_FROM, ORBITS, PADS, SCATTER, SHIP_SITES, WARP_POINTS
from dbat.storage.world_json import LandingSiteFile, ZoneFile
from dbat.storage.world_store import WorldKind

__all__ = ["LandingMade", "landing_from_tables"]


@dataclass
class LandingMade:
    """What landing_from_tables() did, in numbers."""

    sites: int = 0  # the landing sites made
    pads: int = 0  # of them, ships' landing pads
    planets: int = 0  # planets given an orbit
    missing: int = 0  # sites, and settings, left out: their room isn't there
    elsewhere: int = 0  # sites made whose room is on another planet than their table's (or on none)

    def __bool__(self) -> bool:
        return bool(self.sites or self.planets or self.missing)

    def text(self) -> str:
        return (
            f"{self.sites} landing sites made ({self.pads} of them pads), {self.planets} planets given their orbit, "
            f"{self.missing} left out for a room that isn't there, {self.elsewhere} sites on another planet than "
            "the old tables said (where their rooms are now: move them, or their rooms)"
        )


def _places(key: str) -> Iterator[tuple[str, int, bool, bool, str | None]]:
    """A planet's sites from the tables: (name, room, for flyers, for ships, pad's code)."""
    ships = {name.lower(): (name, room) for name, room in SHIP_SITES.get(key, ())}
    flown = {name.lower() for name, _ in FLYER_SITES.get(key, ())}
    for name, room in FLYER_SITES.get(key, ()):
        theirs = ships.get(name.lower())
        if theirs is not None and theirs[1] == room:
            yield name, room, True, True, None
        else:
            yield name, room, True, False, None
            if theirs is not None:
                yield theirs[0], theirs[1], False, True, None
    for name, room in SHIP_SITES.get(key, ()):
        if name.lower() not in flown:
            yield name, room, False, True, None
    for code, room in PADS.get(key, ()):
        yield f"Pad {code}", room, False, True, code


def landing_from_tables(documents: dict[WorldKind, list[BaseModel]]) -> LandingMade:
    """The world's documents given their landing sites and planets' settings, as the module says (in place)."""
    made = LandingMade()
    zones = cast("list[ZoneFile]", documents.get("zones", []))
    if documents.get("landing_sites") or any(z.orbit is not None for z in zones):
        return made
    by_number = {z.number: z for z in zones}
    room_zone = {room.number: zone.number for zone in zones for room in zone.rooms}

    def planet_of(room: int) -> str | None:
        at: ZoneFile | None = by_number.get(room_zone[room])
        seen: set[int] = set()
        while at is not None and at.number not in seen:
            if at.planet is not None:
                return at.planet
            seen.add(at.number)
            at = by_number.get(at.parent) if at.parent is not None else None
        return None

    def there(room: int | None) -> int | None:
        if room is not None and room not in room_zone:
            made.missing += 1
            return None
        return room

    sites: list[BaseModel] = []
    for key in ORBITS:
        for name, room, flyers, ships, pad in _places(key):
            if there(room) is None:
                continue
            made.sites += 1
            made.pads += int(pad is not None)
            made.elsewhere += int(planet_of(room) != key)
            sites.append(LandingSiteFile(format=1, number=len(sites) + 1, name=name, at=room, flyers=flyers,
                                         ships=ships, pad=pad))  # fmt: skip
    for zone in zones:
        key = zone.planet
        if key is None:
            continue
        zone.orbit = there(ORBITS.get(key))
        zone.warp_point = there(WARP_POINTS.get(key))
        zone.launch_from = there(LAUNCH_FROM.get(key))
        if key in SCATTER:
            zone.dragon_balls = True
        made.planets += int(zone.orbit is not None)
    documents["landing_sites"] = sites
    return made

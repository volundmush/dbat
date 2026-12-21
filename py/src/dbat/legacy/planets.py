"""The planets as the old world kept them: a room flag for each (EARTH and the rest), and Zenith, which had none, by
its rooms' numbers. The game now has planets as zones (Zone.planet, by key): the world's import makes them from these
(storage/planets.py), and a script's roomflag(earth) still asks whether a room is on Earth."""

from __future__ import annotations

from typing import NamedTuple

from dbat.consts import RoomFlag
from dbat.vnum import vnum_range

__all__ = ["LEGACY_PLANETS", "PLANET_FLAGS", "ZENITH_ROOMS", "LegacyPlanet", "legacy_planet_key"]


class LegacyPlanet(NamedTuple):
    key: str
    title: str  # the zone's name
    name: str  # as players see it
    flag: RoomFlag | None  # None for Zenith
    gravity: int | None  # what its rooms all had (Vegeta's 10, the load rule gravity_by_flags)


# in the order their zones are made
LEGACY_PLANETS: tuple[LegacyPlanet, ...] = (
    LegacyPlanet("earth", "Earth", "@GEarth@n", RoomFlag.EARTH, None),
    LegacyPlanet("vegeta", "Vegeta", "@YVegeta@n", RoomFlag.VEGETA, 10),
    LegacyPlanet("frigid", "Frigid", "@CFrigid@n", RoomFlag.FRIGID, None),
    LegacyPlanet("konack", "Konack", "@MKonack@n", RoomFlag.KONACK, None),
    LegacyPlanet("namek", "Namek", "@gNamek@n", RoomFlag.NAMEK, None),
    LegacyPlanet("neo", "Neo Nirvana", "@WNeo Nirvana@n", RoomFlag.NEO, None),
    LegacyPlanet("aether", "Aether", "@mAether@n", RoomFlag.AETHER, None),
    LegacyPlanet("yardrat", "Yardrat", "@YYardrat@n", RoomFlag.YARDRAT, None),
    LegacyPlanet("kanassa", "Kanassa", "@cKanassa@n", RoomFlag.KANASSA, None),
    LegacyPlanet("arlia", "Arlia", "@mArlia@n", RoomFlag.ARLIA, None),
    LegacyPlanet("cerria", "Cerria", "@RCerria@n", RoomFlag.CERRIA, None),
    LegacyPlanet("zenith", "Zenith", "@CZenith@n", None, None),
)

PLANET_FLAGS: dict[RoomFlag, str] = {p.flag: p.key for p in LEGACY_PLANETS if p.flag is not None}

# Location.on_zenith()'s numbers
ZENITH_ROOMS = (vnum_range(3400, 3599), vnum_range(62900, 62999), vnum_range(19600, 19600))


def legacy_planet_key(flags: RoomFlag, number: int | None) -> str | None:
    """The planet a room (or a tile, with no number) of the old world was on: its first planet flag's, in
    LEGACY_PLANETS' order, else Zenith by its number; None for none."""
    for planet in LEGACY_PLANETS:
        if planet.flag is not None and planet.flag in flags:
            return planet.key
    if number is not None and any(number in r for r in ZENITH_ROOMS):
        return "zenith"
    return None

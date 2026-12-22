"""Landing, launching and warping by the world's data (the migration's M4). A planet is a zone marked as one
(Zone.planet), with the space above it (Zone.orbit), where shipwarp takes a ship to it (Zone.warp_point) and the one
place flyers may fly off it from, if there is one (Zone.launch_from). Its landing sites (g.landing_sites) are those
whose place is on it, in number order. The commands (`land`, `fly space`, `pilot land`, `pilot launch`, `shipwarp`)
ask here."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dbat.entities.landing import LandingSite
    from dbat.entities.location import Location
    from dbat.entities.zone import Zone
    from dbat.structs import GameWorld

__all__ = ["landing_menu", "orbited", "pad_on", "planet_of", "planets", "site_at", "site_named", "sites_on"]


def planets(g: GameWorld) -> list[Zone]:
    """The world's planets, in zone number order."""
    return [z for z in g.zones.all() if z.planet is not None]


def planet_of(where: Location) -> Zone | None:
    """The planet the place is on (its zone's planet_zone()), or None."""
    zone = where.zone
    return zone.planet_zone() if zone is not None else None


def orbited(where: Location) -> Zone | None:
    """The planet whose orbit the place is, or None: where landing is from."""
    if not where:
        return None
    return next((p for p in planets(where.world) if p.orbit and p.orbit == where), None)


def sites_on(planet: Zone, *, ships: bool) -> list[LandingSite]:
    """The planet's sites landed at by name, by ships (`pilot land <name>`) or flyers (`land <name>`): pads aren't."""
    return [
        s
        for s in planet.world.landing_sites.values()
        if s.pad is None and (s.ships if ships else s.flyers) and s.planet == planet.planet
    ]


def site_named(sites: list[LandingSite], name: str) -> LandingSite | None:
    """The site of that name (any case), or None."""
    return next((s for s in sites if s.name.lower() == name.lower()), None)


def pad_on(planet: Zone, code: str) -> LandingSite | None:
    """The planet's landing pad with that code, or None."""
    return next(
        (
            s
            for s in planet.world.landing_sites.values()
            if s.pad is not None and s.pad.lower() == code.lower() and s.ships and s.planet == planet.planet
        ),
        None,
    )


def site_at(g: GameWorld, where: Location) -> LandingSite | None:
    """The first landing site at the place, or None."""
    return next((s for s in g.landing_sites.values() if s.at == where), None)


def landing_menu(planet: Zone, sites: list[LandingSite]) -> str:
    """What is shown above a planet: its name, then its sites' names."""
    name = planet.planet_name or (planet.planet or "").capitalize()
    lines: list[str] = []
    for i, site in enumerate(sites):
        word = site.name + ("." if i == len(sites) - 1 else ",")
        if lines and len(lines[-1]) + 1 + len(word) <= 64:
            lines[-1] += " " + word
        else:
            lines.append(word)
    body = "\n".join(lines) if lines else "Nowhere."
    return (
        f"@D------------------[ {name}@D ]------------------@c\n"
        f"{body}\n"
        "@D---------------------------------------------@n\n"
    )

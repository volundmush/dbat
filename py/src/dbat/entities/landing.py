"""Where flyers and ships land on a planet (the migration's M4): a landing site is a place, a room or a tile, with the
name it is landed at by (`land Nexus City`, `pilot land Nexus City`), whether flyers, ships or both may land there, and,
for a ship's landing pad, the code it is landed on by instead (`pilot land 1`: a pad isn't listed by name).

A site is on the planet its place is on: a planet's sites are those in it, in number order, the first of those for
flyers or ships the one they come down at when the place named is unknown. The planet's zone says where its sky is
(Zone.orbit), the place the sites are landed on from."""

from __future__ import annotations

from dataclasses import dataclass

from dbat.entities.location import Location

__all__ = ["LandingSite"]


@dataclass(slots=True, eq=False)
class LandingSite:
    number: int
    name: str
    at: Location
    flyers: bool = True
    ships: bool = True
    pad: str | None = None  # a ship's landing pad's code, if it is one

    @property
    def planet(self) -> str | None:
        """The key of the planet it is on (its place's), or None."""
        return self.at.planet

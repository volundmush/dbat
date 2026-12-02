"""The ways out of a room."""

from __future__ import annotations

from typing import TYPE_CHECKING, Self

from dbat.game_enum import GameEnum
from dbat.name_table import name_table

if TYPE_CHECKING:
    from dbat.structs import GameWorld

__all__ = ["Direction"]


class Direction(GameEnum):
    """A way out of a room. A member is `NAME = id, label, abbreviation`."""

    abbr: str

    def __init__(self, id: int, label: str, abbr: str) -> None:
        self.abbr = abbr

    NORTH = 0, "north", "n"
    EAST = 1, "east", "e"
    SOUTH = 2, "south", "s"
    WEST = 3, "west", "w"
    UP = 4, "up", "u"
    DOWN = 5, "down", "d"
    NORTHWEST = 6, "northwest", "nw"
    NORTHEAST = 7, "northeast", "ne"
    SOUTHEAST = 8, "southeast", "se"
    SOUTHWEST = 9, "southwest", "sw"
    INSIDE = 10, "inside", "in"
    OUTSIDE = 11, "outside", "out"

    def reverse(self) -> Direction:
        """The way back."""
        return _REVERSE[self]

    @classmethod
    def find(cls, word: str, *, abbreviations: bool = True) -> Self | None:
        """The first direction whose name starts with word; else, unless told not to, whose abbreviation does."""
        found = super().find(word)
        if found is None and abbreviations:
            from dbat.util.stringutils import search_block

            at = search_block(word, name_table([d.abbr for d in cls]).names, False)
            found = list(cls)[at] if at >= 0 else None
        return found

    @classmethod
    def random(cls, g: GameWorld) -> Direction:
        from dbat.util.rng import rand_number

        return _ALL[rand_number(g, 0, len(_ALL) - 1)]


_ALL = tuple(Direction)
_PAIRS = (
    (Direction.NORTH, Direction.SOUTH),
    (Direction.EAST, Direction.WEST),
    (Direction.UP, Direction.DOWN),
    (Direction.NORTHWEST, Direction.SOUTHEAST),
    (Direction.NORTHEAST, Direction.SOUTHWEST),
    (Direction.INSIDE, Direction.OUTSIDE),
)
_REVERSE = {a: b for a, b in _PAIRS} | {b: a for a, b in _PAIRS}

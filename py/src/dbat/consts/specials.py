"""The special procedures a tile may have (systems/spec_assign.py gives each its function)."""

from __future__ import annotations

from dbat.game_enum import GameEnum

__all__ = ["PlaceSpecial"]


class PlaceSpecial(GameEnum):
    """A tile's special procedure, named in its override, as a room's is assigned by its number. A member is
    `NAME = id, label`. The pet shop isn't one: its pets wait in the room numbered after it."""

    DUMP = 0, "Dump"
    AUCTION = 1, "Auction house"

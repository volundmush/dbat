"""How players' things were saved."""

from __future__ import annotations

from dbat.game_enum import GameEnum

__all__ = [
    "Rent",
]


class Rent(GameEnum):
    """How a player's things were saved, in their file's first line."""

    UNDEFINED = 0, "undefined"
    CRASH = 1, "crash"
    RENTED = 2, "rented"
    CRYO = 3, "cryo"
    FORCED = 4, "forced"
    TIMED_OUT = 5, "timed out"

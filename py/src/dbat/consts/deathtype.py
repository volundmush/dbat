"""What a death leaves."""

from __future__ import annotations

from dbat.game_enum import GameEnum

__all__ = ["DeathType"]


class DeathType(GameEnum):
    """What a death leaves of the body."""

    NORMAL = 0, "normal"
    HEAD = 1, "head"
    HALF = 2, "half"
    VAPOR = 3, "vapor"
    PULP = 4, "pulp"

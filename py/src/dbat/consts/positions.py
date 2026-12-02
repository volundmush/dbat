"""How a character is standing, or isn't."""

from __future__ import annotations

from dbat.game_enum import OrderedEnum

__all__ = ["Position"]


class Position(OrderedEnum):
    """A character's position, from the worst off. A member is `NAME = id, label`."""

    DEAD = 0, "Dead"
    MORTALLY_WOUNDED = 1, "Mortally wounded"
    INCAPACITATED = 2, "Incapacitated"
    STUNNED = 3, "Stunned"
    SLEEPING = 4, "Sleeping"
    RESTING = 5, "Resting"
    SITTING = 6, "Sitting"
    FIGHTING = 7, "Fighting"
    STANDING = 8, "Standing"

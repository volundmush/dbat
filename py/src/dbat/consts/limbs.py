"""A character's limbs."""

from __future__ import annotations

from dbat.game_enum import GameEnum

__all__ = ["Limb"]


class Limb(GameEnum):
    """A limb. A member is `NAME = id, label`."""

    RIGHT_ARM = 0, "right arm"
    LEFT_ARM = 1, "left arm"
    RIGHT_LEG = 2, "right leg"
    LEFT_LEG = 3, "left leg"

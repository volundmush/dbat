"""The sky and the sun."""

from __future__ import annotations

from dbat.game_enum import GameEnum

__all__ = [
    "Sky",
    "Sun",
]


class Sky(GameEnum):
    """The sky. A member is `NAME = id, label, look`: scripts have the label, and players see the look."""

    look: str

    def __init__(self, id: int, label: str, look: str) -> None:
        self.look = look

    CLOUDLESS = 0, "sunny", "cloudless"
    CLOUDY = 1, "cloudy", "cloudy"
    RAINING = 2, "rainy", "rainy"
    LIGHTNING = 3, "lightning", "lit by flashes of lightning"


class Sun(GameEnum):
    """The sun."""

    DARK = 0, "dark"
    RISE = 1, "rise"
    LIGHT = 2, "light"
    SET = 3, "set"

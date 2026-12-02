"""The kinds of ground."""

from __future__ import annotations

from dbat.game_enum import GameEnum

__all__ = ["Sector"]


class Sector(GameEnum):
    """What a room's ground is. A member is `NAME = id, label`."""

    INSIDE = 0, "Inside"
    CITY = 1, "City"
    FIELD = 2, "Plain"
    FOREST = 3, "Forest"
    HILLS = 4, "Hills"
    MOUNTAIN = 5, "Mountains"
    SHALLOWS = 6, "Shallows"
    WATER = 7, "Water (Fly)"
    FLYING = 8, "Sky"
    UNDERWATER = 9, "Underwater"
    SHOP = 10, "$Shop"
    IMPORTANT = 11, "#Important"
    DESERT = 12, "Desert"
    SPACE = 13, "Space"
    LAVA = 14, "Lava"

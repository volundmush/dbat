"""How big a character is, and what a thing is made for."""

from __future__ import annotations

from dbat.game_enum import OrderedEnum

__all__ = ["Size"]


class Size(OrderedEnum):
    """A size, from the smallest. A member is `NAME = id, label`. (A mob of no size, None, is its race's.)"""

    FINE = 0, "fine"
    DIMINUTIVE = 1, "diminutive"
    TINY = 2, "tiny"
    SMALL = 3, "small"
    MEDIUM = 4, "medium"
    LARGE = 5, "large"
    HUGE = 6, "huge"
    GARGANTUAN = 7, "gargantuan"
    COLOSSAL = 8, "colossal"

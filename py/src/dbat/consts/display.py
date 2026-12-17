"""The C++'s dbat/act.informative.hpp: the families are dbat.game_enum classes (PORT_HISTORY.md §8.11)."""

from __future__ import annotations

from typing import Final

from dbat.game_enum import GameEnum

__all__ = ["HIST_LENGTH", "MAX_PORTAL_TYPES", "ObjectDisplay"]


MAX_PORTAL_TYPES: Final = 6
HIST_LENGTH: Final = 100


class ObjectDisplay(GameEnum):
    """How an object is shown."""

    LONG = 0, "long"
    SHORT = 1, "short"
    ACTION = 2, "action"

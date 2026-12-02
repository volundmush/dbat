"""Fishing."""

from __future__ import annotations

from dbat.game_enum import GameEnum

__all__ = ["FishState"]


class FishState(GameEnum):
    """How far a fisher has got."""

    NONE = 0, "none"
    BITE = 1, "bite"
    HOOKED = 2, "hooked"
    REELING = 3, "reeling"

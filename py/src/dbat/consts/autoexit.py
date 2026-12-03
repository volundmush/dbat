"""How exits are shown."""

from __future__ import annotations

from dbat.game_enum import GameEnum

__all__ = [
    "ExitDisplay",
]


class ExitDisplay(GameEnum):
    """How exits are shown."""

    OFF = 0, "off"
    NORMAL = 1, "normal"
    NA = 2, "n/a"
    COMPLETE = 3, "complete"

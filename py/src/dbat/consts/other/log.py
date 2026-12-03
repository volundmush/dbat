"""How much of the log is seen."""

from __future__ import annotations

from dbat.game_enum import OrderedEnum

__all__ = [
    "LogLevel",
]


class LogLevel(OrderedEnum):
    """How much of the log an immortal sees, and how much of it a line is in."""

    OFF = 0, "off"
    BRIEF = 1, "brief"
    NORMAL = 2, "normal"
    COMPLETE = 3, "complete"

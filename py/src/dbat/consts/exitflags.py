"""The C++'s dbat/consts/exitflags.hpp: the flag families are dbat.flags.GameFlag classes (PORT_HISTORY.md §8.5)."""

from __future__ import annotations

from dbat.flags import GameFlag

__all__ = ["ExitFlag"]


class ExitFlag(GameFlag):
    """dbat/consts/exitflags.hpp"""

    ISDOOR = 0, "DOOR", "Exit is a door"
    CLOSED = 1, "CLOSED", "The door is closed"
    LOCKED = 2, "LOCKED", "The door is locked"
    PICKPROOF = 3, "PICKPROOF", "Lock can't be picked"
    SECRET = 4, "SECRET", "The door is hidden"

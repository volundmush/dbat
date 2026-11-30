"""First generated from dbat/consts/exitflags.hpp by tools/gen_py_consts.py, and maintained by hand since:
the flag families are dbat.flags.GameFlag classes (PYTHON_PORT.md §8.5)."""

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

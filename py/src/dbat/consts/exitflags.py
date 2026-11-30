"""Generated from dbat/consts/exitflags.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.flags import GameFlag
from dbat.name_table import name_table

__all__ = ["ExitFlag", "exit_bits"]

exit_bits: Final = name_table(
    (
        "DOOR",
        "CLOSED",
        "LOCKED",
        "PICKPROOF",
        "SECRET",
    )
)


class ExitFlag(GameFlag):
    """dbat/consts/exitflags.hpp"""

    ISDOOR = 0, "DOOR", "Exit is a door"
    CLOSED = 1, "CLOSED", "The door is closed"
    LOCKED = 2, "LOCKED", "The door is locked"
    PICKPROOF = 3, "PICKPROOF", "Lock can't be picked"
    SECRET = 4, "SECRET", "The door is hidden"

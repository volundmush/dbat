"""First generated from dbat/house.hpp by tools/gen_py_consts.py, and maintained by hand since:
the flag families are dbat.flags.GameFlag classes (PYTHON_PORT.md §8.5)."""

from __future__ import annotations

from typing import Final

from dbat.flags import GameFlag
from dbat.game_enum import GameEnum

__all__ = [
    "HOUSE_NUM_FLAGS",
    "MAX_GUESTS",
    "MAX_HOUSES",
    "HouseFlag",
    "HouseMode",
]

MAX_HOUSES: Final = 1000
MAX_GUESTS: Final = 10


HOUSE_NUM_FLAGS: Final = 7


class HouseFlag(GameFlag):
    """dbat/house.hpp"""

    NOGUESTS = 0, "!GUEST", "Owner cannot add guests"
    FREE = 1, "FREE", "House does not require payments"
    NOIMMS = 2, "!IMM", "Imms below level 999 cannot enter"
    IMPONLY = 3, "IMP_ONLY", "Imms below level 1000 cannot enter"
    RENTFREE = 4, "RENTFREE", "No rent is charged on items left here"
    SAVENORENT = 5, "SAVE_!RENT", "NORENT items are crashsaved too"
    NOSAVE = 6, "!SAVE", "Do not crash save this room - private only"


class HouseMode(GameEnum):
    """How a house is owned."""

    PRIVATE = 0, "private"
    GOD = 1, "god"
    CLAN = 2, "clan"
    UNOWNED = 3, "unowned"

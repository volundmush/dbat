"""Generated from dbat/house.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.flags import GameFlag
from dbat.name_table import name_table

__all__ = [
    "HOUSE_CLAN",
    "HOUSE_GOD",
    "HOUSE_NUM_FLAGS",
    "HOUSE_PRIVATE",
    "HOUSE_UNOWNED",
    "MAX_GUESTS",
    "MAX_HOUSES",
    "NUM_HOUSE_TYPES",
    "HouseFlag",
    "house_bits",
]

MAX_HOUSES: Final = 1000
MAX_GUESTS: Final = 10
HOUSE_PRIVATE: Final = 0
HOUSE_GOD: Final = 1
HOUSE_CLAN: Final = 2
HOUSE_UNOWNED: Final = 3
NUM_HOUSE_TYPES: Final = 4
house_bits: Final = name_table(
    (
        "!GUEST",
        "FREE",
        "!IMM",
        "IMP_ONLY",
        "RENTFREE",
        "SAVE_!RENT",
        "!SAVE",
    )
)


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

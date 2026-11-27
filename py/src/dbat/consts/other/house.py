"""Generated from dbat/house.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.flag_set import flag_family, flag_traits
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
    "house_bits",
    "house_flag",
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


class house_flag(flag_family):
    noguests = 0
    free = 1
    noimms = 2
    imponly = 3
    rentfree = 4
    savenorent = 5
    nosave = 6
    count_ = 7


HOUSE_NUM_FLAGS: Final = 7
flag_traits(house_flag, house_bits)

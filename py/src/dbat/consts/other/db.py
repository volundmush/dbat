"""Generated from dbat/db.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.flag_set import flag_family, flag_traits
from dbat.name_table import name_table

__all__ = [
    "DB_BOOT_GLD",
    "DB_BOOT_HLP",
    "DB_BOOT_MOB",
    "DB_BOOT_OBJ",
    "DB_BOOT_SHP",
    "DB_BOOT_TRG",
    "DB_BOOT_WLD",
    "DB_BOOT_ZON",
    "pindex_bits",
    "pindex_flag",
]

DB_BOOT_WLD: Final = 0
DB_BOOT_MOB: Final = 1
DB_BOOT_OBJ: Final = 2
DB_BOOT_ZON: Final = 3
DB_BOOT_SHP: Final = 4
DB_BOOT_HLP: Final = 5
DB_BOOT_TRG: Final = 6
DB_BOOT_GLD: Final = 7
pindex_bits: Final = name_table(
    (
        "DELETED",
        "NODELETE",
        "SELFDELETE",
        "NOWIZLIST",
    )
)


class pindex_flag(flag_family):
    deleted = 0
    nodelete = 1
    selfdelete = 2
    nowizlist = 3
    count_ = 4


flag_traits(pindex_flag, pindex_bits)

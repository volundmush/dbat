"""Generated from dbat/genolc.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.vnum import zone_vnum

__all__ = [
    "AEDIT_PERMISSION",
    "HEDIT_PERMISSION",
    "SL_ACT",
    "SL_CFG",
    "SL_GLD",
    "SL_HLP",
    "SL_MAX",
    "SL_MOB",
    "SL_OBJ",
    "SL_SHP",
    "SL_WLD",
    "SL_ZON",
    "STRING_TERMINATOR",
]

STRING_TERMINATOR: Final = 126
AEDIT_PERMISSION: Final = zone_vnum(999)
HEDIT_PERMISSION: Final = zone_vnum(888)
SL_MOB: Final = 0
SL_OBJ: Final = 1
SL_SHP: Final = 2
SL_WLD: Final = 3
SL_ZON: Final = 4
SL_CFG: Final = 5
SL_GLD: Final = 6
SL_MAX: Final = 6
SL_ACT: Final = 7
SL_HLP: Final = 8

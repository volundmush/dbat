"""Generated from dbat/consts/shopflags.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.flags import GameFlag
from dbat.name_table import name_table

__all__ = ["ShopFlag", "shop_bits"]

shop_bits: Final = name_table(
    (
        "WILL_FIGHT",
        "USES_BANK",
        "ALLOW_STEAL",
    )
)


class ShopFlag(GameFlag):
    """dbat/consts/shopflags.hpp"""

    START_FIGHT = 0, "WILL_FIGHT", ""
    BANK_MONEY = 1, "USES_BANK", ""
    ALLOW_STEAL = 2, "ALLOW_STEAL", ""

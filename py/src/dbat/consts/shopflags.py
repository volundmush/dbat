"""Generated from dbat/consts/shopflags.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.flag_set import flag_family, flag_traits
from dbat.name_table import name_table

__all__ = ["shop_bits", "shop_flag"]

shop_bits: Final = name_table(
    (
        "WILL_FIGHT",
        "USES_BANK",
        "ALLOW_STEAL",
    )
)


class shop_flag(flag_family):
    start_fight = 0
    bank_money = 1
    allow_steal = 2
    count_ = 3


flag_traits(shop_flag, shop_bits)

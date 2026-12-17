"""The C++'s dbat/consts/shopflags.hpp: the flag families are dbat.flags.GameFlag classes (PORT_HISTORY.md §8.5)."""

from __future__ import annotations

from dbat.flags import GameFlag

__all__ = ["ShopFlag"]


class ShopFlag(GameFlag):
    """dbat/consts/shopflags.hpp"""

    START_FIGHT = 0, "WILL_FIGHT", ""
    BANK_MONEY = 1, "USES_BANK", ""
    ALLOW_STEAL = 2, "ALLOW_STEAL", ""

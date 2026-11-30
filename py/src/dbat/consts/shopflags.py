"""First generated from dbat/consts/shopflags.hpp by tools/gen_py_consts.py, and maintained by hand since:
the flag families are dbat.flags.GameFlag classes (PYTHON_PORT.md §8.5)."""

from __future__ import annotations

from dbat.flags import GameFlag

__all__ = ["ShopFlag"]


class ShopFlag(GameFlag):
    """dbat/consts/shopflags.hpp"""

    START_FIGHT = 0, "WILL_FIGHT", ""
    BANK_MONEY = 1, "USES_BANK", ""
    ALLOW_STEAL = 2, "ALLOW_STEAL", ""

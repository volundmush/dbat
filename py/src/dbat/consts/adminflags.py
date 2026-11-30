"""First generated from dbat/consts/adminflags.hpp by tools/gen_py_consts.py, and maintained by hand since:
the flag families are dbat.flags.GameFlag classes (PYTHON_PORT.md §8.5)."""

from __future__ import annotations

from dbat.flags import GameFlag

__all__ = ["AdminFlag"]


class AdminFlag(GameFlag):
    """dbat/consts/adminflags.hpp"""

    TELLALL = 0, "TELLALL", "Can use 'tell all' to broadcast GOD"
    SEEINV = 1, "SEEINV", "Sees other chars inventory IMM"
    SEESECRET = 2, "SEESECRET", "Sees secret doors IMM"
    KNOWWEATHER = 3, "KNOWWEATHER", "Knows details of weather GOD"
    FULLWHERE = 4, "FULLWHERE", "Full output of 'where' command IMM"
    MONEY = 5, "MONEY", "Char has a bottomless wallet GOD"
    EATANYTHING = 6, "EATANYTHING", "Char can eat anything GOD"
    NOPOISON = 7, "NOPOISON", "Char can't be poisoned IMM"
    WALKANYWHERE = 8, "WALKANYWHERE", "Char has unrestricted walking IMM"
    NOKEYS = 9, "NOKEYS", "Char needs no keys for locks GOD"
    INSTANTKILL = 10, "INSTANTKILL", '"kill" command is instant IMPL'
    NOSTEAL = 11, "NOSTEAL", "Char cannot be stolen from IMM"
    TRANSALL = 12, "TRANSALL", "Can use 'trans all' GRGOD"
    SWITCHMORTAL = 13, "SWITCHMORTAL", "Can 'switch' to a mortal PC body IMPL"
    FORCEMASS = 14, "FORCEMASS", "Can force rooms or all GRGOD"
    ALLHOUSES = 15, "ALLHOUSES", "Can enter any house GRGOD"
    NODAMAGE = 16, "NODAMAGE", "Cannot be damaged IMM"
    ALLSHOPS = 17, "ALLSHOPS", "Can use all shops GOD"
    CEDIT = 18, "CEDIT", "Can use cedit IMPL"

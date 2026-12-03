"""First generated from dbat/ban.hpp by tools/gen_py_consts.py, and maintained by hand since: the families are
dbat.game_enum classes (PYTHON_PORT.md §8.11)."""

from __future__ import annotations

from typing import Final

from dbat.game_enum import OrderedEnum

__all__ = ["BANNED_SITE_LENGTH", "MAX_INVALID_NAMES", "Ban"]

BANNED_SITE_LENGTH: Final = 50
MAX_INVALID_NAMES: Final = 200


class Ban(OrderedEnum):
    """What a site is banned from, from the least."""

    NONE = 0, "no"
    NEW = 1, "new"
    SELECT = 2, "select"
    ALL = 3, "all"

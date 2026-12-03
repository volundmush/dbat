"""First generated from dbat/act.informative.hpp by tools/gen_py_consts.py, and maintained by hand since:
the families are dbat.game_enum classes (PYTHON_PORT.md §8.11)."""

from __future__ import annotations

from typing import Final

from dbat.game_enum import GameEnum

__all__ = [
    "HIST_LENGTH",
    "MAX_PORTAL_TYPES",
    "ObjectDisplay",
    "default_color_choices",
]

MAX_PORTAL_TYPES: Final = 6
HIST_LENGTH: Final = 100
default_color_choices: Final = (
    "0",
    "0;36",
    "0;32",
    "0;33",
    "0;31",
    "0;32",
    "0;33",
    "1;33",
    "1;33",
    "1;33",
    "0;33",
    "0;36",
    "0;32",
    "0;31",
    "0;36",
    "0;37",
    "",
)


class ObjectDisplay(GameEnum):
    """How an object is shown."""

    LONG = 0, "long"
    SHORT = 1, "short"
    ACTION = 2, "action"

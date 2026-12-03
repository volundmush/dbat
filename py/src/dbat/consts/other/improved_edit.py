"""First generated from dbat/improved-edit.hpp by tools/gen_py_consts.py, and maintained by hand since: the families are
dbat.game_enum classes (PYTHON_PORT.md §8.11)."""

from __future__ import annotations

from dbat.game_enum import GameEnum

__all__ = [
    "StringAdd",
]


class StringAdd(GameEnum):
    """What a line did to the text editor."""

    OK = 0, "ok"
    SAVE = 1, "save"
    ABORT = 2, "abort"
    ACTION = 4, "action"

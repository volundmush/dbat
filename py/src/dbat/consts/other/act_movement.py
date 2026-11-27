"""Generated from dbat/act.movement.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.name_table import name_table

__all__ = ["cmd_door"]

cmd_door: Final = name_table(
    (
        "open",
        "close",
        "unlock",
        "lock",
        "pick",
    )
)

"""The C++'s dbat/act.movement.hpp."""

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

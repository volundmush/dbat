"""The C++'s dbat/consts/npc.hpp."""

from __future__ import annotations

from typing import Final

from dbat.name_table import name_table

__all__ = ["MAX_PERSONALITIES", "npc_personality"]

MAX_PERSONALITIES: Final = 5
npc_personality: Final = name_table(
    (
        "Basic",
        "Careful",
        "Aggressive",
        "Arrogant",
        "Intelligent",
    )
)

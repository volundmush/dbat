"""The C++'s dbat/consts/npc.hpp."""

from __future__ import annotations

from typing import Final

from dbat.name_table import NameTable

__all__ = ["MAX_PERSONALITIES", "npc_personality"]

MAX_PERSONALITIES: Final = 5
npc_personality: Final = NameTable(
    (
        "Basic",
        "Careful",
        "Aggressive",
        "Arrogant",
        "Intelligent",
    )
)

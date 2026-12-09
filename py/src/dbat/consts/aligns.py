"""The C++'s dbat/consts/aligns.hpp."""

from __future__ import annotations

from typing import Final

from dbat.name_table import NameTable

__all__ = ["alignments"]

alignments: Final = NameTable(
    (
        "Saintly",
        "Valiant",
        "Hero",
        "Do-gooder",
        "Neutral",
        "Crook",
        "Villain",
        "Terrible",
        "Horribly Evil",
    )
)

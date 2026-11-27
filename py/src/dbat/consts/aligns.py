"""Generated from dbat/consts/aligns.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.name_table import name_table

__all__ = [
    "ALIGN_CROOK",
    "ALIGN_DOGOOD",
    "ALIGN_HERO",
    "ALIGN_HORRIBLE",
    "ALIGN_NEUTRAL",
    "ALIGN_SAINT",
    "ALIGN_TERRIBLE",
    "ALIGN_VALIANT",
    "ALIGN_VILLAIN",
    "NUM_ALIGNS",
    "alignments",
]

ALIGN_SAINT: Final = 0
ALIGN_VALIANT: Final = 1
ALIGN_HERO: Final = 2
ALIGN_DOGOOD: Final = 3
ALIGN_NEUTRAL: Final = 4
ALIGN_CROOK: Final = 5
ALIGN_VILLAIN: Final = 6
ALIGN_TERRIBLE: Final = 7
ALIGN_HORRIBLE: Final = 8
NUM_ALIGNS: Final = 9
alignments: Final = name_table(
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

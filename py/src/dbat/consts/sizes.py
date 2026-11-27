"""Generated from dbat/consts/sizes.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.name_table import name_table

__all__ = [
    "NUM_SIZES",
    "SIZE_COLOSSAL",
    "SIZE_DIMINUTIVE",
    "SIZE_FINE",
    "SIZE_GARGANTUAN",
    "SIZE_HUGE",
    "SIZE_LARGE",
    "SIZE_MEDIUM",
    "SIZE_SMALL",
    "SIZE_TINY",
    "SIZE_UNDEFINED",
    "size_names",
]

SIZE_UNDEFINED: Final = -1
SIZE_FINE: Final = 0
SIZE_DIMINUTIVE: Final = 1
SIZE_TINY: Final = 2
SIZE_SMALL: Final = 3
SIZE_MEDIUM: Final = 4
SIZE_LARGE: Final = 5
SIZE_HUGE: Final = 6
SIZE_GARGANTUAN: Final = 7
SIZE_COLOSSAL: Final = 8
NUM_SIZES: Final = 9
size_names: Final = name_table(
    (
        "fine",
        "diminutive",
        "tiny",
        "small",
        "medium",
        "large",
        "huge",
        "gargantuan",
        "colossal",
    )
)

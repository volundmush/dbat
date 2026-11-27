"""Generated from dbat/consts/assemblytypes.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.name_table import name_table

__all__ = [
    "ASSM_ASSEMBLE",
    "ASSM_BAKE",
    "ASSM_BREW",
    "ASSM_CRAFT",
    "ASSM_FLETCH",
    "ASSM_FORGE",
    "ASSM_KNIT",
    "ASSM_MAKE",
    "ASSM_MIX",
    "ASSM_THATCH",
    "ASSM_WEAVE",
    "MAX_ASSM",
    "AssemblyTypes",
]

ASSM_MAKE: Final = 0
ASSM_BAKE: Final = 1
ASSM_BREW: Final = 2
ASSM_ASSEMBLE: Final = 3
ASSM_CRAFT: Final = 4
ASSM_FLETCH: Final = 5
ASSM_KNIT: Final = 6
ASSM_MIX: Final = 7
ASSM_THATCH: Final = 8
ASSM_WEAVE: Final = 9
ASSM_FORGE: Final = 10
MAX_ASSM: Final = 11
AssemblyTypes: Final = name_table(
    (
        "Don't Use",
        "Don't Use",
        "build",
        "Don't Use",
        "Don't Use",
        "Don't Use",
        "Don't Use",
        "Don't Use",
        "Don't Use",
        "Don't Use",
        "Don't Use",
    )
)

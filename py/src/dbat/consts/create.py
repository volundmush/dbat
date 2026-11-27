"""Generated from dbat/consts/create.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.name_table import name_table

__all__ = [
    "CEDIT_CREATION_METHOD_1",
    "CEDIT_CREATION_METHOD_2",
    "CEDIT_CREATION_METHOD_3",
    "CEDIT_CREATION_METHOD_4",
    "CEDIT_CREATION_METHOD_5",
    "NUM_CREATION_METHODS",
    "creation_methods",
]

CEDIT_CREATION_METHOD_1: Final = 0
CEDIT_CREATION_METHOD_2: Final = 1
CEDIT_CREATION_METHOD_3: Final = 2
CEDIT_CREATION_METHOD_4: Final = 3
CEDIT_CREATION_METHOD_5: Final = 4
NUM_CREATION_METHODS: Final = 5
creation_methods: Final = name_table(
    (
        "[Standard - Random rolls, ordered assignment]",
        "[Player Assigned - Random rolls, player adjust to taste]",
        "[Points Pool - Player assigns scores from points pool]",
        "[Racial Template - All races start from template values, adjusted by class]",
        "[Class Template - All classes start from template values, adjusted by race]",
    )
)

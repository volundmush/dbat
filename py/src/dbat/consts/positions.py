"""Generated from dbat/consts/positions.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.name_table import name_table

__all__ = [
    "NUM_POSITIONS",
    "POS_DEAD",
    "POS_FIGHTING",
    "POS_INCAP",
    "POS_MORTALLYW",
    "POS_RESTING",
    "POS_SITTING",
    "POS_SLEEPING",
    "POS_STANDING",
    "POS_STUNNED",
    "position_types",
]

POS_DEAD: Final = 0
POS_MORTALLYW: Final = 1
POS_INCAP: Final = 2
POS_STUNNED: Final = 3
POS_SLEEPING: Final = 4
POS_RESTING: Final = 5
POS_SITTING: Final = 6
POS_FIGHTING: Final = 7
POS_STANDING: Final = 8
NUM_POSITIONS: Final = 9
position_types: Final = name_table(
    (
        "Dead",
        "Mortally wounded",
        "Incapacitated",
        "Stunned",
        "Sleeping",
        "Resting",
        "Sitting",
        "Fighting",
        "Standing",
    )
)

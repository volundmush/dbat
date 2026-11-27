"""Generated from dbat/consts/directions.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.name_table import name_table

__all__ = [
    "DOWN",
    "EAST",
    "INDIR",
    "NORTH",
    "NORTHEAST",
    "NORTHWEST",
    "NUM_OF_DIRS",
    "OUTDIR",
    "SOUTH",
    "SOUTHEAST",
    "SOUTHWEST",
    "UP",
    "WEST",
    "abbr_dirs",
    "dirs",
    "rev_dir",
]

NORTH: Final = 0
EAST: Final = 1
SOUTH: Final = 2
WEST: Final = 3
UP: Final = 4
DOWN: Final = 5
NORTHWEST: Final = 6
NORTHEAST: Final = 7
SOUTHEAST: Final = 8
SOUTHWEST: Final = 9
INDIR: Final = 10
OUTDIR: Final = 11
NUM_OF_DIRS: Final = 12
dirs: Final = name_table(
    (
        "north",
        "east",
        "south",
        "west",
        "up",
        "down",
        "northwest",
        "northeast",
        "southeast",
        "southwest",
        "inside",
        "outside",
    )
)
abbr_dirs: Final = name_table(
    (
        "n",
        "e",
        "s",
        "w",
        "u",
        "d",
        "nw",
        "ne",
        "se",
        "sw",
        "in",
        "out",
    )
)
rev_dir: Final = (2, 3, 0, 1, 5, 4, 8, 9, 6, 7, 11, 10)

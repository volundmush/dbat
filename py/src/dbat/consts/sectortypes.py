"""Generated from dbat/consts/sectortypes.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.name_table import name_table

__all__ = [
    "NUM_ROOM_SECTORS",
    "SECT_CITY",
    "SECT_DESERT",
    "SECT_FIELD",
    "SECT_FLYING",
    "SECT_FOREST",
    "SECT_HILLS",
    "SECT_IMPORTANT",
    "SECT_INSIDE",
    "SECT_LAVA",
    "SECT_MOUNTAIN",
    "SECT_SHOP",
    "SECT_SPACE",
    "SECT_UNDERWATER",
    "SECT_WATER_NOSWIM",
    "SECT_WATER_SWIM",
    "sector_types",
]

SECT_INSIDE: Final = 0
SECT_CITY: Final = 1
SECT_FIELD: Final = 2
SECT_FOREST: Final = 3
SECT_HILLS: Final = 4
SECT_MOUNTAIN: Final = 5
SECT_WATER_SWIM: Final = 6
SECT_WATER_NOSWIM: Final = 7
SECT_FLYING: Final = 8
SECT_UNDERWATER: Final = 9
SECT_SHOP: Final = 10
SECT_IMPORTANT: Final = 11
SECT_DESERT: Final = 12
SECT_SPACE: Final = 13
SECT_LAVA: Final = 14
NUM_ROOM_SECTORS: Final = 15
sector_types: Final = name_table(
    (
        "Inside",
        "City",
        "Plain",
        "Forest",
        "Hills",
        "Mountains",
        "Shallows",
        "Water (Fly)",
        "Sky",
        "Underwater",
        "$Shop",
        "#Important",
        "Desert",
        "Space",
        "Lava",
    )
)

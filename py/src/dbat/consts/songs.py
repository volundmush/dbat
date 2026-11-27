"""Generated from dbat/consts/songs.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.name_table import name_table

__all__ = [
    "NUM_SONG_NAMES",
    "SONG_SAFETY",
    "SONG_SHADOW_STITCH",
    "SONG_SHIELDING",
    "SONG_TELEPORT_AETHER",
    "SONG_TELEPORT_ARLIA",
    "SONG_TELEPORT_EARTH",
    "SONG_TELEPORT_FRIGID",
    "SONG_TELEPORT_KANASSA",
    "SONG_TELEPORT_KONACK",
    "SONG_TELEPORT_NAMEK",
    "SONG_TELEPORT_VEGETA",
    "song_types",
]

SONG_SAFETY: Final = 1
SONG_SHIELDING: Final = 2
SONG_SHADOW_STITCH: Final = 3
SONG_TELEPORT_EARTH: Final = 4
SONG_TELEPORT_KONACK: Final = 5
SONG_TELEPORT_ARLIA: Final = 6
SONG_TELEPORT_NAMEK: Final = 7
SONG_TELEPORT_VEGETA: Final = 8
SONG_TELEPORT_FRIGID: Final = 9
SONG_TELEPORT_AETHER: Final = 10
SONG_TELEPORT_KANASSA: Final = 11
NUM_SONG_NAMES: Final = 13
song_types: Final = name_table(
    (
        "\n",
        "Safety",
        "Shielding",
        "Shadow Stitch",
        "Teleportation",
        "Teleportation",
        "Teleportation",
        "Teleportation",
        "Teleportation",
        "Teleportation",
        "Teleportation",
        "Teleportation",
        "\n",
    )
)

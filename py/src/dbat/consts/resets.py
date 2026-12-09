"""Constants of zones and their resets: the C++'s dbat/reset.hpp, dbat/zones.hpp."""

from __future__ import annotations

from typing import Final

from dbat.vnum import zone_vnum

__all__ = [
    "BLOCK_NORMAL_RESET",
    "CUR_ZONE_VERSION",
    "NO_ARG",
    "NUM_GAUNTLET_ROOMS",
    "PERFORM_NORMAL_RESET",
    "RESET_GAUNTLET",
]


PERFORM_NORMAL_RESET: Final = 0
BLOCK_NORMAL_RESET: Final = 1
RESET_GAUNTLET: Final = zone_vnum(328)
NUM_GAUNTLET_ROOMS: Final = 20


NO_ARG: Final = -1
CUR_ZONE_VERSION: Final = 2

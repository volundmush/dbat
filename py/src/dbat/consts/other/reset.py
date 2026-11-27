"""Generated from dbat/reset.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.vnum import zone_vnum

__all__ = ["BLOCK_NORMAL_RESET", "NUM_GAUNTLET_ROOMS", "PERFORM_NORMAL_RESET", "RESET_GAUNTLET"]

PERFORM_NORMAL_RESET: Final = 0
BLOCK_NORMAL_RESET: Final = 1
RESET_GAUNTLET: Final = zone_vnum(328)
NUM_GAUNTLET_ROOMS: Final = 20

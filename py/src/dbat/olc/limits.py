"""What OLC lets a builder set, as libs/dbat/include/dbat/olc/limits.hpp: tune them here."""

from __future__ import annotations

from typing import Final

__all__ = ["MAX_CONTAINER_SIZE", "MAX_DUPLICATES", "MAX_EXIT_DESC", "MAX_FROM_ROOM", "MAX_MOB_DESC", "MAX_MOB_EXP",
           "MAX_MOB_GOLD", "MAX_OBJ_COST", "MAX_OBJ_RENT", "MAX_OBJ_TIMER", "MAX_OBJ_WEIGHT", "MAX_ROOM_DESC",
           "MAX_ROOM_NAME", "MAX_WEAPON_NDICE", "MAX_WEAPON_SDICE"]  # fmt: skip

MAX_ROOM_NAME: Final = 100
MAX_ROOM_DESC: Final = 4096
MAX_EXIT_DESC: Final = 256
MAX_MOB_DESC: Final = 1024
MAX_DUPLICATES: Final = 10000  # when loading in zedit
MAX_FROM_ROOM: Final = 50  # when loading in zedit

# max weapon is 50d50 .. avg. 625 dam...
MAX_WEAPON_SDICE: Final = 50
MAX_WEAPON_NDICE: Final = 50

MAX_OBJ_WEIGHT: Final = 100000000
MAX_OBJ_COST: Final = 2000000
MAX_OBJ_RENT: Final = 2000000
MAX_CONTAINER_SIZE: Final = 500000000
MAX_OBJ_TIMER: Final = 1071000  # one mud year

MAX_MOB_GOLD: Final = 1000000
MAX_MOB_EXP: Final = 1500000

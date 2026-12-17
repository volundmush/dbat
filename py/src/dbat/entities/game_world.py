"""Making the world, as libs/dbat/src/entities/game_world.cpp. The GameWorld dataclass itself is generated
(dbat.structs); this sets what game_world_create() sets after constructing one."""

from __future__ import annotations

from dbat.consts import MOB_ID_BASE, OBJ_ID_BASE
from dbat.structs import GameWorld
from dbat.util.rng import circle_srandom

__all__ = ["game_world_create"]

DEFAULT_RNG_SEED = 12345  # game_world.cpp's own


def game_world_create() -> GameWorld:
    g = GameWorld()
    g.top_of_socialt = -1
    g.TOPCOUNTDOWN = 60
    g.exp_multiplier = 1.0
    g.max_mob_id = MOB_ID_BASE
    g.max_obj_id = OBJ_ID_BASE
    circle_srandom(g, DEFAULT_RNG_SEED)
    return g

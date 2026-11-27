"""Making the world, as libs/dbat/src/entities/game_world.cpp. The GameWorld dataclass itself is generated
(dbat.structs); this sets what game_world_create() sets after constructing one."""

from __future__ import annotations

import time

from dbat.consts import MOB_ID_BASE, OBJ_ID_BASE
from dbat.structs import GameWorld
from dbat.util.rng import circle_srandom

__all__ = ["game_now", "game_world_create"]

DEFAULT_RNG_SEED = 12345  # game_world.cpp's own


def game_world_create() -> GameWorld:
    g = GameWorld()
    g.top_of_socialt = -1
    g.TOPCOUNTDOWN = 60
    g.exp_multiplier = 1.0
    g.max_mob_id = MOB_ID_BASE
    g.max_obj_id = OBJ_ID_BASE
    g.SHADOW_DRAGON1 = None
    g.SHADOW_DRAGON2 = None
    g.SHADOW_DRAGON3 = None
    g.SHADOW_DRAGON4 = None
    g.SHADOW_DRAGON5 = None
    g.SHADOW_DRAGON6 = None
    g.SHADOW_DRAGON7 = None
    circle_srandom(g, DEFAULT_RNG_SEED)
    return g


def game_now(g: GameWorld) -> int:
    """The time, as the game sees it: pinned_time if it's set (for the tests), else the clock."""
    return g.pinned_time if g.pinned_time else int(time.time())

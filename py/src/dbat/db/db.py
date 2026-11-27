"""Booting the game, as libs/dbat/src/db/db.cpp: the order everything loads in. Ported a step at a time (P2); the
steps not ported yet are listed where they go, so the order stays the C++'s."""

from __future__ import annotations

from dbat.consts import DB_BOOT_TRG, DB_BOOT_ZON
from dbat.db.world.boot import boot_index
from dbat.structs import GameWorld
from dbat.util.log import mud_log

__all__ = ["boot_world"]


def boot_world(g: GameWorld) -> None:
    """Loads the world's files; load_error if one can't be."""
    mud_log("Loading level tables.")
    # load_levels(g): P2g

    mud_log("Loading zone table.")
    boot_index(g, DB_BOOT_ZON)

    mud_log("Loading triggers and generating index.")
    boot_index(g, DB_BOOT_TRG)

    # rooms, renum_world, check_start_rooms: P2d; mobs, objects, renum_zone_table: P2e; disabled: P2g; shops and
    # guilds: P2f; shadow dragons: P2g

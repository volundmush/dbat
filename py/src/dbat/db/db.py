"""Booting the game, as libs/dbat/src/db/db.cpp: the order everything loads in. Ported a step at a time (P2); the
steps not ported yet are listed where they go, so the order stays the C++'s."""

from __future__ import annotations

from dbat.consts import DB_BOOT_TRG, DB_BOOT_WLD, DB_BOOT_ZON, NUM_OF_DIRS
from dbat.db.world.boot import boot_index
from dbat.structs import GameWorld
from dbat.util.log import mud_log
from dbat.vnum import room_vnum

__all__ = ["boot_world"]


def boot_world(g: GameWorld) -> None:
    """Loads the world's files; load_error if one can't be."""
    mud_log("Loading level tables.")
    # load_levels(g): P2g

    mud_log("Loading zone table.")
    boot_index(g, DB_BOOT_ZON)

    mud_log("Loading triggers and generating index.")
    boot_index(g, DB_BOOT_TRG)

    mud_log("Loading rooms.")
    boot_index(g, DB_BOOT_WLD)

    mud_log("Renumbering rooms.")
    renum_world(g)

    mud_log("Checking start rooms.")
    check_start_rooms(g)

    # mobs, objects, renum_zone_table: P2e; disabled: P2g; shops and guilds: P2f; shadow dragons: P2g


def check_start_rooms(g: GameWorld) -> None:
    rooms = g.config_info.room_nums
    g.r_mortal_start_room = rooms.mortal_start_room
    if g.rooms.find(g.r_mortal_start_room) is None:
        mud_log("SYSERR:  Mortal start room does not exist.  Change mortal_start_room in lib/etc/config.")
        g.r_mortal_start_room = room_vnum(0)  # The Void
    g.r_immort_start_room = rooms.immort_start_room
    if g.rooms.find(g.r_immort_start_room) is None:
        if not g.mini_mud:
            mud_log("SYSERR:  Warning: Immort start room does not exist.  Change immort_start_room in /lib/etc/config.")
        g.r_immort_start_room = g.r_mortal_start_room
    g.r_frozen_start_room = rooms.frozen_start_room
    if g.rooms.find(g.r_frozen_start_room) is None:
        if not g.mini_mud:
            mud_log("SYSERR:  Warning: Frozen start room does not exist.  Change frozen_start_room in /lib/etc/config.")
        g.r_frozen_start_room = g.r_mortal_start_room


def renum_world(g: GameWorld) -> None:
    """Exits to rooms that don't exist lead nowhere."""
    for _, room in g.rooms.visit():
        for door in range(NUM_OF_DIRS):
            exit_ = room.dir_option[door]
            if exit_ is not None and exit_.to_room is not None and g.rooms.find(exit_.to_room) is None:
                exit_.to_room = None

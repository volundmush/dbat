"""Assigning special procedures to rooms, mobs and objects, as libs/dbat/src/systems/spec_assign.cpp."""

from __future__ import annotations

from dbat.consts import RoomFlag
from dbat.structs import GameWorld
from dbat.systems.spec_procs import SPECIAL, auction, augmenter, bank, dump, gravity, healtank, pet_shops, postmaster
from dbat.util.log import mud_log
from dbat.vnum import mob_vnum, obj_vnum, room_vnum

__all__ = ["assign_mobiles", "assign_objects", "assign_rooms"]


def _assign_mob(g: GameWorld, mob: mob_vnum, fn: SPECIAL) -> None:
    index = g.mob_prototypes.find(mob)
    if g.mob_prototypes.find(mob) is not None and index is not None:
        index.func = fn
    elif not g.mini_mud:
        mud_log("SYSERR: Attempt to assign spec to non-existant mob #{:d}", mob)


def _assign_obj(g: GameWorld, obj: obj_vnum, fn: SPECIAL) -> None:
    index = g.object_prototypes.find(obj)
    if g.object_prototypes.find(obj) is not None and index is not None:
        index.func = fn
    elif not g.mini_mud:
        mud_log("SYSERR: Attempt to assign spec to non-existant obj #{:d}", obj)


def assign_mobiles(g: GameWorld) -> None:
    """Special procedures to mobs."""
    _assign_mob(g, mob_vnum(3010), postmaster)


def assign_objects(g: GameWorld) -> None:
    """Special procedures to objects."""
    _assign_obj(g, obj_vnum(3034), bank)  # atm
    _assign_obj(g, obj_vnum(3036), bank)  # cashcard
    _assign_obj(g, obj_vnum(11), gravity)  # gravity generator
    _assign_obj(g, obj_vnum(65), healtank)  # Healing Tank
    _assign_obj(g, obj_vnum(3), augmenter)  # Augmenter 9001


def _assign_room(g: GameWorld, room: room_vnum, fn: SPECIAL) -> None:
    r = g.rooms.find(room)
    if r is not None:
        r.func = fn
    elif not g.mini_mud:
        mud_log("SYSERR: Attempt to assign spec to non-existant room #{:d}", room)


def assign_rooms(g: GameWorld) -> None:
    """Special procedures to rooms."""
    _assign_room(g, room_vnum(5), dump)
    _assign_room(g, room_vnum(3), pet_shops)
    _assign_room(g, room_vnum(4), pet_shops)
    for n in range(81, 87):
        _assign_room(g, room_vnum(n), auction)
    # Gauntlet rooms track how far a player progressed into zone  Jamdog - 13th Feb 2006

    if g.config_info.play.dts_are_dumps:
        for i in g.rooms.vnums():
            r = g.rooms.find(i)
            if r is not None and RoomFlag.DEATH in r.room_flags:
                r.func = dump

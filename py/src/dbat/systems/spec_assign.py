"""Assigning special procedures to rooms, mobs and objects, as libs/dbat/src/systems/spec_assign.cpp; and a tile's,
which its override names (PlaceSpecial)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Final, cast

from dbat.consts import PlaceSpecial, RoomFlag
from dbat.entities import Room
from dbat.entities.areas import Tile
from dbat.entities.location import Location
from dbat.structs import GameWorld
from dbat.systems.spec_procs import SPECIAL, auction, augmenter, bank, dump, gravity, healtank, pet_shops, postmaster
from dbat.util.log import mud_log
from dbat.vnum import mob_vnum, obj_vnum, room_vnum

__all__ = ["PLACE_SPECIALS", "assign_mobiles", "assign_objects", "assign_rooms", "place_special", "special_named"]

PLACE_SPECIALS: Final[Mapping[PlaceSpecial, SPECIAL]] = {PlaceSpecial.DUMP: dump, PlaceSpecial.AUCTION: auction}


def _assign_mob(g: GameWorld, mob: mob_vnum, fn: SPECIAL) -> None:
    index = g.mob_prototypes.find(mob)
    if g.mob_prototypes.find(mob) is not None and index is not None:
        index.func = fn
    elif not g.mini_mud:
        mud_log(f"SYSERR: Attempt to assign spec to non-existent mob #{mob}")


def _assign_obj(g: GameWorld, obj: obj_vnum, fn: SPECIAL) -> None:
    index = g.object_prototypes.find(obj)
    if g.object_prototypes.find(obj) is not None and index is not None:
        index.func = fn
    elif not g.mini_mud:
        mud_log(f"SYSERR: Attempt to assign spec to non-existent obj #{obj}")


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
    elif any(room in area.old_rooms.values() for area in g.areas.values()):
        pass  # (made a tile: its override names its special)
    elif not g.mini_mud:
        mud_log(f"SYSERR: Attempt to assign spec to non-existent room #{room}")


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


def special_named(fn: object) -> PlaceSpecial | None:
    """The tile's name for a room's special procedure; None if a tile can't have it (the pet shop)."""
    return next((name for name, f in PLACE_SPECIALS.items() if f is fn), None)


def place_special(where: Location) -> SPECIAL | None:
    """The special procedure of the place: a room's, as assigned; a tile's, its override's, or (a death trap, where
    they are dumps) the dump."""
    place = where.place
    if isinstance(place, Room):
        return cast("SPECIAL | None", place.func)
    if not isinstance(place, Tile):
        return None
    override = place.grid.override(place.at)
    if override is not None and override.special is not None:
        return PLACE_SPECIALS[override.special]
    look = place.grid.look(place.at)
    if look is not None and RoomFlag.DEATH in look.flags and where.world.config_info.play.dts_are_dumps:
        return dump
    return None

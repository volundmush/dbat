"""Objects, as libs/dbat/src/entities/objects.cpp: making them from their prototypes, and the unique-id hash that
spots duplicated ones."""

from __future__ import annotations

import dataclasses
from collections.abc import Callable

from dbat.consts import (
    ADMLVL_GOD,
    ITEM_ARMOR,
    ITEM_FOOD,
    ITEM_WEAPON,
    LOG_BRF,
    VAL_ALL_MATERIAL,
    VAL_ARMOR_SKILL,
    VAL_FOOD_FOODVAL,
    VAL_WEAPON_SKILL,
    ExtraFlag,
    armor_type,
    material_names,
    weapon_type,
)
from dbat.dg.dg_db_scripts import assign_triggers
from dbat.dg.dg_handler import copy_proto_script
from dbat.dg.dg_lookup import dg_new_obj_uid, obj_register
from dbat.entities import Character, Object, ObjectPrototype, ObjectTemplate
from dbat.entities.flags import set_flag
from dbat.entities.game_world import game_now
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log, mudlog
from dbat.value_semantics import assign, reset
from dbat.vnum import obj_vnum, raw_or_none

__all__ = [
    "check_unique_id",
    "clear_object",
    "create_obj",
    "init_obj_unique_hash",
    "obj_assign",
    "obj_get_vnum",
    "obj_proto_of",
    "read_object",
    "remove_unique_id",
    "spawn_object",
    "sprintuniques",
    "unique_hash_pools",
    "vnum_armortype",
    "vnum_material",
    "vnum_object",
    "vnum_weapontype",
]

NUM_OBJ_UNIQUE_POOLS = 5000


@dataclasses.dataclass(slots=True, eq=False)
class obj_unique_hash_elem:
    generation: int = 0
    unique_id: int = 0
    obj: Object | None = None
    next_e: obj_unique_hash_elem | None = None


def init_obj_unique_hash(g: GameWorld) -> None:
    g.obj_unique_hash_pools = [None] * NUM_OBJ_UNIQUE_POOLS


def unique_hash_pools(g: GameWorld) -> list[obj_unique_hash_elem | None]:
    pools = g.obj_unique_hash_pools
    assert isinstance(pools, list)
    return pools  # pyright: ignore[reportUnknownVariableType]


def obj_get_vnum(g: GameWorld, obj: ObjectTemplate | None) -> obj_vnum | None:
    """The prototype's vnum (a prototype goes only after every copy of it), or None."""
    if obj is None:
        return None
    return obj.item_number


def obj_proto_of(g: GameWorld, vnum: obj_vnum | None) -> ObjectPrototype | None:
    return g.object_prototypes.find(vnum) if vnum is not None else None


# Object's fields that point at other entities: `*obj = *proto` copies the pointer, not what it points at
_POINTERS = frozenset({"carried_by", "worn_by", "in_obj", "script"})


def obj_assign(obj: Object, proto: Object) -> None:
    """`*obj = *proto`: every field copied by value (its lists, flags, affects, extra descriptions and spellbook are
    obj's own), but the pointers to other entities shared."""
    assign(obj, proto, pointers=_POINTERS)


def remove_unique_id(g: GameWorld, obj: Object | None) -> None:
    if obj is None or obj.unique_id < 0 or g.obj_unique_hash_pools is None:
        return
    pools = unique_hash_pools(g)
    i = obj.unique_id % NUM_OBJ_UNIQUE_POOLS
    prev: obj_unique_hash_elem | None = None
    elem = pools[i]
    while elem is not None:
        tmp = elem.next_e
        if elem.obj is obj:
            if prev is None:
                pools[i] = tmp
            else:
                prev.next_e = tmp
        else:
            prev = elem
        elem = tmp


def _log_dupe_objects(g: GameWorld, obj1: Object, obj2: Object) -> None:
    mudlog(
        g,
        LOG_BRF,
        ADMLVL_GOD,
        True,
        "DUPE: Dupe object found: {} [{:d}] [{:d}:{:d}]",
        obj1.short_description or "<No name>",
        raw_or_none(obj_get_vnum(g, obj1)),
        obj1.generation,
        obj1.unique_id,
    )
    for which, o in (("First", obj1), ("Newer", obj2)):
        room = g.rooms.find(o.in_room) if o.in_room is not None else None
        mudlog(
            g,
            LOG_BRF,
            ADMLVL_GOD,
            True,
            "DUPE: " + which + ": In room: {:d} ({}), In object: {}, Carried by: {}, Worn by: {}",
            raw_or_none(o.in_room),
            "Nowhere" if o.in_room is None else (room.name if room is not None else ""),
            o.in_obj.short_description if o.in_obj is not None else "None",
            o.carried_by.display_name() if o.carried_by is not None else "Nobody",
            o.worn_by.display_name() if o.worn_by is not None else "Nobody",
        )


def check_unique_id(g: GameWorld, obj: Object | None) -> None:
    if obj is None or obj.unique_id < 0:  # -1 for none; no real one is negative
        return
    elem = unique_hash_pools(g)[obj.unique_id % NUM_OBJ_UNIQUE_POOLS]
    while elem is not None:
        if elem.obj is obj:
            mud_log("SYSERR: check_unique_id checking for existing object?!")
        if elem.generation == obj.generation and elem.unique_id == obj.unique_id:
            assert elem.obj is not None
            _log_dupe_objects(g, elem.obj, obj)
            set_flag(obj, ExtraFlag.PURGE, True)
        elem = elem.next_e


def create_obj(g: GameWorld) -> Object:
    """A new object of no prototype, added to the object list."""
    obj = Object(g)
    clear_object(obj)
    obj.id = dg_new_obj_uid(g)
    obj_register(g, obj)
    obj.generation = game_now(g)
    obj.unique_id = -1
    assign_triggers(g, obj)
    return obj


def read_object(g: GameWorld, nr: obj_vnum) -> Object | None:
    """A new object from the prototype nr, or None (logged) if there's no such prototype."""
    proto = obj_proto_of(g, nr)
    if proto is None:
        mud_log("Object (V) {:d} does not exist in database.", nr)
        return None
    return proto.spawn()


def spawn_object(proto: ObjectPrototype) -> Object:
    """ObjectPrototype.spawn(): a new object made from proto, registered."""
    g = proto.world
    obj = Object(g)
    obj.from_prototype(proto)
    obj.room_loaded = None

    proto.number += 1

    obj.id = dg_new_obj_uid(g)
    obj_register(g, obj)

    obj.generation = game_now(g)
    obj.unique_id = -1

    copy_proto_script(proto, obj)
    assign_triggers(g, obj)
    if obj_get_vnum(g, obj) == obj_vnum(65):
        obj.healcharge = 20
    if obj.type_flag == ITEM_FOOD:
        if obj.value[(1)] == 0:
            obj.value[(1)] = obj.value[VAL_FOOD_FOODVAL]
        obj.foob = obj.value[(1)]
    return obj


def clear_object(obj: Object | ObjectPrototype) -> None:
    """obj with each field's initial value, then of no prototype (an object also nowhere and worn nowhere)."""
    if isinstance(obj, Object):
        obj.clear()
        return
    reset(obj)
    obj.item_number = None


def _vnum_listing(g: GameWorld, ch: Character, matches: Callable[[ObjectPrototype], bool]) -> int:
    """The object prototypes that match, listed to ch; how many there were."""

    found = 0
    for nr in g.object_prototypes.vnums():
        proto = nn(obj_proto_of(g, nr))
        if matches(proto):
            found += 1
            ch.send(
                "{:>3d}. [{:>5d}] {:<40} {}\r\n",
                found,
                raw_or_none(nn(obj_proto_of(g, nr)).vnum),
                proto.short_description,
                "[TRIG]" if proto.proto_script else "",
            )
    return found


def vnum_object(g: GameWorld, searchname: str, ch: Character) -> int:
    from dbat.systems.search import isname

    return _vnum_listing(g, ch, lambda o: isname(searchname, o.name))


def vnum_material(g: GameWorld, searchname: str, ch: Character) -> int:
    from dbat.systems.search import isname

    return _vnum_listing(g, ch, lambda o: isname(searchname, material_names[o.value[VAL_ALL_MATERIAL]]))


def vnum_weapontype(g: GameWorld, searchname: str, ch: Character) -> int:
    from dbat.systems.search import isname

    return _vnum_listing(
        g, ch, lambda o: o.type_flag == ITEM_WEAPON and isname(searchname, weapon_type[o.value[VAL_WEAPON_SKILL]])
    )


def vnum_armortype(g: GameWorld, searchname: str, ch: Character) -> int:
    from dbat.systems.search import isname

    return _vnum_listing(
        g, ch, lambda o: o.type_flag == ITEM_ARMOR and isname(searchname, armor_type[o.value[VAL_ARMOR_SKILL]])
    )


def sprintuniques(g: GameWorld, low: obj_vnum, high: obj_vnum) -> str:
    """The unique objects of vnums low to high, by hash pool (show uniques)."""
    pools = unique_hash_pools(g) if g.obj_unique_hash_pools is not None else []
    if not any(pools):
        return "No objects in unique hash.\r\n"
    out = str_format("Unique object hashes (vnums {:d} - {:d})\r\n", low.value, high.value)
    for i in range(NUM_OBJ_UNIQUE_POOLS):
        header = False
        q = pools[i]
        while q is not None:
            v = raw_or_none(obj_get_vnum(g, q.obj))
            if low.value <= v <= high.value:
                if not header:
                    header = True
                    out += str_format("|-Hash {:d}\r\n", i)
                out += str_format(
                    "| |- [@g{:>6d}@n] - [@y{:>10d}:{:<19d}@n] - {}\r\n",
                    v,
                    q.generation,
                    q.unique_id,
                    nn(q.obj).short_description or "<Unknown>",
                )
            q = q.next_e
    return out

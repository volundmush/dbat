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
    SPELLBOOK_SIZE,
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
from dbat.dg.dg_lookup import dg_new_obj_uid, obj_register, obj_unregister
from dbat.entities.accessors import (
    obj_get_generation,
    obj_get_type_flag,
    obj_get_unique_id,
    obj_get_value,
    obj_set_foob,
    obj_set_generation,
    obj_set_healcharge,
    obj_set_id,
    obj_set_item_number,
    obj_set_room_loaded,
    obj_set_unique_id,
    obj_set_value,
)
from dbat.entities.character_utils import char_get_name
from dbat.entities.game_world import game_now
from dbat.structs import GameWorld, char_data, obj_data, obj_index_data, obj_spellbook_spell
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log, mudlog
from dbat.util.rng import circle_random
from dbat.value_semantics import assign, reset
from dbat.vnum import obj_vnum, raw_or_none

__all__ = [
    "add_unique_id",
    "check_unique_id",
    "clear_object",
    "create_obj",
    "init_obj_unique_hash",
    "obj_assign",
    "obj_get_vnum",
    "obj_index_of",
    "obj_make_sbinfo",
    "obj_proto_of",
    "obj_retire",
    "read_object",
    "remove_unique_id",
    "sprintuniques",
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
    obj: obj_data | None = None
    next_e: obj_unique_hash_elem | None = None


def init_obj_unique_hash(g: GameWorld) -> None:
    g.obj_unique_hash_pools = [None] * NUM_OBJ_UNIQUE_POOLS


def _pools(g: GameWorld) -> list[obj_unique_hash_elem | None]:
    pools = g.obj_unique_hash_pools
    assert isinstance(pools, list)
    return pools  # pyright: ignore[reportUnknownVariableType]


def obj_get_vnum(g: GameWorld, obj: obj_data | None) -> obj_vnum | None:
    """The prototype's vnum (a prototype goes only after every copy of it), or None."""
    if obj is None:
        return None
    return obj.item_number


def obj_proto_of(g: GameWorld, vnum: obj_vnum | None) -> obj_data | None:
    return g.obj_proto.find(vnum) if vnum is not None else None


def obj_index_of(g: GameWorld, vnum: obj_vnum | None) -> obj_index_data | None:
    return g.obj_index.find(vnum) if vnum is not None else None


def obj_make_sbinfo(obj: obj_data) -> list[obj_spellbook_spell]:
    """obj's spellbook, made if it has none (object_utils.cpp)."""
    if obj.sbinfo is None:
        obj.sbinfo = [obj_spellbook_spell() for _ in range(SPELLBOOK_SIZE)]
    return obj.sbinfo


# obj_data's fields that point at other entities: `*obj = *proto` copies the pointer, not what it points at
_POINTERS = frozenset({"carried_by", "worn_by", "in_obj", "script"})


def obj_assign(obj: obj_data, proto: obj_data) -> None:
    """`*obj = *proto`: every field copied by value (its lists, flags, affects, extra descriptions and spellbook are
    obj's own), but the pointers to other entities shared."""
    assign(obj, proto, pointers=_POINTERS)


def add_unique_id(g: GameWorld, obj: obj_data) -> None:
    if g.obj_unique_hash_pools is None:
        init_obj_unique_hash(g)
    if obj_get_unique_id(obj) < 0:  # none yet: circle_random() is below 2^31, so a new one is never negative
        # a long long is no bigger than a long on Linux, so the C++'s two-number branch is never taken
        obj_set_unique_id(obj, circle_random(g))
    if g.config_info.play.all_items_unique and ExtraFlag.UNIQUE_SAVE not in obj.extra_flags:
        obj.extra_flags = obj.extra_flags.with_flag(ExtraFlag.UNIQUE_SAVE, True)
    pools = _pools(g)
    i = obj_get_unique_id(obj) % NUM_OBJ_UNIQUE_POOLS
    pools[i] = obj_unique_hash_elem(
        generation=obj_get_generation(obj), unique_id=obj_get_unique_id(obj), obj=obj, next_e=pools[i]
    )


def remove_unique_id(g: GameWorld, obj: obj_data | None) -> None:
    if obj is None or obj_get_unique_id(obj) < 0 or g.obj_unique_hash_pools is None:
        return
    pools = _pools(g)
    i = obj_get_unique_id(obj) % NUM_OBJ_UNIQUE_POOLS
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


def obj_retire(g: GameWorld, obj: obj_data) -> None:
    remove_unique_id(g, obj)
    obj_unregister(g, obj)


def _log_dupe_objects(g: GameWorld, obj1: obj_data, obj2: obj_data) -> None:
    mudlog(
        g,
        LOG_BRF,
        ADMLVL_GOD,
        True,
        "DUPE: Dupe object found: {} [{:d}] [{:d}:{:d}]",
        obj1.short_description or "<No name>",
        raw_or_none(obj_get_vnum(g, obj1)),
        obj_get_generation(obj1),
        obj_get_unique_id(obj1),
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
            char_get_name(o.carried_by) if o.carried_by is not None else "Nobody",
            char_get_name(o.worn_by) if o.worn_by is not None else "Nobody",
        )


def check_unique_id(g: GameWorld, obj: obj_data | None) -> None:
    if obj is None or obj_get_unique_id(obj) < 0:  # -1 for none; no real one is negative
        return
    elem = _pools(g)[obj_get_unique_id(obj) % NUM_OBJ_UNIQUE_POOLS]
    while elem is not None:
        if elem.obj is obj:
            mud_log("SYSERR: check_unique_id checking for existing object?!")
        if elem.generation == obj_get_generation(obj) and elem.unique_id == obj_get_unique_id(obj):
            assert elem.obj is not None
            _log_dupe_objects(g, elem.obj, obj)
            obj.extra_flags = obj.extra_flags.with_flag(ExtraFlag.PURGE, True)
        elem = elem.next_e


def create_obj(g: GameWorld) -> obj_data:
    """A new object of no prototype, added to the object list."""
    obj = obj_data()
    clear_object(obj)
    obj_set_id(obj, dg_new_obj_uid(g))
    obj_register(g, obj)
    obj_set_generation(obj, game_now(g))
    obj_set_unique_id(obj, -1)
    assign_triggers(g, obj)
    return obj


def read_object(g: GameWorld, nr: obj_vnum) -> obj_data | None:
    """A new object from the prototype nr, or None (logged) if there's no such prototype."""
    i = nr
    proto = obj_proto_of(g, i)
    if proto is None:
        mud_log("Object (V) {:d} does not exist in database.", nr)
        return None

    obj = obj_data()
    clear_object(obj)
    obj_assign(obj, proto)
    obj_set_room_loaded(obj, None)

    index = obj_index_of(g, i)
    assert index is not None
    index.number += 1

    obj_set_id(obj, dg_new_obj_uid(g))
    obj_register(g, obj)

    obj_set_generation(obj, game_now(g))
    obj_set_unique_id(obj, -1)

    copy_proto_script(proto, obj)
    assign_triggers(g, obj)
    if obj_get_vnum(g, obj) == obj_vnum(65):
        obj_set_healcharge(obj, 20)
    if obj_get_type_flag(obj) == ITEM_FOOD:
        if obj_get_value(obj, 1) == 0:
            obj_set_value(obj, 1, obj_get_value(obj, VAL_FOOD_FOODVAL))
        obj_set_foob(obj, obj_get_value(obj, 1))
    return obj


def clear_object(obj: obj_data) -> None:
    """obj with each field's initial value, then of no prototype, nowhere and worn nowhere."""
    reset(obj)
    obj_set_item_number(obj, None)
    obj.in_room = None
    obj.worn_on = -1  # worn nowhere


def _vnum_listing(g: GameWorld, ch: char_data, matches: Callable[[obj_data], bool]) -> int:
    """The object prototypes that match, listed to ch; how many there were."""
    from dbat.entities.character_utils import send_to_char

    found = 0
    for nr in g.obj_proto.vnums():
        proto = nn(obj_proto_of(g, nr))
        if matches(proto):
            found += 1
            send_to_char(
                g,
                ch,
                "{:>3d}. [{:>5d}] {:<40} {}\r\n",
                found,
                raw_or_none(nn(obj_index_of(g, nr)).vnum),
                proto.short_description,
                "[TRIG]" if proto.proto_script else "",
            )
    return found


def vnum_object(g: GameWorld, searchname: str, ch: char_data) -> int:
    from dbat.systems.search import isname

    return _vnum_listing(g, ch, lambda o: isname(searchname, o.name))


def vnum_material(g: GameWorld, searchname: str, ch: char_data) -> int:
    from dbat.systems.search import isname

    return _vnum_listing(g, ch, lambda o: isname(searchname, material_names[o.value[VAL_ALL_MATERIAL]]))


def vnum_weapontype(g: GameWorld, searchname: str, ch: char_data) -> int:
    from dbat.systems.search import isname

    return _vnum_listing(
        g, ch, lambda o: o.type_flag == ITEM_WEAPON and isname(searchname, weapon_type[o.value[VAL_WEAPON_SKILL]])
    )


def vnum_armortype(g: GameWorld, searchname: str, ch: char_data) -> int:
    from dbat.systems.search import isname

    return _vnum_listing(
        g, ch, lambda o: o.type_flag == ITEM_ARMOR and isname(searchname, armor_type[o.value[VAL_ARMOR_SKILL]])
    )


def sprintuniques(g: GameWorld, low: obj_vnum, high: obj_vnum) -> str:
    """The unique objects of vnums low to high, by hash pool (show uniques)."""
    pools = _pools(g) if g.obj_unique_hash_pools is not None else []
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

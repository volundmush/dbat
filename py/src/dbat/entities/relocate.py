"""Moving objects about, as libs/dbat/src/entities/relocate.cpp: into and out of rooms, containers and inventories,
and on and off characters. Ported so far: the objects' moves, and equipping (characters' moves come with P3)."""

from __future__ import annotations

from dbat.consts import (
    ITEM_ARMOR,
    ITEM_HATCH,
    ITEM_LIGHT,
    ITEM_PLANT,
    ITEM_VEHICLE,
    MAX_OBJ_AFFECT,
    NUM_WEARS,
    SECT_FLYING,
    SECT_UNDERWATER,
    SECT_WATER_NOSWIM,
    VAL_ARMOR_APPLYAC,
    VAL_CONTAINER_CAPACITY,
    VAL_CONTAINER_FLAGS,
    VAL_HATCH_DEST,
    VAL_LIGHT_HOURS,
    aff_flag,
    container_flag,
    extra_flag,
    player_flag,
    room_flag,
)
from dbat.dg.dg_lookup import obj_by_id
from dbat.entities.accessors import (
    char_get_armor,
    char_get_carry_items,
    char_get_carry_weight,
    char_get_equipment,
    char_get_in_room,
    char_get_kaioken,
    char_set_armor,
    char_set_carry_items,
    char_set_carry_weight,
    char_set_equipment,
    obj_get_action_description,
    obj_get_carried_by,
    obj_get_in_obj,
    obj_get_in_room,
    obj_get_type_flag,
    obj_get_value,
    obj_get_weight,
    obj_set_carried_by,
    obj_set_description,
    obj_set_in_obj,
    obj_set_in_room,
    obj_set_level,
    obj_set_lload,
    obj_set_name,
    obj_set_short_description,
    obj_set_value,
    obj_set_weight,
    obj_set_worn_by,
    obj_set_worn_on,
)
from dbat.entities.affect import affect_modify_ar, affect_total
from dbat.entities.character_utils import (
    char_aff_flagged,
    char_get_name,
    char_is_evil,
    char_is_good,
    char_is_neutral,
    char_is_npc,
    char_plr_set,
    getCurPL,
    getEffMaxPL,
)
from dbat.entities.game_world import game_now
from dbat.entities.objects import obj_get_vnum, read_object
from dbat.entities.room_utils import (
    room_contents_slot,
    room_flagged,
    room_get_dir_option,
    room_get_light,
    room_of,
    room_sect,
    room_set_flag,
    room_set_light,
)
from dbat.flag_set import flag_set
from dbat.structs import GameWorld, char_data, obj_data, room_direction_data
from dbat.systems.class_ import invalid_class
from dbat.systems.races import invalid_race
from dbat.util.cint import int32
from dbat.util.formatting import str_format
from dbat.util.log import mud_log
from dbat.vnum import obj_vnum, raw_or_none, room_vnum

__all__ = [
    "equip_char",
    "find_vehicle_by_vnum",
    "invalid_align",
    "obj_from_char",
    "obj_from_obj",
    "obj_from_room",
    "obj_get_exit",
    "obj_get_posted_to",
    "obj_set_posted_to",
    "obj_to_char",
    "obj_to_obj",
    "obj_to_room",
    "obj_weight_changed",
    "unequip_char",
]


def obj_get_posted_to(g: GameWorld, obj: obj_data) -> obj_data | None:
    """(object_utils.cpp)"""
    return obj_by_id(g, obj.posted_to_uid) if obj.posted_to_uid else None


def obj_set_posted_to(obj: obj_data, v: obj_data | None) -> None:
    """(object_utils.cpp)"""
    obj.posted_to_uid = v.id if v is not None else 0


def obj_get_exit(g: GameWorld, obj: obj_data, door: int) -> room_direction_data | None:
    """(object_utils.cpp)"""
    return room_get_dir_option(g, obj_get_in_room(obj), door)


def obj_container_flags(obj: obj_data) -> flag_set[container_flag]:
    """(object_utils.cpp)"""
    flags = flag_set(container_flag)
    flags.set_word(0, obj_get_value(obj, VAL_CONTAINER_FLAGS))
    return flags


def obj_set_container_flags(obj: obj_data, flags: flag_set[container_flag]) -> None:
    """(object_utils.cpp)"""
    obj_set_value(obj, VAL_CONTAINER_FLAGS, int32(flags.word(0)))


def find_vehicle_by_vnum(g: GameWorld, vnum: obj_vnum) -> obj_data | None:
    """(systems/vehicles.cpp) A vehicle of that vnum lying in a room, if there is one."""
    for _, i in g.objects.visit():
        if obj_get_type_flag(i) == ITEM_VEHICLE and obj_get_in_room(i) is not None and obj_get_vnum(g, i) == vnum:
            return i
    return None


def _check_registered(g: GameWorld, obj: obj_data, where: str) -> None:
    """Containers list their members by id, so only a registered entity can be found in one."""
    if obj_by_id(g, obj.id) is not obj:
        mud_log(
            "SYSERR: {}: object {:d} (id {:d}) isn't registered, so it can't be listed there.",
            where,
            raw_or_none(obj_get_vnum(g, obj)),
            obj.id,
        )


def _vnum_between(v: obj_vnum | None, lo: int, hi: int) -> bool:
    """lo <= v <= hi, as std::optional compares: none is below every vnum."""
    return v is not None and lo <= v.value <= hi


def _vnum_above(v: obj_vnum | None, n: int) -> bool:
    return v is not None and v.value > n


def obj_to_room(g: GameWorld, object_: obj_data | None, room: room_vnum | None) -> None:
    """Puts an object in a room."""
    if object_ is None or room_of(g, room) is None:
        mud_log(
            "SYSERR: Illegal value(s) passed to obj_to_room. (Room #{:d}, obj {})",
            raw_or_none(room),
            "(nil)" if object_ is None else "obj",
        )
        return
    assert room is not None
    if (room_flagged(g, room, room_flag.garden1) or room_flagged(g, room, room_flag.garden2)) and obj_get_type_flag(
        object_
    ) != ITEM_PLANT:
        raise NotImplementedError("an object vaporized in a garden (send_to_room, extract_obj): P3")
    if room == room_vnum(80):
        raise NotImplementedError("an object put in the auction room (auc_load): P3")
    _check_registered(g, object_, "obj_to_room")
    contents = room_contents_slot(g, room)
    assert contents is not None
    contents.add(object_.id)
    obj_set_in_room(object_, room)
    obj_set_carried_by(object_, None)
    obj_set_lload(object_, game_now(g))
    vnum = obj_get_vnum(g, object_)
    if (
        obj_get_type_flag(object_) == ITEM_VEHICLE
        and not object_.extra_flags.test(extra_flag.unbreakable)
        and _vnum_above(vnum, 19199)
    ):
        object_.extra_flags.set(extra_flag.unbreakable, True)
    if (
        obj_get_type_flag(object_) == ITEM_HATCH
        and not _vnum_above(vnum, 19199)
        and (_vnum_between(vnum, 18800, 18999) or _vnum_between(vnum, 19100, 19199))
    ):
        hnum = obj_vnum(obj_get_value(object_, 0))
        house = read_object(g, hnum)
        obj_to_room(g, house, room_vnum(obj_get_value(object_, 6)))
        obj_set_container_flags(object_, obj_container_flags(object_) | container_flag.closed | container_flag.locked)
    if obj_get_type_flag(object_) == ITEM_HATCH and obj_get_value(object_, 0) > 1 and _vnum_above(vnum, 19199):
        vehicle = find_vehicle_by_vnum(g, obj_vnum(obj_get_value(object_, VAL_HATCH_DEST)))
        if vehicle is None:
            if room_of(g, room_vnum(obj_get_value(object_, 3))) is not None:
                vehicle = read_object(g, obj_vnum(obj_get_value(object_, 0)))
                obj_to_room(g, vehicle, room_vnum(obj_get_value(object_, 3)))
                if obj_get_action_description(object_):
                    if vehicle is None:
                        raise AssertionError("naming a vehicle with no prototype: the C++ dereferences null")
                    nick = nick2 = ""
                    vv = obj_get_vnum(g, vehicle)
                    if _vnum_between(vv, 46000, 46099):
                        nick = str_format("Saiyan Pod {}", obj_get_action_description(object_))
                        nick2 = str_format(
                            "@wA @Ys@ya@Yi@yy@Ya@yn @Dp@Wo@Dd@w named @D(@C{}@D)@w", obj_get_action_description(object_)
                        )
                    elif _vnum_between(vv, 46100, 46199):
                        nick = str_format("EDI Xenofighter MK. II {}", obj_get_action_description(object_))
                        nick2 = str_format(
                            "@wAn @YE@yD@YI @CX@ce@Wn@Do@Cf@ci@Wg@Dh@Wt@ce@Cr @RMK. II @wnamed @D(@C{}@D)@w",
                            obj_get_action_description(object_),
                        )
                    nick3 = str_format("{} is resting here@w", nick2)
                    obj_set_name(vehicle, nick)
                    obj_set_short_description(vehicle, nick2)
                    obj_set_description(vehicle, nick3)
                obj_set_container_flags(
                    object_, obj_container_flags(object_) | container_flag.closed | container_flag.locked
                )
            else:
                mud_log("Hatch load: Hatch with no vehicle load room: #{:d}!", raw_or_none(obj_get_vnum(g, object_)))
    if obj_get_exit(g, object_, 5) is not None and room_sect(g, obj_get_in_room(object_)) in (
        SECT_UNDERWATER,
        SECT_WATER_NOSWIM,
    ):
        raise NotImplementedError("an object sinking to deeper waters (act): P3")
    if (
        obj_get_exit(g, object_, 5) is not None
        and room_sect(g, obj_get_in_room(object_)) == SECT_FLYING
        and (vnum is None or vnum.value < 80 or vnum.value > 83)
    ):
        raise NotImplementedError("an object falling down (act): P3")
    if obj_get_value(object_, 0) != 0 and vnum in (obj_vnum(16705), obj_vnum(16706), obj_vnum(16707)):
        obj_set_level(object_, obj_get_value(object_, 0))
    if room_flagged(g, room, room_flag.house):
        room_set_flag(g, room, room_flag.house_crash, True)


def obj_from_room(g: GameWorld, object_: obj_data | None) -> None:
    """Takes an object from a room."""
    if object_ is None or obj_get_in_room(object_) is None:
        mud_log(
            "SYSERR: NULL object ({}) or obj not in a room ({:d}) passed to obj_from_room",
            "(nil)" if object_ is None else "obj",
            raw_or_none(obj_get_in_room(object_)) if object_ is not None else -1,
        )
        return

    if obj_get_posted_to(g, object_) is not None and obj_get_in_obj(object_) is None:
        raise NotImplementedError("an object posted to another coming loose (send_to_room): P3")

    contents = room_contents_slot(g, obj_get_in_room(object_))
    assert contents is not None
    contents.remove(object_.id)

    if room_flagged(g, obj_get_in_room(object_), room_flag.house):
        room_set_flag(g, obj_get_in_room(object_), room_flag.house_crash, True)
    obj_set_in_room(object_, None)


def obj_to_obj(g: GameWorld, obj: obj_data | None, obj_to: obj_data | None) -> None:
    """Puts an object in an object (quaint)."""
    if obj is None or obj_to is None or obj is obj_to:
        mud_log(
            "SYSERR: NULL object ({}) or same source ({}) and target ({} VNUM: {:d}) obj passed to obj_to_obj.",
            "obj",
            "obj",
            "obj",
            raw_or_none(obj_get_vnum(g, obj_to)),
        )
        return

    _check_registered(g, obj, "obj_to_obj")
    obj_to.contains.add(obj.id)
    obj_set_in_obj(obj, obj_to)

    # Only add weight to container, or back to carrier for non-eternal containers. Eternal means max capacity < 0
    in_obj = obj_get_in_obj(obj)
    assert in_obj is not None
    if obj_get_value(in_obj, VAL_CONTAINER_CAPACITY) > 0:
        tmp_obj = in_obj
        while (outer := obj_get_in_obj(tmp_obj)) is not None:
            obj_set_weight(tmp_obj, obj_get_weight(tmp_obj) + obj_get_weight(obj))
            tmp_obj = outer

        # top level object. Subtract weight from inventory if necessary.
        obj_set_weight(tmp_obj, obj_get_weight(tmp_obj) + obj_get_weight(obj))
        carrier = obj_get_carried_by(tmp_obj)
        if carrier is not None:
            char_set_carry_weight(carrier, char_get_carry_weight(carrier) + obj_get_weight(obj))
    if obj_get_in_room(obj_to) is not None and room_flagged(g, obj_get_in_room(obj_to), room_flag.house):
        room_set_flag(g, obj_get_in_room(obj_to), room_flag.house_crash, True)


def obj_from_obj(g: GameWorld, obj: obj_data) -> None:
    """Removes an object from an object."""
    obj_from = obj_get_in_obj(obj)
    if obj_from is None:
        mud_log("SYSERR: ({}): trying to illegally extract obj from obj.", "relocate.cpp")
        return
    obj_from.contains.remove(obj.id)

    # Subtract weight from containers container. Only worry about weight for non-eternal containers. Eternal means
    # max capacity < 0
    if obj_get_value(obj_from, VAL_CONTAINER_CAPACITY) > 0:
        temp = obj_from
        while (outer := obj_get_in_obj(temp)) is not None:
            obj_set_weight(temp, obj_get_weight(temp) - obj_get_weight(obj))
            temp = outer

        # Subtract weight from char that carries the object
        obj_set_weight(temp, obj_get_weight(temp) - obj_get_weight(obj))
        carrier = obj_get_carried_by(temp)
        if carrier is not None:
            char_set_carry_weight(carrier, char_get_carry_weight(carrier) - obj_get_weight(obj))

    if obj_get_in_room(obj_from) is not None and room_flagged(g, obj_get_in_room(obj_from), room_flag.house):
        room_set_flag(g, obj_get_in_room(obj_from), room_flag.house_crash, True)

    obj_set_in_obj(obj, None)


def obj_to_char(g: GameWorld, object_: obj_data | None, ch: char_data | None) -> None:
    """Gives an object to a character."""
    if object_ is None or ch is None:
        mud_log("SYSERR: NULL obj ({}) or char ({}) passed to obj_to_char.", "obj", "ch")
        return
    _check_registered(g, object_, "obj_to_char")
    ch.carrying.add(object_.id)
    obj_set_carried_by(object_, ch)
    obj_set_in_room(object_, None)
    char_set_carry_weight(ch, char_get_carry_weight(ch) + obj_get_weight(object_))
    char_set_carry_items(ch, char_get_carry_items(ch) + 1)
    if (char_get_kaioken(ch) <= 0 and not char_aff_flagged(ch, aff_flag.metamorph)) and not object_.extra_flags.test(
        extra_flag.throw_
    ):
        pass
    elif getCurPL(g, ch) > getEffMaxPL(g, ch) and (
        char_get_kaioken(ch) > 0 or char_aff_flagged(ch, aff_flag.metamorph)
    ):
        raise NotImplementedError("the strain of an object's weight (send_to_char): P3")

    # set flag for crash-save system, but not on mobs!
    if obj_get_value(object_, 0) != 0 and obj_get_vnum(g, object_) in (
        obj_vnum(16705),
        obj_vnum(16706),
        obj_vnum(16707),
    ):
        obj_set_level(object_, obj_get_value(object_, 0))
    if not char_is_npc(ch):
        char_plr_set(ch, player_flag.crash, True)


def obj_weight_changed(g: GameWorld, obj: obj_data, change: int) -> None:
    outer = obj_get_in_obj(obj)
    while outer is not None:
        obj_set_weight(outer, obj_get_weight(outer) + change)
        obj = outer
        outer = obj_get_in_obj(outer)
    carrier = obj_get_carried_by(obj)
    if carrier is not None:
        char_set_carry_weight(carrier, char_get_carry_weight(carrier) + change)


def obj_from_char(g: GameWorld, object_: obj_data | None) -> None:
    """Takes an object from a character."""
    if object_ is None:
        mud_log("SYSERR: NULL object passed to obj_from_char.")
        return
    ch = obj_get_carried_by(object_)
    assert ch is not None
    ch.carrying.remove(object_.id)

    # set flag for crash-save system, but not on mobs!
    if not char_is_npc(ch):
        char_plr_set(ch, player_flag.crash, True)

    char_set_carry_weight(ch, char_get_carry_weight(ch) - obj_get_weight(object_))
    char_set_carry_items(ch, char_get_carry_items(ch) - 1)

    if obj_get_value(object_, 0) != 0 and obj_get_vnum(g, object_) in (
        obj_vnum(16705),
        obj_vnum(16706),
        obj_vnum(16707),
    ):
        obj_set_level(object_, obj_get_value(object_, 0))

    obj_set_carried_by(object_, None)


def _apply_ac(ch: char_data, eq_pos: int) -> int:
    """The effect of a piece of armor in position eq_pos."""
    obj = char_get_equipment(ch, eq_pos)
    if obj is None:
        raise AssertionError("apply_ac() of nothing (core_dump())")
    if obj_get_type_flag(obj) != ITEM_ARMOR:
        return 0
    return obj_get_value(obj, VAL_ARMOR_APPLYAC)


def invalid_align(ch: char_data, obj: obj_data) -> bool:
    if obj.extra_flags.test(extra_flag.anti_evil) and char_is_evil(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_good) and char_is_good(ch):
        return True
    return obj.extra_flags.test(extra_flag.anti_neutral) and char_is_neutral(ch)


def equip_char(g: GameWorld, ch: char_data, obj: obj_data, pos: int) -> None:
    if pos < 0 or pos >= NUM_WEARS:
        raise AssertionError("equip_char() at no position (core_dump())")

    if char_get_equipment(ch, pos) is not None:
        mud_log("SYSERR: Char is already equipped: {}, {}", char_get_name(ch), obj.short_description)
        return
    if obj_get_carried_by(obj) is not None:
        mud_log("SYSERR: EQUIP: Obj is carried_by when equip.")
        return
    if obj_get_in_room(obj) is not None:
        mud_log("SYSERR: EQUIP: Obj is in_room when equip.")
        return
    if invalid_align(ch, obj) or invalid_class(ch, obj) or invalid_race(ch, obj):
        if ch.desc is not None or char_get_in_room(ch) is not None:
            raise NotImplementedError("telling a character something prevents them wearing an object (act): P3")
        # Changed to drop in inventory instead of the ground.
        obj_to_char(g, obj, ch)
        return

    char_set_equipment(ch, pos, obj)
    obj_set_worn_by(obj, ch)
    obj_set_worn_on(obj, pos)

    if obj_get_type_flag(obj) == ITEM_ARMOR:
        char_set_armor(ch, char_get_armor(ch) + _apply_ac(ch, pos))

    if char_get_in_room(ch) is not None:
        if obj_get_type_flag(obj) == ITEM_LIGHT and obj_get_value(obj, VAL_LIGHT_HOURS):  # if light is ON
            room_set_light(g, char_get_in_room(ch), room_get_light(g, char_get_in_room(ch)) + 1)
    else:
        mud_log("SYSERR: IN_ROOM(ch) = NOWHERE when equipping char {}.", char_get_name(ch))

    for j in range(MAX_OBJ_AFFECT):
        a = obj.affected[j]
        affect_modify_ar(g, ch, a.location, a.modifier, a.specific, obj.bitvector, True)

    affect_total(g, ch)


def unequip_char(g: GameWorld, ch: char_data, pos: int) -> obj_data:
    if pos < 0 or pos >= NUM_WEARS or char_get_equipment(ch, pos) is None:
        raise AssertionError("unequip_char() of nothing (core_dump())")

    obj = char_get_equipment(ch, pos)
    assert obj is not None
    obj_set_worn_by(obj, None)
    obj_set_worn_on(obj, -1)

    if obj_get_type_flag(obj) == ITEM_ARMOR:
        char_set_armor(ch, char_get_armor(ch) - _apply_ac(ch, pos))

    if char_get_in_room(ch) is not None:
        if obj_get_type_flag(obj) == ITEM_LIGHT and obj_get_value(obj, VAL_LIGHT_HOURS):  # if light is ON
            room_set_light(g, char_get_in_room(ch), room_get_light(g, char_get_in_room(ch)) - 1)
    else:
        mud_log("SYSERR: IN_ROOM(ch) = NOWHERE when unequipping char {}.", char_get_name(ch))

    char_set_equipment(ch, pos, None)

    for j in range(MAX_OBJ_AFFECT):
        a = obj.affected[j]
        affect_modify_ar(g, ch, a.location, a.modifier, a.specific, obj.bitvector, False)

    affect_total(g, ch)
    return obj

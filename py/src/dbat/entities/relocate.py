"""Moving things about, as libs/dbat/src/entities/relocate.cpp: objects into and out of rooms, containers and
inventories, and on and off characters; characters into and out of rooms."""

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
    AffFlag,
    ContainerFlag,
    ExtraFlag,
    PlayerFlag,
    PrefFlag,
    RoomFlag,
    act_to,
)
from dbat.db.etc.auction import auc_load
from dbat.dg.dg_lookup import obj_by_id
from dbat.entities import Character, Object, ObjectTemplate
from dbat.entities.affect import affect_modify_ar, affect_total
from dbat.entities.character_utils import (
    char_by_id,
    char_get_name,
    char_is_evil,
    char_is_good,
    char_is_neutral,
    char_is_npc,
    getCurPL,
    getEffMaxPL,
    send_to_char,
)
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.game_world import game_now
from dbat.entities.objects import obj_get_vnum, read_object
from dbat.entities.room_utils import (
    room_contents_slot,
    room_get_dir_option,
    room_get_light,
    room_of,
    room_sect,
    room_set_light,
)
from dbat.net.messages import act, act_target, send_to_room
from dbat.structs import GameWorld, id_list, room_direction_data
from dbat.systems.class_ import invalid_class
from dbat.systems.races import invalid_race
from dbat.util.formatting import str_format
from dbat.util.log import mud_log
from dbat.vnum import obj_vnum, raw_or_none, room_vnum

__all__ = [
    "char_from_room",
    "char_to_room",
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
    "object_list_new_owner",
    "unequip_char",
]


def obj_get_posted_to(g: GameWorld, obj: Object) -> Object | None:
    """(object_utils.cpp)"""
    return obj_by_id(g, obj.posted_to_uid) if obj.posted_to_uid else None


def obj_set_posted_to(obj: Object, v: Object | None) -> None:
    """(object_utils.cpp)"""
    obj.posted_to_uid = v.id if v is not None else 0


def obj_get_exit(g: GameWorld, obj: Object, door: int) -> room_direction_data | None:
    """(object_utils.cpp)"""
    return room_get_dir_option(g, obj.in_room, door)


def obj_container_flags(obj: ObjectTemplate) -> ContainerFlag:
    """(object_utils.cpp)"""
    flags = ContainerFlag(0)
    flags = flags.with_word(0, obj.value[VAL_CONTAINER_FLAGS])
    return flags


def obj_set_container_flags(obj: ObjectTemplate, flags: ContainerFlag) -> None:
    """(object_utils.cpp)"""
    obj.value[VAL_CONTAINER_FLAGS] = flags.word(0)


def find_vehicle_by_vnum(g: GameWorld, vnum: obj_vnum) -> Object | None:
    """(systems/vehicles.cpp) A vehicle of that vnum lying in a room, if there is one."""
    for _, i in g.objects.visit():
        if i.type_flag == ITEM_VEHICLE and i.in_room is not None and obj_get_vnum(g, i) == vnum:
            return i
    return None


def _check_registered(g: GameWorld, obj: Object, where: str) -> None:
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


def obj_to_room(g: GameWorld, object_: Object | None, room: room_vnum | None) -> None:
    """Puts an object in a room."""
    if object_ is None or room_of(g, room) is None:
        mud_log(
            "SYSERR: Illegal value(s) passed to obj_to_room. (Room #{:d}, obj {})",
            raw_or_none(room),
            "(nil)" if object_ is None else "obj",
        )
        return
    assert room is not None
    if (
        has_flag(room_of(g, room), RoomFlag.GARDEN1) or has_flag(room_of(g, room), RoomFlag.GARDEN2)
    ) and object_.type_flag != ITEM_PLANT:
        from dbat.entities.extract import extract_obj

        send_to_room(
            g,
            room,
            str_format(
                "{} @wDisappears in a puff of smoke! It seems the room was designed to vaporize anything not plant "
                "related. Strange...@n\r\n",
                object_.short_description,
            ),
        )
        extract_obj(g, object_)
        return
    if room == room_vnum(80):
        auc_load(object_)
    _check_registered(g, object_, "obj_to_room")
    contents = room_contents_slot(g, room)
    assert contents is not None
    contents.add(object_.id)
    object_.in_room = room
    object_.carried_by = None
    object_.lload = game_now(g)
    vnum = obj_get_vnum(g, object_)
    if (
        object_.type_flag == ITEM_VEHICLE
        and ExtraFlag.UNBREAKABLE not in object_.extra_flags
        and _vnum_above(vnum, 19199)
    ):
        set_flag(object_, ExtraFlag.UNBREAKABLE, True)
    if (
        object_.type_flag == ITEM_HATCH
        and not _vnum_above(vnum, 19199)
        and (_vnum_between(vnum, 18800, 18999) or _vnum_between(vnum, 19100, 19199))
    ):
        hnum = obj_vnum(object_.value[(0)])
        house = read_object(g, hnum)
        obj_to_room(g, house, room_vnum(object_.value[(6)]))
        obj_set_container_flags(object_, obj_container_flags(object_) | ContainerFlag.CLOSED | ContainerFlag.LOCKED)
    if object_.type_flag == ITEM_HATCH and object_.value[(0)] > 1 and _vnum_above(vnum, 19199):
        vehicle = find_vehicle_by_vnum(g, obj_vnum(object_.value[VAL_HATCH_DEST]))
        if vehicle is None:
            if room_of(g, room_vnum(object_.value[(3)])) is not None:
                vehicle = read_object(g, obj_vnum(object_.value[(0)]))
                obj_to_room(g, vehicle, room_vnum(object_.value[(3)]))
                if object_.action_description:
                    if vehicle is None:
                        raise AssertionError("naming a vehicle with no prototype: the C++ dereferences null")
                    nick = nick2 = ""
                    vv = obj_get_vnum(g, vehicle)
                    if _vnum_between(vv, 46000, 46099):
                        nick = str_format("Saiyan Pod {}", object_.action_description)
                        nick2 = str_format(
                            "@wA @Ys@ya@Yi@yy@Ya@yn @Dp@Wo@Dd@w named @D(@C{}@D)@w", object_.action_description
                        )
                    elif _vnum_between(vv, 46100, 46199):
                        nick = str_format("EDI Xenofighter MK. II {}", object_.action_description)
                        nick2 = str_format(
                            "@wAn @YE@yD@YI @CX@ce@Wn@Do@Cf@ci@Wg@Dh@Wt@ce@Cr @RMK. II @wnamed @D(@C{}@D)@w",
                            object_.action_description,
                        )
                    nick3 = str_format("{} is resting here@w", nick2)
                    vehicle.name = nick
                    vehicle.short_description = nick2
                    vehicle.description = nick3
                obj_set_container_flags(
                    object_, obj_container_flags(object_) | ContainerFlag.CLOSED | ContainerFlag.LOCKED
                )
            else:
                mud_log("Hatch load: Hatch with no vehicle load room: #{:d}!", raw_or_none(obj_get_vnum(g, object_)))
    down = obj_get_exit(g, object_, 5)
    if down is not None and room_sect(g, object_.in_room) in (SECT_UNDERWATER, SECT_WATER_NOSWIM):
        act(g, "$p @Bsinks to deeper waters.@n", True, None, object_, None, act_target(act_to.room))
        numb = down.to_room
        obj_from_room(g, object_)
        obj_to_room(g, object_, numb)
    down = obj_get_exit(g, object_, 5)
    if (
        down is not None
        and room_sect(g, object_.in_room) == SECT_FLYING
        and (vnum is None or vnum.value < 80 or vnum.value > 83)
    ):
        act(g, "$p @Cfalls down.@n", True, None, object_, None, act_target(act_to.room))
        numb = down.to_room
        obj_from_room(g, object_)
        obj_to_room(g, object_, numb)
        if room_sect(g, object_.in_room) != SECT_FLYING:
            act(g, "$p @Cfalls down and smacks the ground.@n", True, None, object_, None, act_target(act_to.room))
    if object_.value[(0)] != 0 and vnum in (obj_vnum(16705), obj_vnum(16706), obj_vnum(16707)):
        object_.level = object_.value[(0)]
    if has_flag(room_of(g, room), RoomFlag.HOUSE):
        set_flag(room_of(g, room), RoomFlag.HOUSE_CRASH, True)


def obj_from_room(g: GameWorld, object_: Object | None) -> None:
    """Takes an object from a room."""
    if object_ is None or object_.in_room is None:
        mud_log(
            "SYSERR: NULL object ({}) or obj not in a room ({:d}) passed to obj_from_room",
            "(nil)" if object_ is None else "obj",
            raw_or_none(object_.in_room) if object_ is not None else -1,
        )
        return

    obj = obj_get_posted_to(g, object_)
    if obj is not None and object_.in_obj is None:
        if object_.posttype <= 0:
            text = str_format("{}@W shakes loose from {}@W.@n\r\n", obj.short_description, object_.short_description)
        else:
            text = str_format("{}@W comes loose from {}@W.@n\r\n", object_.short_description, obj.short_description)
        send_to_room(g, obj.in_room, text)
        obj_set_posted_to(obj, None)
        obj.posttype = 0
        obj_set_posted_to(object_, None)
        object_.posttype = 0

    contents = room_contents_slot(g, object_.in_room)
    assert contents is not None
    contents.remove(object_.id)

    if has_flag(room_of(g, object_.in_room), RoomFlag.HOUSE):
        set_flag(room_of(g, object_.in_room), RoomFlag.HOUSE_CRASH, True)
    object_.in_room = None


def obj_to_obj(g: GameWorld, obj: Object | None, obj_to: Object | None) -> None:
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
    obj.in_obj = obj_to

    # Only add weight to container, or back to carrier for non-eternal containers. Eternal means max capacity < 0
    in_obj = obj.in_obj
    assert in_obj is not None
    if in_obj.value[VAL_CONTAINER_CAPACITY] > 0:
        tmp_obj = in_obj
        while (outer := tmp_obj.in_obj) is not None:
            tmp_obj.weight = tmp_obj.weight + obj.weight
            tmp_obj = outer

        # top level object. Subtract weight from inventory if necessary.
        tmp_obj.weight = tmp_obj.weight + obj.weight
        carrier = tmp_obj.carried_by
        if carrier is not None:
            carrier.carry_weight = carrier.carry_weight + obj.weight
    if obj_to.in_room is not None and has_flag(room_of(g, obj_to.in_room), RoomFlag.HOUSE):
        set_flag(room_of(g, obj_to.in_room), RoomFlag.HOUSE_CRASH, True)


def obj_from_obj(g: GameWorld, obj: Object) -> None:
    """Removes an object from an object."""
    obj_from = obj.in_obj
    if obj_from is None:
        mud_log("SYSERR: ({}): trying to illegally extract obj from obj.", "relocate.cpp")
        return
    obj_from.contains.remove(obj.id)

    # Subtract weight from containers container. Only worry about weight for non-eternal containers. Eternal means
    # max capacity < 0
    if obj_from.value[VAL_CONTAINER_CAPACITY] > 0:
        temp = obj_from
        while (outer := temp.in_obj) is not None:
            temp.weight = temp.weight - obj.weight
            temp = outer

        # Subtract weight from char that carries the object
        temp.weight = temp.weight - obj.weight
        carrier = temp.carried_by
        if carrier is not None:
            carrier.carry_weight = carrier.carry_weight - obj.weight

    if obj_from.in_room is not None and has_flag(room_of(g, obj_from.in_room), RoomFlag.HOUSE):
        set_flag(room_of(g, obj_from.in_room), RoomFlag.HOUSE_CRASH, True)

    obj.in_obj = None


def obj_to_char(g: GameWorld, object_: Object | None, ch: Character | None) -> None:
    """Gives an object to a character."""
    if object_ is None or ch is None:
        mud_log("SYSERR: NULL obj ({}) or char ({}) passed to obj_to_char.", "obj", "ch")
        return
    _check_registered(g, object_, "obj_to_char")
    ch.carrying.add(object_.id)
    object_.carried_by = ch
    object_.in_room = None
    ch.carry_weight = ch.carry_weight + object_.weight
    ch.carry_items = ch.carry_items + 1
    if (ch.kaioken <= 0 and not has_flag(ch, AffFlag.METAMORPH)) and ExtraFlag.THROW not in object_.extra_flags:
        pass
    elif getCurPL(g, ch) > getEffMaxPL(g, ch):
        if ch.kaioken > 0:
            send_to_char(g, ch, "@RThe strain of the weight has reduced your kaioken somewhat!@n\n")
        elif has_flag(ch, AffFlag.METAMORPH):
            send_to_char(g, ch, "@RYour metamorphosis strains under the additional weight!@n\n")

    # set flag for crash-save system, but not on mobs!
    if object_.value[(0)] != 0 and obj_get_vnum(g, object_) in (
        obj_vnum(16705),
        obj_vnum(16706),
        obj_vnum(16707),
    ):
        object_.level = object_.value[(0)]
    if not char_is_npc(ch):
        set_flag(ch, PlayerFlag.CRASH, True)


def obj_weight_changed(g: GameWorld, obj: Object, change: int) -> None:
    outer = obj.in_obj
    while outer is not None:
        outer.weight = outer.weight + change
        obj = outer
        outer = outer.in_obj
    carrier = obj.carried_by
    if carrier is not None:
        carrier.carry_weight = carrier.carry_weight + change


def obj_from_char(g: GameWorld, object_: Object | None) -> None:
    """Takes an object from a character."""
    if object_ is None:
        mud_log("SYSERR: NULL object passed to obj_from_char.")
        return
    ch = object_.carried_by
    assert ch is not None
    ch.carrying.remove(object_.id)

    # set flag for crash-save system, but not on mobs!
    if not char_is_npc(ch):
        set_flag(ch, PlayerFlag.CRASH, True)

    ch.carry_weight = ch.carry_weight - object_.weight
    ch.carry_items = ch.carry_items - 1

    if object_.value[(0)] != 0 and obj_get_vnum(g, object_) in (
        obj_vnum(16705),
        obj_vnum(16706),
        obj_vnum(16707),
    ):
        object_.level = object_.value[(0)]

    object_.carried_by = None


def _apply_ac(ch: Character, eq_pos: int) -> int:
    """The effect of a piece of armor in position eq_pos."""
    obj = ch.equipment[eq_pos]
    if obj is None:
        raise AssertionError("apply_ac() of nothing (core_dump())")
    if obj.type_flag != ITEM_ARMOR:
        return 0
    return obj.value[VAL_ARMOR_APPLYAC]


def invalid_align(ch: Character, obj: Object) -> bool:
    if ExtraFlag.ANTI_EVIL in obj.extra_flags and char_is_evil(ch):
        return True
    if ExtraFlag.ANTI_GOOD in obj.extra_flags and char_is_good(ch):
        return True
    return ExtraFlag.ANTI_NEUTRAL in obj.extra_flags and char_is_neutral(ch)


def equip_char(g: GameWorld, ch: Character, obj: Object, pos: int) -> None:
    if pos < 0 or pos >= NUM_WEARS:
        raise AssertionError("equip_char() at no position (core_dump())")

    if ch.equipment[pos] is not None:
        mud_log("SYSERR: Char is already equipped: {}, {}", char_get_name(ch), obj.short_description)
        return
    if obj.carried_by is not None:
        mud_log("SYSERR: EQUIP: Obj is carried_by when equip.")
        return
    if obj.in_room is not None:
        mud_log("SYSERR: EQUIP: Obj is in_room when equip.")
        return
    if invalid_align(ch, obj) or invalid_class(ch, obj) or invalid_race(ch, obj):
        act(g, "You stop wearing $p as something prevents you.", False, ch, obj, None, act_target(act_to.actor))
        act(g, "$n stops wearing $p as something prevents $m.", False, ch, obj, None, act_target(act_to.room))
        # Changed to drop in inventory instead of the ground.
        obj_to_char(g, obj, ch)
        return

    ch.equipment[pos] = obj
    obj.worn_by = ch
    obj.worn_on = pos

    if obj.type_flag == ITEM_ARMOR:
        ch.armor = ch.armor + _apply_ac(ch, pos)

    if ch.in_room is not None:
        if obj.type_flag == ITEM_LIGHT and obj.value[VAL_LIGHT_HOURS]:  # if light is ON
            room_set_light(g, ch.in_room, room_get_light(g, ch.in_room) + 1)
    else:
        mud_log("SYSERR: IN_ROOM(ch) = NOWHERE when equipping char {}.", char_get_name(ch))

    for j in range(MAX_OBJ_AFFECT):
        a = obj.affected[j]
        affect_modify_ar(g, ch, a.location, a.modifier, a.specific, obj.bitvector, True)

    affect_total(g, ch)


def unequip_char(g: GameWorld, ch: Character, pos: int) -> Object:
    if pos < 0 or pos >= NUM_WEARS or ch.equipment[pos] is None:
        raise AssertionError("unequip_char() of nothing (core_dump())")

    obj = ch.equipment[pos]
    assert obj is not None
    obj.worn_by = None
    obj.worn_on = -1

    if obj.type_flag == ITEM_ARMOR:
        ch.armor = ch.armor - _apply_ac(ch, pos)

    if ch.in_room is not None:
        if obj.type_flag == ITEM_LIGHT and obj.value[VAL_LIGHT_HOURS]:  # if light is ON
            room_set_light(g, ch.in_room, room_get_light(g, ch.in_room) - 1)
    else:
        mud_log("SYSERR: IN_ROOM(ch) = NOWHERE when unequipping char {}.", char_get_name(ch))

    ch.equipment[pos] = None

    for j in range(MAX_OBJ_AFFECT):
        a = obj.affected[j]
        affect_modify_ar(g, ch, a.location, a.modifier, a.specific, obj.bitvector, False)

    affect_total(g, ch)
    return obj


def char_to_room(g: GameWorld, ch: Character | None, room: room_vnum | None) -> None:
    """Places a character in a room."""
    from dbat.systems.fight import stop_fighting

    if ch is None or room_of(g, room) is None:
        mud_log("SYSERR: Illegal value(s) passed to char_to_room. (Room: {:d} Ch: {}", raw_or_none(room), "ch")
        return
    if char_by_id(g, ch.id) is not ch:
        mud_log(
            "SYSERR: char_to_room: {} (id {:d}) isn't registered, so the room can't list them.",
            char_get_name(ch),
            ch.id,
        )
    r = room_of(g, room)
    assert r is not None
    r.people.add(ch.id)
    ch.in_room = room

    for i in range(NUM_WEARS):
        eq = ch.equipment[i]
        if eq is not None and eq.type_flag == ITEM_LIGHT and eq.value[VAL_LIGHT_HOURS]:
            room_set_light(g, room, room_get_light(g, room) + 1)

    if has_flag(ch, PlayerFlag.AURALIGHT):
        room_set_light(g, room, room_get_light(g, room) + 1)

    # Stop fighting now, if we left.
    foe = ch.fighting
    if foe is not None and ch.in_room != foe.in_room and not has_flag(ch, AffFlag.PURSUIT):
        stop_fighting(g, foe)
        stop_fighting(g, ch)
    if not char_is_npc(ch) and has_flag(ch, PrefFlag.ARENAWATCH):
        set_flag(ch, PrefFlag.ARENAWATCH, False)
        ch.arenawatch = -1


def char_from_room(g: GameWorld, ch: Character | None) -> None:
    """Moves a character out of their room."""
    from dbat.systems.fight import stop_fighting

    if ch is None or ch.in_room is None:
        mud_log("SYSERR: NULL character or NOWHERE in {}, char_from_room", "relocate.cpp")
        return
    if ch.fighting is not None and not has_flag(ch, AffFlag.PURSUIT):
        stop_fighting(g, ch)
    if has_flag(ch, AffFlag.PURSUIT) and ch.fighting is None:
        set_flag(ch, AffFlag.PURSUIT, False)

    for i in range(NUM_WEARS):
        eq = ch.equipment[i]
        if eq is not None and eq.type_flag == ITEM_LIGHT and eq.value[VAL_LIGHT_HOURS]:
            room_set_light(g, ch.in_room, room_get_light(g, ch.in_room) - 1)

    if has_flag(ch, PlayerFlag.AURALIGHT):
        room_set_light(g, ch.in_room, room_get_light(g, ch.in_room) - 1)

    r = room_of(g, ch.in_room)
    assert r is not None
    r.people.remove(ch.id)
    ch.in_room = None


def object_list_new_owner(g: GameWorld, list_: id_list, ch: Character | None) -> None:
    """Set all carried_by to point to new owner"""
    for id_ in list_.ids():
        obj = obj_by_id(g, id_)
        if obj is not None:
            object_list_new_owner(g, obj.contains, ch)
            obj.carried_by = ch

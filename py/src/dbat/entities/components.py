"""The entities' components (PYTHON_PORT.md §8.8): what holds things, and what can be somewhere.

  Inventory    what a character carries, a container holds, or lies in a room: iterated, added to, taken from
  Occupants    the characters in a room
  Followers    the characters following one
  Equipment    what a character wears, by position
  Placeable    what can be somewhere: an object (in a room, inventory or container, or worn) or a character (in a room)

A component is a view over the entity's own storage (its id lists, its worn list), made each time it's asked for:
the save files, the world audit and the copies made by value_semantics see only the fields. Every change to what an
entity holds, wears or where it is goes through these, so it is the place to tell a client (GMCP) about one later.

Iterating takes a snapshot of the members when the loop starts, then visits them in order, skipping any destroyed,
or no longer there, by its turn (iterate.hpp's rule): a loop may extract, move or create entities freely.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import TYPE_CHECKING, ClassVar, Protocol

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
from dbat.util.formatting import str_format
from dbat.util.log import mud_log
from dbat.vnum import obj_vnum, raw_or_none, room_vnum

if TYPE_CHECKING:
    from dbat.entities import Character, Object, Room
    from dbat.registry import id_list
    from dbat.structs import GameWorld

__all__ = [
    "CarriedInventory",
    "ContainerInventory",
    "EntityList",
    "Equipment",
    "Followers",
    "HasEquipment",
    "HasInventory",
    "HasOccupants",
    "Inventory",
    "Occupants",
    "Placeable",
    "RoomInventory",
    "character_leave",
    "character_to_room",
    "object_leave",
    "object_to_room",
    "place_of",
]

type obj_place = tuple[room_vnum | None, int, int, int]


def place_of(o: Object) -> obj_place:
    """Where an object is. An object is still in the list being walked if this hasn't changed."""
    return (
        o.in_room,
        o.carried_by.id if o.carried_by is not None else 0,
        o.worn_by.id if o.worn_by is not None else 0,
        o.in_obj.id if o.in_obj is not None else 0,
    )


class EntityList[T]:
    """The members of one container (an id list), found through the world: iterated newest first from a snapshot,
    each visited only if it still exists and is still where it was (still_here's key is unchanged)."""

    __slots__ = ("_ids", "_world")

    def __init__(self, world: GameWorld, ids: id_list) -> None:
        self._world = world
        self._ids = ids

    def _find(self, id_: int) -> T | None:
        raise NotImplementedError

    def _key(self, member: T) -> object:
        """What may not change for a member to still be visited."""
        return 0

    def _id_of(self, member: T) -> int:
        raise NotImplementedError

    def _walk(self, ids: list[int]) -> Iterator[T]:
        """The snapshot is taken now, as the walk is asked for (not when it's first stepped)."""
        entries: list[tuple[int, object]] = []
        for id_ in ids:
            m = self._find(id_)
            if m is not None:
                entries.append((id_, self._key(m)))
        return self._still_here(entries)

    def _still_here(self, entries: list[tuple[int, object]]) -> Iterator[T]:
        for id_, key in entries:
            m = self._find(id_)
            if m is not None and self._key(m) == key:
                yield m

    def __iter__(self) -> Iterator[T]:
        return self._walk(self._ids.ids())

    def starting_at(self, start: T | None) -> Iterator[T]:
        """The members from start on, newest first: what the old linked lists gave by following start."""
        if start is None:
            return iter(())
        start_id = self._id_of(start)
        ids = self._ids.ids()
        if start_id not in ids:
            return self._walk([start_id]) if self._starts_outside else iter(())
        return self._walk(ids[ids.index(start_id) :])

    _starts_outside: ClassVar[bool] = False

    def first(self) -> T | None:
        """The newest member, as the head of the old linked lists was, or None if there are none."""
        return self._find(self._ids.newest()) if self._ids else None

    def __len__(self) -> int:
        return len(self._ids)

    def __bool__(self) -> bool:
        return bool(self._ids)


class _ObjectList(EntityList["Object"]):
    __slots__ = ()
    _starts_outside = True  # obj_list_from(): a start that isn't a member is visited alone

    def _find(self, id_: int) -> Object | None:
        return self._world.objects.find(id_)

    def _id_of(self, member: Object) -> int:
        return member.id

    def _key(self, member: Object) -> object:
        return place_of(member)


class _CharacterList(EntityList["Character"]):
    __slots__ = ()

    def _find(self, id_: int) -> Character | None:
        return self._world.characters.find(id_)

    def _id_of(self, member: Character) -> int:
        return member.id


def _check_registered(g: GameWorld, obj: Object, where: str) -> None:
    """Containers list their members by id, so only a registered entity can be found in one."""
    from dbat.entities.objects import obj_get_vnum

    if g.objects.find(obj.id) is not obj:
        mud_log(
            "SYSERR: {}: object {:d} (id {:d}) isn't registered, so it can't be listed there.",
            where,
            raw_or_none(obj_get_vnum(g, obj)),
            obj.id,
        )


def _special_level(obj: Object) -> None:
    """The three objects whose level is their first value."""
    if obj.value[0] != 0 and obj.item_number in (obj_vnum(16705), obj_vnum(16706), obj_vnum(16707)):
        obj.level = obj.value[0]


class Inventory(_ObjectList):
    """Objects held by an owner. add() puts one in (it must be nowhere), remove() takes one out; each owner kind does
    what the C++'s obj_to_*() and obj_from_*() do."""

    __slots__ = ()

    def add(self, obj: Object | None) -> None:
        raise NotImplementedError

    def remove(self, obj: Object) -> None:
        raise NotImplementedError


class CarriedInventory(Inventory):
    """What a character carries (not what it wears)."""

    __slots__ = ("_owner",)

    def __init__(self, owner: Character) -> None:
        super().__init__(owner.world, owner.carrying)
        self._owner = owner

    def add(self, obj: Object | None) -> None:
        """obj_to_char()"""
        from dbat.entities.character_utils import char_is_npc, getCurPL, getEffMaxPL, send_to_char
        from dbat.entities.flags import has_flag, set_flag

        ch = self._owner
        g = self._world
        if obj is None:
            mud_log("SYSERR: NULL obj ({}) or char ({}) passed to obj_to_char.", "obj", "ch")
            return
        _check_registered(g, obj, "obj_to_char")
        ch.carrying.add(obj.id)
        obj.carried_by = ch
        obj.in_room = None
        ch.carry_weight = ch.carry_weight + obj.weight
        ch.carry_items = ch.carry_items + 1
        if (ch.kaioken <= 0 and not has_flag(ch, AffFlag.METAMORPH)) and ExtraFlag.THROW not in obj.extra_flags:
            pass
        elif getCurPL(g, ch) > getEffMaxPL(g, ch):
            if ch.kaioken > 0:
                send_to_char(g, ch, "@RThe strain of the weight has reduced your kaioken somewhat!@n\n")
            elif has_flag(ch, AffFlag.METAMORPH):
                send_to_char(g, ch, "@RYour metamorphosis strains under the additional weight!@n\n")
        # set flag for crash-save system, but not on mobs!
        _special_level(obj)
        if not char_is_npc(ch):
            set_flag(ch, PlayerFlag.CRASH, True)

    def remove(self, obj: Object) -> None:
        """obj_from_char()"""
        from dbat.entities.character_utils import char_is_npc
        from dbat.entities.flags import set_flag

        ch = self._owner
        ch.carrying.remove(obj.id)
        # set flag for crash-save system, but not on mobs!
        if not char_is_npc(ch):
            set_flag(ch, PlayerFlag.CRASH, True)
        ch.carry_weight = ch.carry_weight - obj.weight
        ch.carry_items = ch.carry_items - 1
        _special_level(obj)
        obj.carried_by = None


def _house_crash(g: GameWorld, room: room_vnum | None) -> None:
    """A house's room is saved again when what's in it changes."""
    from dbat.entities.flags import has_flag, set_flag
    from dbat.entities.room_utils import room_of

    if has_flag(room_of(g, room), RoomFlag.HOUSE):
        set_flag(room_of(g, room), RoomFlag.HOUSE_CRASH, True)


class ContainerInventory(Inventory):
    """What a container holds."""

    __slots__ = ("_owner",)

    def __init__(self, owner: Object) -> None:
        super().__init__(owner.world, owner.contains)
        self._owner = owner

    def add(self, obj: Object | None) -> None:
        """obj_to_obj()"""
        from dbat.entities.objects import obj_get_vnum

        obj_to = self._owner
        g = self._world
        if obj is None or obj is obj_to:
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
        if obj_to.value[VAL_CONTAINER_CAPACITY] > 0:
            tmp_obj = obj_to
            while (outer := tmp_obj.in_obj) is not None:
                tmp_obj.weight = tmp_obj.weight + obj.weight
                tmp_obj = outer
            # top level object. Subtract weight from inventory if necessary.
            tmp_obj.weight = tmp_obj.weight + obj.weight
            carrier = tmp_obj.carried_by
            if carrier is not None:
                carrier.carry_weight = carrier.carry_weight + obj.weight
        if obj_to.in_room is not None:
            _house_crash(g, obj_to.in_room)

    def remove(self, obj: Object) -> None:
        """obj_from_obj()"""
        obj_from = self._owner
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
        if obj_from.in_room is not None:
            _house_crash(self._world, obj_from.in_room)
        obj.in_obj = None


class RoomInventory(Inventory):
    """What lies in a room."""

    __slots__ = ("_owner",)

    def __init__(self, owner: Room) -> None:
        super().__init__(owner.world, owner.contents)
        self._owner = owner

    def add(self, obj: Object | None) -> None:
        """obj_to_room()"""
        object_to_room(self._world, obj, self._owner.number)

    def remove(self, obj: Object) -> None:
        """obj_from_room()"""
        from dbat.net.messages import send_to_room

        g = self._world
        posted = obj.posted_to
        if posted is not None and obj.in_obj is None:
            if obj.posttype <= 0:
                text = str_format("{}@W shakes loose from {}@W.@n\r\n", posted.short_description, obj.short_description)
            else:
                text = str_format("{}@W comes loose from {}@W.@n\r\n", obj.short_description, posted.short_description)
            send_to_room(g, posted.in_room, text)
            posted.posted_to = None
            posted.posttype = 0
            obj.posted_to = None
            obj.posttype = 0
        self._owner.contents.remove(obj.id)
        _house_crash(g, obj.in_room)
        obj.in_room = None


def _vnum_between(v: obj_vnum | None, lo: int, hi: int) -> bool:
    """lo <= v <= hi, as std::optional compares: none is below every vnum."""
    return v is not None and lo <= v.value <= hi


def _vnum_above(v: obj_vnum | None, n: int) -> bool:
    return v is not None and v.value > n


def object_to_room(g: GameWorld, obj: Object | None, room: room_vnum | None) -> None:
    """obj_to_room(): an object put in a room, with what a room does to what arrives (a garden vaporizes it, water
    sinks it, the sky drops it, a hatch brings its vehicle)."""
    from dbat.db.etc.auction import auc_load
    from dbat.entities.flags import has_flag, set_flag
    from dbat.entities.game_world import game_now
    from dbat.entities.objects import obj_get_vnum, read_object
    from dbat.entities.relocate import find_vehicle_by_vnum, obj_container_flags, obj_get_exit, obj_set_container_flags
    from dbat.entities.room_utils import room_of, room_sect
    from dbat.net.messages import act, act_target, send_to_room

    r = room_of(g, room)
    if obj is None or r is None:
        mud_log(
            "SYSERR: Illegal value(s) passed to obj_to_room. (Room #{:d}, obj {})",
            raw_or_none(room),
            "(nil)" if obj is None else "obj",
        )
        return
    assert room is not None
    if (has_flag(r, RoomFlag.GARDEN1) or has_flag(r, RoomFlag.GARDEN2)) and obj.type_flag != ITEM_PLANT:
        from dbat.entities.extract import extract_obj

        send_to_room(
            g,
            room,
            str_format(
                "{} @wDisappears in a puff of smoke! It seems the room was designed to vaporize anything not plant "
                "related. Strange...@n\r\n",
                obj.short_description,
            ),
        )
        extract_obj(g, obj)
        return
    if room == room_vnum(80):
        auc_load(obj)
    _check_registered(g, obj, "obj_to_room")
    r.contents.add(obj.id)
    obj.in_room = room
    obj.carried_by = None
    obj.lload = game_now(g)
    vnum = obj_get_vnum(g, obj)
    if obj.type_flag == ITEM_VEHICLE and ExtraFlag.UNBREAKABLE not in obj.extra_flags and _vnum_above(vnum, 19199):
        set_flag(obj, ExtraFlag.UNBREAKABLE, True)
    if (
        obj.type_flag == ITEM_HATCH
        and not _vnum_above(vnum, 19199)
        and (_vnum_between(vnum, 18800, 18999) or _vnum_between(vnum, 19100, 19199))
    ):
        house = read_object(g, obj_vnum(obj.value[0]))
        object_to_room(g, house, room_vnum(obj.value[6]))
        obj_set_container_flags(obj, obj_container_flags(obj) | ContainerFlag.CLOSED | ContainerFlag.LOCKED)
    if obj.type_flag == ITEM_HATCH and obj.value[0] > 1 and _vnum_above(vnum, 19199):
        vehicle = find_vehicle_by_vnum(g, obj_vnum(obj.value[VAL_HATCH_DEST]))
        if vehicle is None:
            if room_of(g, room_vnum(obj.value[3])) is not None:
                vehicle = read_object(g, obj_vnum(obj.value[0]))
                object_to_room(g, vehicle, room_vnum(obj.value[3]))
                if obj.action_description:
                    if vehicle is None:
                        raise AssertionError("naming a vehicle with no prototype: the C++ dereferences null")
                    nick = nick2 = ""
                    vv = obj_get_vnum(g, vehicle)
                    if _vnum_between(vv, 46000, 46099):
                        nick = str_format("Saiyan Pod {}", obj.action_description)
                        nick2 = str_format(
                            "@wA @Ys@ya@Yi@yy@Ya@yn @Dp@Wo@Dd@w named @D(@C{}@D)@w", obj.action_description
                        )
                    elif _vnum_between(vv, 46100, 46199):
                        nick = str_format("EDI Xenofighter MK. II {}", obj.action_description)
                        nick2 = str_format(
                            "@wAn @YE@yD@YI @CX@ce@Wn@Do@Cf@ci@Wg@Dh@Wt@ce@Cr @RMK. II @wnamed @D(@C{}@D)@w",
                            obj.action_description,
                        )
                    nick3 = str_format("{} is resting here@w", nick2)
                    vehicle.name = nick
                    vehicle.short_description = nick2
                    vehicle.description = nick3
                obj_set_container_flags(obj, obj_container_flags(obj) | ContainerFlag.CLOSED | ContainerFlag.LOCKED)
            else:
                mud_log("Hatch load: Hatch with no vehicle load room: #{:d}!", raw_or_none(obj_get_vnum(g, obj)))
    down = obj_get_exit(g, obj, 5)
    if down is not None and room_sect(g, obj.in_room) in (SECT_UNDERWATER, SECT_WATER_NOSWIM):
        act(g, "$p @Bsinks to deeper waters.@n", True, None, obj, None, act_target(act_to.room))
        numb = down.to_room
        r.inventory.remove(obj)
        object_to_room(g, obj, numb)
    down = obj_get_exit(g, obj, 5)
    if down is not None and room_sect(g, obj.in_room) == SECT_FLYING and (vnum is None or not 80 <= vnum.value <= 83):
        act(g, "$p @Cfalls down.@n", True, None, obj, None, act_target(act_to.room))
        numb = down.to_room
        here = room_of(g, obj.in_room)
        assert here is not None
        here.inventory.remove(obj)
        object_to_room(g, obj, numb)
        if room_sect(g, obj.in_room) != SECT_FLYING:
            act(g, "$p @Cfalls down and smacks the ground.@n", True, None, obj, None, act_target(act_to.room))
    _special_level(obj)
    _house_crash(g, room)


class Occupants(_CharacterList):
    """The characters in a room."""

    __slots__ = ("_owner",)

    def __init__(self, owner: Room) -> None:
        super().__init__(owner.world, owner.people)
        self._owner = owner

    def _key(self, member: Character) -> object:
        return member.in_room

    def add(self, ch: Character) -> None:
        """char_to_room(): ch, who is in no room, placed in this one."""
        character_to_room(self._world, ch, self._owner.number)


def character_to_room(g: GameWorld, ch: Character | None, room: room_vnum | None) -> None:
    """char_to_room()"""
    from dbat.entities.character_utils import char_get_name, char_is_npc
    from dbat.entities.flags import has_flag, set_flag
    from dbat.entities.room_utils import room_get_light, room_of, room_set_light
    from dbat.systems.fight import stop_fighting

    r = room_of(g, room)
    if ch is None or r is None:
        mud_log("SYSERR: Illegal value(s) passed to char_to_room. (Room: {:d} Ch: {}", raw_or_none(room), "ch")
        return
    if g.characters.find(ch.id) is not ch:
        mud_log(
            "SYSERR: char_to_room: {} (id {:d}) isn't registered, so the room can't list them.",
            char_get_name(ch),
            ch.id,
        )
    r.people.add(ch.id)
    ch.in_room = room
    for eq in ch.worn:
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


class Followers(_CharacterList):
    """The characters following one; one who has stopped following by their turn is passed over."""

    __slots__ = ()

    def __init__(self, leader: Character) -> None:
        super().__init__(leader.world, leader.follower_ids)

    def _key(self, member: Character) -> object:
        m = member.master
        return m.id if m is not None else 0


def _apply_ac(obj: Object) -> int:
    """The effect of a piece of armor."""
    return obj.value[VAL_ARMOR_APPLYAC] if obj.type_flag == ITEM_ARMOR else 0


class Equipment:
    """What a character wears, by position (NUM_WEARS of them): equipment[pos] is the object there, or None."""

    __slots__ = ("_owner",)

    def __init__(self, owner: Character) -> None:
        self._owner = owner

    def __getitem__(self, pos: int) -> Object | None:
        return self._owner.worn[pos]

    def __len__(self) -> int:
        return NUM_WEARS

    def __iter__(self) -> Iterator[Object]:
        """What is worn, in position order."""
        return (o for o in self._owner.worn if o is not None)

    def equip(self, obj: Object, pos: int) -> None:
        """equip_char(): obj, which must be nowhere, worn at pos; one the character can't wear goes to its
        inventory instead."""
        from dbat.entities.affect import affect_modify_ar, affect_total
        from dbat.entities.character_utils import char_get_name
        from dbat.entities.relocate import invalid_align
        from dbat.entities.room_utils import room_get_light, room_set_light
        from dbat.net.messages import act, act_target
        from dbat.systems.class_ import invalid_class
        from dbat.systems.races import invalid_race

        ch = self._owner
        g = ch.world
        if pos < 0 or pos >= NUM_WEARS:
            raise AssertionError("equip_char() at no position (core_dump())")
        if ch.worn[pos] is not None:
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
            ch.inventory.add(obj)
            return
        ch.worn[pos] = obj
        obj.worn_by = ch
        obj.worn_on = pos
        if obj.type_flag == ITEM_ARMOR:
            ch.armor = ch.armor + _apply_ac(obj)
        if ch.in_room is not None:
            if obj.type_flag == ITEM_LIGHT and obj.value[VAL_LIGHT_HOURS]:  # if light is ON
                room_set_light(g, ch.in_room, room_get_light(g, ch.in_room) + 1)
        else:
            mud_log("SYSERR: IN_ROOM(ch) = NOWHERE when equipping char {}.", char_get_name(ch))
        for j in range(MAX_OBJ_AFFECT):
            a = obj.affected[j]
            affect_modify_ar(g, ch, a.location, a.modifier, a.specific, obj.bitvector, True)
        affect_total(g, ch)

    def unequip(self, pos: int) -> Object:
        """unequip_char(): what is worn at pos, taken off (and then nowhere)."""
        from dbat.entities.affect import affect_modify_ar, affect_total
        from dbat.entities.character_utils import char_get_name
        from dbat.entities.room_utils import room_get_light, room_set_light

        ch = self._owner
        g = ch.world
        obj = ch.worn[pos] if 0 <= pos < NUM_WEARS else None
        if obj is None:
            raise AssertionError("unequip_char() of nothing (core_dump())")
        obj.worn_by = None
        obj.worn_on = -1
        if obj.type_flag == ITEM_ARMOR:
            ch.armor = ch.armor - _apply_ac(obj)
        if ch.in_room is not None:
            if obj.type_flag == ITEM_LIGHT and obj.value[VAL_LIGHT_HOURS]:  # if light is ON
                room_set_light(g, ch.in_room, room_get_light(g, ch.in_room) - 1)
        else:
            mud_log("SYSERR: IN_ROOM(ch) = NOWHERE when unequipping char {}.", char_get_name(ch))
        ch.worn[pos] = None
        for j in range(MAX_OBJ_AFFECT):
            a = obj.affected[j]
            affect_modify_ar(g, ch, a.location, a.modifier, a.specific, obj.bitvector, False)
        affect_total(g, ch)
        return obj


class HasInventory(Protocol):
    """Holds things: a character, a container, a room."""

    __slots__ = ()

    @property
    def inventory(self) -> Inventory: ...


class HasOccupants(Protocol):
    """Has characters in it: a room."""

    __slots__ = ()

    @property
    def occupants(self) -> Occupants: ...


class HasEquipment(Protocol):
    """Wears things: a character."""

    __slots__ = ()

    @property
    def equipment(self) -> Equipment: ...


class Placeable(Protocol):
    """Can be somewhere: an object (in a room, an inventory or a container, or worn) or a character (in a room)."""

    __slots__ = ()

    @property
    def room(self) -> Room | None:
        """The room it's in, or its carrier's, wearer's or container's."""
        ...

    def leave(self) -> None:
        """Out of wherever it is, and then nowhere."""
        ...


def character_leave(ch: Character) -> None:
    """char_from_room()"""
    from dbat.entities.flags import has_flag, set_flag
    from dbat.entities.room_utils import room_get_light, room_of, room_set_light
    from dbat.systems.fight import stop_fighting

    g = ch.world
    if ch.in_room is None:
        mud_log("SYSERR: NULL character or NOWHERE in {}, char_from_room", "relocate.cpp")
        return
    if ch.fighting is not None and not has_flag(ch, AffFlag.PURSUIT):
        stop_fighting(g, ch)
    if has_flag(ch, AffFlag.PURSUIT) and ch.fighting is None:
        set_flag(ch, AffFlag.PURSUIT, False)
    for eq in ch.worn:
        if eq is not None and eq.type_flag == ITEM_LIGHT and eq.value[VAL_LIGHT_HOURS]:
            room_set_light(g, ch.in_room, room_get_light(g, ch.in_room) - 1)
    if has_flag(ch, PlayerFlag.AURALIGHT):
        room_set_light(g, ch.in_room, room_get_light(g, ch.in_room) - 1)
    r = room_of(g, ch.in_room)
    assert r is not None
    r.people.remove(ch.id)
    ch.in_room = None


def object_leave(obj: Object) -> None:
    """Out of its carrier, container or room (the C++'s obj_from_char(), obj_from_obj(), obj_from_room()); worn
    objects come off with Equipment.unequip()."""
    if obj.carried_by is not None:
        obj.carried_by.inventory.remove(obj)
    elif obj.in_obj is not None:
        obj.in_obj.inventory.remove(obj)
    elif obj.in_room is not None:
        from dbat.entities.room_utils import room_of

        r = room_of(obj.world, obj.in_room)
        assert r is not None
        r.inventory.remove(obj)
    else:
        mud_log("SYSERR: NULL object ({}) or obj not in a room ({:d}) passed to obj_from_room", "obj", -1)

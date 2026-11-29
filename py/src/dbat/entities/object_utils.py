"""The object helpers of libs/dbat/src/entities/object_utils.cpp with logic in them (the simple accessors are
generated: dbat.entities.accessors)."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dbat.consts import (
    ITEM_ARMOR,
    ITEM_MONEY,
    ITEM_WEAPON,
    MATERIAL_GOLD,
    VAL_ALL_HEALTH,
    VAL_ALL_MAXHEALTH,
    VAL_ARMOR_APPLYAC,
    VAL_MONEY_SIZE,
    VAL_WEAPON_DAMDICE,
    VAL_WEAPON_DAMSIZE,
    aff_flag,
    container_flag,
    extra_flag,
    wear_flag,
)
from dbat.entities.accessors import (
    obj_get_in_room,
    obj_get_type_flag,
    obj_get_value,
    obj_set_cost,
    obj_set_type_flag,
    obj_set_value,
    obj_set_weight,
)
from dbat.flag_set import flag_set
from dbat.structs import GameWorld, extra_descr_data, obj_data, obj_spellbook_spell, obj_vnum
from dbat.util.cint import cdiv, int32, nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log
from dbat.util.rng import rand_number
from dbat.util.stringutils import CAP
lazy from dbat.entities.iterate import each_obj
lazy from dbat.entities.objects import obj_get_vnum
lazy from dbat.entities.relocate import obj_to_room
lazy from dbat.entities.room_utils import room_set_gravity
lazy from dbat.net.messages import send_to_room

__all__ = [
    "broken_update",
    "create_money",
    "is_better",
    "money_desc",
    "obj_aff_flagged",
    "obj_aff_set",
    "obj_container_flags",
    "obj_ex_description_slot",
    "obj_extra_flagged",
    "obj_extra_set",
    "obj_extra_toggle",
    "obj_get_sbinfo",
    "obj_get_spec",
    "obj_is_corpse",
    "obj_sana",
    "obj_val_flagged",
    "obj_wear_flagged",
    "obj_wear_set",
    "obj_wear_toggle",
    "randomize_eq",
    "wearable_obj",
]

_WEARABLE = (wear_flag.finger, wear_flag.neck, wear_flag.body, wear_flag.head, wear_flag.legs, wear_flag.feet,
             wear_flag.hands, wear_flag.arms, wear_flag.shield, wear_flag.about, wear_flag.waist, wear_flag.wrist,
             wear_flag.wield, wear_flag.eye, wear_flag.pack, wear_flag.sh, wear_flag.ear)  # fmt: skip


def wearable_obj(obj: obj_data) -> bool:
    return any(obj.wear_flags.test(f) for f in _WEARABLE)


def randomize_eq(g: GameWorld, obj: obj_data) -> None:
    """A mob's equipment's stat bonuses varied by a roll each, and maybe one or two added, and its slots."""
    if not wearable_obj(obj) or obj.extra_flags.test(extra_flag.norandom):
        return
    roll = rand_number(g, 2, 12)
    slot1 = slot2 = 1
    # which of the stats (1 strength, 2 agility, 3 intelligence, 4 wisdom, 5 constitution, 6 speed) it has
    has = [False] * 7
    for slot in range(6):
        stat = obj.affected[slot].location
        value = obj.affected[slot].modifier
        if 1 <= stat <= 6:  # the same for each stat
            if roll == 12:
                value += 3
            elif roll >= 9:
                value += 2
            elif roll >= 6:
                value += 1
            elif roll == 3:
                value -= 1
            elif roll <= 2:
                value -= 2
            if obj.level >= 80:
                if value <= 0:
                    value = 1
            elif obj.level >= 60 and value < 0:
                value = 0
            if value == 0:
                obj.affected[slot].location = 0
                obj.affected[slot].modifier = 0
            else:
                obj.affected[slot].modifier = value
                has[stat] = True
        elif stat == 0:
            if slot == 1:
                slot1 = 0
            elif slot == 2:
                slot2 = 0
        roll = rand_number(g, 2, 12)

    if slot1 == 0:
        # the first stat it hasn't got whose roll of 1 in 6 comes up
        for stat in range(1, 7):
            if not has[stat] and rand_number(g, 1, 6) == 1:
                has[stat] = True
                obj.affected[0].location = stat
                obj.affected[0].modifier = 1
                break
    if slot2 == 0 and roll >= 10:
        for stat in range(1, 7):  # quirk: what it adds here isn't counted as had
            if not has[stat] and rand_number(g, 1, 6) == 1:
                obj.affected[1].location = stat
                obj.affected[1].modifier = 1
                break
    dice = rand_number(g, 2, 12)
    if dice >= 10:
        obj.extra_flags.set(extra_flag.slot2, True)
    elif dice >= 7:
        obj.extra_flags.set(extra_flag.slot1, True)


def obj_sana(obj: obj_data) -> str:
    """The article for obj's name: "an" before a vowel (quirk: and for no name, where strchr() found its '\\0')."""
    first = obj.name[0] if obj.name else "\0"
    return "an" if first == "\0" or first in "aeiouAEIOU" else "a"


def obj_extra_set(obj: obj_data, flag: extra_flag, on: bool) -> None:
    obj.extra_flags.set(flag, on)


def obj_aff_set(obj: obj_data, flag: aff_flag, on: bool) -> None:
    obj.bitvector.set(flag, on)


def obj_extra_flagged(obj: obj_data, flag: extra_flag) -> bool:
    return obj.extra_flags.test(flag)


def obj_get_sbinfo(obj: obj_data) -> list[obj_spellbook_spell] | None:
    return obj.sbinfo


def obj_is_corpse(obj: obj_data) -> bool:
    from dbat.consts import ITEM_CONTAINER, VAL_CONTAINER_CORPSE

    return obj.type_flag == ITEM_CONTAINER and obj.value[VAL_CONTAINER_CORPSE] == 1


def obj_container_flags(obj: obj_data) -> flag_set[container_flag]:
    """VAL_CONTAINER_FLAGS's value as container flags."""
    from dbat.consts import VAL_CONTAINER_FLAGS
    from dbat.util.cint import uint32

    flags = flag_set(container_flag)
    flags.set_word(0, uint32(obj.value[VAL_CONTAINER_FLAGS]))
    return flags


def obj_val_flagged(obj: obj_data, flag: container_flag) -> bool:
    return obj_container_flags(obj).test(flag)


def obj_aff_flagged(obj: obj_data, flag: aff_flag) -> bool:
    return obj.bitvector.test(flag)


def obj_wear_flagged(obj: obj_data, part: wear_flag) -> bool:
    return obj.wear_flags.test(part)


# The words for a pile of money, by how much it is at most
_PILES: tuple[tuple[int, str], ...] = (
    (1, "a single zenni"),
    (10, "a tiny pile of zenni"),
    (20, "a handful of zenni"),
    (75, "a little pile of zenni"),
    (150, "a small pile of zenni"),
    (250, "a pile of zenni"),
    (500, "a big pile of zenni"),
    (1000, "a large heap of zenni"),
    (5000, "a huge mound of zenni"),
    (10000, "an enormous mound of zenni"),
    (15000, "a small mountain of zenni"),
    (20000, "a mountain of zenni"),
    (25000, "a huge mountain of zenni"),
    (50000, "an enormous mountain of zenni"),
)


def money_desc(amount: int) -> str:
    if amount <= 0:
        mud_log("SYSERR: Try to create negative or 0 money ({:d}).", amount)
        return ""  # every caller has checked amount > 0 already
    return next((desc for limit, desc in _PILES if amount <= limit), "an absolutely colossal mountain of zenni")


def create_money(g: GameWorld, amount: int) -> obj_data | None:
    """A pile of so much money, made from nothing (no prototype)."""
    from dbat.entities.objects import create_obj

    if amount <= 0:
        mud_log("SYSERR: Try to create negative or 0 money. ({:d})", amount)
        return None
    obj = create_obj(g)
    descr = extra_descr_data()

    obj.name = "zenni money"
    descr.keyword = "zenni money"
    if amount == 1:
        obj.short_description = "a single zenni"
        obj.description = "One miserable zenni is lying here"
        descr.description = "It's just one miserable little zenni."
    else:
        obj.short_description = money_desc(amount)
        obj.description = CAP(str_format("{} is lying here", money_desc(amount)))
        if amount < 10:
            descr.description = str_format("There is {:d} zenni.", amount)
        elif amount < 100:
            descr.description = str_format("There is about {:d} zenni.", 10 * cdiv(amount, 10))
        elif amount < 1000:
            descr.description = str_format("It looks to be about {:d} zenni.", 100 * cdiv(amount, 100))
        elif amount < 100000:
            descr.description = str_format(
                "You guess there is, maybe, {:d} zenni.",
                1000 * (cdiv(amount, 1000) + rand_number(g, 0, cdiv(amount, 1000))),
            )
        else:
            descr.description = "There are is LOT of zenni."

    obj.ex_description = [descr]
    obj_set_type_flag(obj, ITEM_MONEY)
    obj_set_value(obj, 7, MATERIAL_GOLD)
    obj_set_value(obj, VAL_ALL_MAXHEALTH, 100)
    obj_set_value(obj, VAL_ALL_HEALTH, 100)
    obj.wear_flags = flag_set(wear_flag)
    obj_wear_set(obj, wear_flag.take, True)
    obj_set_value(obj, VAL_MONEY_SIZE, amount)
    obj_set_cost(obj, amount)
    obj.item_number = None
    return obj


def obj_wear_set(obj: obj_data, part: wear_flag, on: bool) -> None:
    obj.wear_flags.set(part, on)


def is_better(obj: obj_data, obj2: obj_data) -> bool:
    """Whether obj is better armour (by its AC) or a better weapon (by its dice) than obj2."""
    value1 = value2 = 0
    if obj_get_type_flag(obj) == ITEM_ARMOR:
        value1 = obj_get_value(obj, VAL_ARMOR_APPLYAC)
        value2 = obj_get_value(obj2, VAL_ARMOR_APPLYAC)
    elif obj_get_type_flag(obj) == ITEM_WEAPON:
        value1 = int32((1 + obj_get_value(obj, VAL_WEAPON_DAMSIZE)) * obj_get_value(obj, VAL_WEAPON_DAMDICE))
        value2 = int32((1 + obj_get_value(obj2, VAL_WEAPON_DAMSIZE)) * obj_get_value(obj2, VAL_WEAPON_DAMDICE))
    return value1 > value2


def obj_get_spec(g: GameWorld, obj: obj_data) -> object | None:
    """The special procedure of obj's prototype, if it has one."""
    from dbat.entities.objects import obj_index_of, obj_proto_of

    if obj_proto_of(g, obj.item_number) is None:
        return None
    ix = obj_index_of(g, obj.item_number)
    return ix.func if ix is not None else None


def obj_extra_toggle(obj: obj_data, flag: extra_flag) -> bool:
    obj.extra_flags.toggle(flag)
    return obj.extra_flags.test(flag)


def obj_ex_description_slot(obj: obj_data) -> list[extra_descr_data]:
    """The object's extra descriptions, the list itself."""
    return obj.ex_description


_RAND_GRAVITY = (0, 10, 20, 30, 40, 50, 100, 200, 300, 400, 500, 1000, 5000, 10000)


def broken_update(g: GameWorld) -> None:
    """(object_systems.cpp) Broken gravity generators and ATMs on the ground misbehave.
    quirk: once a generator's gravity changes, every generator after it in the pass changes too"""
    dice = rand_number(g, 2, 12)
    grav_change = False
    for k in each_obj(g):
        if k.carried_by is not None:
            continue
        if rand_number(g, 1, 2) == 2:
            continue
        health = obj_get_value(k, VAL_ALL_HEALTH)  # Indicated the health of the object in question
        here = obj_get_in_room(k)

        if obj_get_vnum(g, k) == obj_vnum(11):  # Gravity Generator
            grav_roll = rand_number(g, 0, 13)
            if (
                health <= 10
                or (health <= 40 and dice <= 8)
                or (health <= 80 and dice <= 5)
                or (health <= 99 and dice <= 3)
            ):
                grav_change = True
            if grav_change and here is not None:
                room_set_gravity(g, here, _RAND_GRAVITY[grav_roll])
                obj_set_weight(k, _RAND_GRAVITY[grav_roll])
                send_to_room(g, here, "@RThe gravity generator malfunctions! The gravity level has changed!@n\r\n")

        if obj_get_vnum(g, k) == obj_vnum(3034) and here is not None:  # ATM
            if health <= 10:
                send_to_room(
                    g,
                    here,
                    "@RThe ATM machine shoots smoking bills from its money slot. The bills burn up as they float through the air!@n\r\n",
                )
            elif health <= 40 and dice <= 8:
                send_to_room(g, here, "@RGibberish flashes across the cracked ATM info screen.@n\r\n")
            elif health <= 80 and dice == 4:
                send_to_room(
                    g, here, "@GThe damaged ATM spits out some money while flashing ERROR on its screen!@n\r\n"
                )
                money = create_money(g, rand_number(g, 1, 30))
                obj_to_room(g, nn(money), here)
            elif health <= 99 and dice < 4:
                send_to_room(g, here, "@RThe ATM machine emits a loud grinding sound from inside.@n\r\n")

        dice = rand_number(g, 2, 12)  # Reset the dice


def obj_wear_toggle(obj: obj_data, flag: wear_flag) -> bool:
    obj.wear_flags.toggle(flag)
    return obj.wear_flags.test(flag)

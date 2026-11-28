"""The object helpers of libs/dbat/src/entities/object_utils.cpp with logic in them (the simple accessors are
generated: dbat.entities.accessors)."""

from __future__ import annotations

from dbat.consts import aff_flag, container_flag, extra_flag, wear_flag
from dbat.flag_set import flag_set
from dbat.structs import GameWorld, obj_data, obj_spellbook_spell
from dbat.util.rng import rand_number

__all__ = [
    "obj_aff_flagged",
    "obj_aff_set",
    "obj_container_flags",
    "obj_extra_flagged",
    "obj_extra_set",
    "obj_get_sbinfo",
    "obj_is_corpse",
    "obj_sana",
    "obj_val_flagged",
    "obj_wear_flagged",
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

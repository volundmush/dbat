"""Item commands, as libs/dbat/src/commands/act.item.cpp: so far the naming of drink containers, which loading rent
files uses, and counting what a house room holds. (The commands themselves are P5e.)"""

from __future__ import annotations

from dbat.consts import (
    ITEM_CONTAINER,
    ITEM_DRINKCON,
    ITEM_FOUNTAIN,
    NUM_LIQ_TYPES,
    VAL_DRINKCON_LIQUID,
    drinknames,
    extra_flag,
    room_flag,
)
from dbat.entities.accessors import obj_get_type_flag, obj_get_value, obj_set_name
from dbat.entities.iterate import obj_contents, room_contents
from dbat.entities.room_utils import room_flagged
from dbat.structs import GameWorld, char_data, obj_data
from dbat.systems.search import isname
from dbat.util.formatting import str_format
from dbat.util.stringutils import str_eq_nocase

__all__ = ["check_insidebag", "check_saveroom_count", "name_from_drinkcon", "name_to_drinkcon"]


def name_from_drinkcon(g: GameWorld, obj: obj_data | None) -> None:
    if obj is None or obj_get_type_flag(obj) not in (ITEM_DRINKCON, ITEM_FOUNTAIN):
        return
    liquid_n = obj_get_value(obj, VAL_DRINKCON_LIQUID)
    if liquid_n < 0 or liquid_n >= NUM_LIQ_TYPES:
        return
    liquid = drinknames[liquid_n]
    if not isname(liquid, obj.name):
        return

    # The name without its words that start with the liquid's name (quirk: a longer word such as "waterskin" goes
    # too), a space between those kept; a space at the very start is passed over
    name = obj.name
    kept = ""
    at = 0
    for word in name.split(" "):
        here = at
        at += len(word) + 1
        if here == 0 and name.startswith(" "):
            continue
        if str_eq_nocase(name[here : here + len(liquid)], liquid):
            continue
        if kept:
            kept += " "
        kept += word

    obj_set_name(obj, kept)


def name_to_drinkcon(g: GameWorld, obj: obj_data | None, type_: int) -> None:
    if obj is None or obj_get_type_flag(obj) not in (ITEM_DRINKCON, ITEM_FOUNTAIN):
        return
    if type_ < 0 or type_ >= NUM_LIQ_TYPES:
        return
    obj_set_name(obj, str_format("{} {}", obj.name, drinknames[type_]))


def check_insidebag(g: GameWorld, cont: obj_data, mult: float) -> int:
    """What a container counts for, inside: each thing, and those inside containers, times mult (truncated, as the
    C++'s int keeps it), and each container inside once more."""
    count = 0
    containers = 0
    for inside in obj_contents(g, cont):
        count += 1
        if inside.type_flag == ITEM_CONTAINER:
            count += check_insidebag(g, inside, mult)
            containers += 1
    count = int(count * mult)
    return count + containers


def check_saveroom_count(g: GameWorld, ch: char_data, cont: obj_data | None) -> int:
    """How many things ch's house room holds (and cont, if it is to go there too)."""
    room = ch.in_room
    if room is None or not room_flagged(g, room, room_flag.house):
        return 0
    count = 0
    for obj in room_contents(g, room):
        count += 1
        if not obj.extra_flags.test(extra_flag.cardcase):
            count += check_insidebag(g, obj, 0.5)
    if cont is not None:
        if not cont.extra_flags.test(extra_flag.cardcase):
            count += check_insidebag(g, cont, 0.5)
        count += 1
    return count

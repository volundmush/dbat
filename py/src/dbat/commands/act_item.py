"""Item commands, as libs/dbat/src/commands/act.item.cpp: so far the naming of drink containers, which loading rent
files uses. (The commands themselves are P5.)"""

from __future__ import annotations

from dbat.consts import ITEM_DRINKCON, ITEM_FOUNTAIN, NUM_LIQ_TYPES, VAL_DRINKCON_LIQUID, drinknames
from dbat.entities.accessors import obj_get_type_flag, obj_get_value, obj_set_name
from dbat.structs import GameWorld, obj_data
from dbat.systems.search import isname
from dbat.util.formatting import str_format
from dbat.util.stringutils import str_eq_nocase

__all__ = ["name_from_drinkcon", "name_to_drinkcon"]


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

"""Item commands, as libs/dbat/src/commands/act.item.cpp: so far the naming of drink containers, which loading rent
files uses, and counting what a house room holds. (The commands themselves are P5e.)"""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dbat.consts import (
    ITEM_CONTAINER,
    ITEM_DRINKCON,
    ITEM_FOUNTAIN,
    NUM_LIQ_TYPES,
    VAL_DRINKCON_LIQUID,
    WEAR_ABOUT,
    WEAR_ARMS,
    WEAR_BACKPACK,
    WEAR_BODY,
    WEAR_EAR_R,
    WEAR_EYE,
    WEAR_FEET,
    WEAR_FINGER_R,
    WEAR_HANDS,
    WEAR_HEAD,
    WEAR_LEGS,
    WEAR_NECK_1,
    WEAR_SH,
    WEAR_WAIST,
    WEAR_WIELD2,
    WEAR_WRIST_R,
    drinknames,
    extra_flag,
    room_flag,
    wear_flag,
)
from dbat.entities.accessors import obj_get_type_flag, obj_get_value, obj_set_name
from dbat.entities.character_utils import char_body_flagged, send_to_char
from dbat.entities.iterate import obj_contents, room_contents
from dbat.entities.object_utils import obj_wear_flagged
from dbat.entities.room_utils import room_flagged
from dbat.structs import GameWorld, char_data, obj_data
from dbat.systems.search import isname
from dbat.util.ctype import lower
from dbat.util.formatting import str_format
from dbat.util.stringutils import search_block, str_eq_nocase

__all__ = [
    "check_insidebag",
    "check_saveroom_count",
    "find_eq_pos",
    "name_from_drinkcon",
    "name_to_drinkcon",
]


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


# The words for the places a thing can be worn, as wear names them: by WEAR_*
_WEAR_KEYWORDS = (
    "!RESERVED!", "finger", "!RESERVED!", "neck", "!RESERVED!", "body", "head", "legs", "feet", "hands", "arms", "shield",
    "about", "waist", "wrist", "!RESERVED!", "!RESERVED!", "!RESERVED!", "back", "ear", "\r!RESERVED!", "shoulders", "scouter",
)  # fmt: skip

# Where a thing goes when no place is named: the first of these its wear flags and the body allow
_NATURAL_PLACES: tuple[tuple[wear_flag, int], ...] = (
    (wear_flag.finger, WEAR_FINGER_R),
    (wear_flag.neck, WEAR_NECK_1),
    (wear_flag.body, WEAR_BODY),
    (wear_flag.head, WEAR_HEAD),
    (wear_flag.legs, WEAR_LEGS),
    (wear_flag.feet, WEAR_FEET),
    (wear_flag.hands, WEAR_HANDS),
    (wear_flag.arms, WEAR_ARMS),
    (wear_flag.shield, WEAR_WIELD2),
    (wear_flag.about, WEAR_ABOUT),
    (wear_flag.waist, WEAR_WAIST),
    (wear_flag.wrist, WEAR_WRIST_R),
    (wear_flag.hold, WEAR_WIELD2),
    (wear_flag.pack, WEAR_BACKPACK),
    (wear_flag.ear, WEAR_EAR_R),
    (wear_flag.sh, WEAR_SH),
    (wear_flag.eye, WEAR_EYE),
)


def find_eq_pos(g: GameWorld, ch: char_data, obj: obj_data, arg: str) -> int:
    """Where obj would be worn: at the place named, or else the first its flags and ch's body allow; -1 for none."""
    if not arg:
        return next(
            (where for flag, where in _NATURAL_PLACES if obj_wear_flagged(obj, flag) and char_body_flagged(ch, where)),
            -1,
        )
    where = search_block(arg, _WEAR_KEYWORDS, False)
    if where < 0:
        # lowercased, unless it starts with '!' (which search_block() refuses before lowercasing)
        said = arg if arg[:1] == "!" else lower(arg)
        send_to_char(g, ch, "'{}'?  What part of your body is THAT?\r\n", said)
    return where

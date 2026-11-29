"""Crafting, fishing and cooking, as libs/dbat/src/commands/misc/crafting.cpp: restring, fish (and fish_update, the
heartbeat's fishing), extract (ink), runic, resize, bury (dig), silk, cook, feed and spoil; valid_silk.

Restringing opens the custom object editor, which raises until the OLC menus are ported (P6); feeding a senzu casts
its spell, which raises until the spells are (P5h)."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dataclasses import dataclass

from dbat.commands.act_item import do_get
from dbat.commands.cmdargs import find_carried, find_char, find_in_room, reject
from dbat.commands.command import ported
from dbat.commands.misc.songs import grouped_with
from dbat.consts import (
    BONUS_RECIPE,
    FISH_BITE,
    FISH_HOOKED,
    FISH_NOFISH,
    FISH_REELING,
    ITEM_FISHBAIT,
    ITEM_FISHPOLE,
    ITEM_OTHER,
    ITEM_POTION,
    MEAL_APPLEPLUM,
    MEAL_BEST_FISH,
    MEAL_BREAD,
    MEAL_CARAMBOLA_BREAD,
    MEAL_CHILI_SOUP,
    MEAL_COOKED_RICE,
    MEAL_FBERRY_MUFFIN,
    MEAL_GOOD_FISH,
    MEAL_GREAT_FISH,
    MEAL_MEAT_STEW,
    MEAL_NORM_FISH,
    MEAL_POTATO_SOUP,
    MEAL_SALAD,
    MEAL_STEAK,
    MEAL_SUSHI,
    MEAL_TOMATO_SOUP,
    MEAL_VEGETABLE_SOUP,
    PULSE_2SEC,
    PULSE_3SEC,
    PULSE_4SEC,
    RCP_APPLEPLUM,
    RCP_BLACKBASS,
    RCP_BLUECATFISH,
    RCP_CARAMBOLA,
    RCP_CARROT,
    RCP_CHILIPEPPER,
    RCP_COBIA,
    RCP_CUCUMBER,
    RCP_FLOUNDER,
    RCP_FLOUR,
    RCP_FROZENBERRY,
    RCP_GARLIC,
    RCP_GRAVELREBOI,
    RCP_GREENBEAN,
    RCP_GUSBLAT,
    RCP_LETTUCE,
    RCP_NARRI,
    RCP_NORMAL_MEAT,
    RCP_ONION,
    RCP_POTATO,
    RCP_REPEEIL,
    RCP_RICE,
    RCP_SHADEEEL,
    RCP_SHADOWFISH,
    RCP_SILVEREEL,
    RCP_SILVERTROUT,
    RCP_STRIPEDBASS,
    RCP_TAMBOR,
    RCP_TOMATO,
    RCP_VALBISH,
    RCP_VOOSPIKE,
    SECT_DESERT,
    SECT_FIELD,
    SECT_FOREST,
    SECT_HILLS,
    SECT_MOUNTAIN,
    SIZE_MEDIUM,
    SIZE_SMALL,
    SKILL_BUILD,
    SKILL_COOKING,
    SKILL_EXTRACT,
    SKILL_HEELDROP,
    SKILL_KNEE,
    SKILL_PUNCH,
    SKILL_RUNIC,
    SKILL_SBC,
    SKILL_SILK,
    SKILL_SLAM,
    TYPE_HIT,
    TYPE_PIERCE,
    TYPE_SLASH,
    TYPE_STAB,
    VAL_CORPSE_HEAD,
    VAL_FOOD_EXPBONUS,
    VAL_FOOD_PSBONUS,
    VAL_MATURITY,
    VAL_MAXMATURE,
    VAL_WEAPON_DAMTYPE,
    WEAR_WIELD1,
    WEAR_WIELD2,
    act_to,
    aff_flag,
    extra_flag,
    find_flag,
    player_flag,
    room_flag,
    wear_flag,
)
from dbat.entities.accessors import (
    char_get_absorbby,
    char_get_absorbing,
    char_get_accuracy,
    char_get_accuracy_mod,
    char_get_aff_abils_intel,
    char_get_bonuses,
    char_get_desc,
    char_get_equipment,
    char_get_fighting,
    char_get_fishstate,
    char_get_gold,
    char_get_grappled,
    char_get_grappling,
    char_get_in_room,
    char_get_practice_points,
    char_set_accuracy_mod,
    char_set_fishstate,
    char_set_practice_points,
    char_set_wait,
    obj_get_cost,
    obj_get_name,
    obj_get_size,
    obj_get_type_flag,
    obj_get_value,
    obj_get_weight,
    obj_set_cost,
    obj_set_cost_per_day,
    obj_set_description,
    obj_set_in_room,
    obj_set_item_number,
    obj_set_level,
    obj_set_name,
    obj_set_short_description,
    obj_set_size,
    obj_set_type_flag,
    obj_set_value,
    obj_set_weight,
)
from dbat.entities.character_utils import (
    assign_affect,
    char_aff_flagged,
    char_get_level,
    char_get_skill,
    char_has_arms,
    char_is_android,
    char_is_hoshijin,
    char_is_kurzak,
    char_is_npc,
    char_plr_flagged,
    char_plr_set,
    decCurKI,
    decCurST,
    getCurKI,
    getCurST,
    getMaxKI,
    getMaxST,
    improve_skill,
    know_skill,
    reveal_hiding,
    send_to_char,
    send_to_imm,
)
from dbat.entities.extract import extract_obj
from dbat.entities.iterate import char_inventory, each_char, room_contents
from dbat.entities.object_utils import obj_extra_flagged, obj_extra_set, obj_wear_set, wearable_obj
from dbat.entities.objects import add_unique_id, create_obj, obj_get_vnum, read_object
from dbat.entities.relocate import obj_from_char, obj_from_room, obj_to_char, obj_to_room
from dbat.entities.room_utils import cook_element, room_flagged, room_sect
from dbat.net.messages import act, act_msgs, act_target, act_triple
from dbat.structs import GameWorld, char_data, obj_data, obj_vnum, room_vnum
from dbat.systems.search import search_target
from dbat.systems.spell_parser import mag_objectmagic
from dbat.util.args import take_arg, take_word
from dbat.util.cint import cdiv, nn
from dbat.util.formatting import str_format
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import add_commas, parse_int, search_replace, str_eq_nocase, trim
from dbat.vnum import opt_gt, opt_lt
lazy from dbat.olc.obj_edit import start_restring

__all__ = [
    "do_bury",
    "do_cook",
    "do_extract",
    "do_feed",
    "do_fish",
    "do_resize",
    "do_restring",
    "do_runic",
    "do_silk",
    "do_spoil",
    "fish_update",
    "valid_silk",
]

# ---- fishing ----

_NO_POLE = "You are not holding a fishing pole.\r\n"
_NOT_POLE = "You do not have a fishing pole in your hand!\r\n"
_NOT_EVEN = "You are not even fishing!\r\n"


def _has_pole(ch: char_data) -> bool:
    pole = char_get_equipment(ch, WEAR_WIELD2)
    return pole is not None and obj_get_type_flag(pole) == ITEM_FISHPOLE


def _stop_fishing(ch: char_data) -> None:
    char_plr_set(ch, player_flag.fishing, False)
    char_set_accuracy_mod(ch, 0)
    char_set_fishstate(ch, FISH_NOFISH)


# Where fish of which kinds are caught: four kinds from first, from the most common up (fresh, planet, first)
_FISHING_WATERS = (
    (True, room_flag.earth, 1000),
    (True, room_flag.aether, 1012),
    (False, room_flag.earth, 1004),
    (False, room_flag.namek, 1008),
)


def _catch_fish(g: GameWorld, ch: char_data, quality: int) -> None:
    here = char_get_in_room(ch)
    fresh = room_flagged(g, here, room_flag.fishfresh)
    num = 1000
    first = next(
        (first for w_fresh, planet, first in _FISHING_WATERS if w_fresh == fresh and room_flagged(g, here, planet)),
        None,
    )
    if first is not None:
        roll = rand_number(g, 1, 10)
        num = first + (0 if roll <= 4 else 1 if roll <= 7 else 2 if roll <= 9 else 3)

    fish = read_object(g, obj_vnum(num))
    if fish is None:
        send_to_imm(g, "Error: Fish success with no fish! Report to Iovan!\r\n")
        return
    act(
        g,
        "@CYou manage to pull a $p@C from the water and onto the ground in front of you!@n",
        True,
        ch,
        fish,
        None,
        act_target(act_to.actor),
    )
    act(
        g,
        "@c$n@C manages to pull a $p@C from the water and onto the ground in front of $m!@n",
        True,
        ch,
        fish,
        None,
        act_target(act_to.room),
    )

    if quality <= 0 and rand_number(g, 1, 20) >= 17:
        quality += rand_number(g, 2, 7)
    pole = nn(char_get_equipment(ch, WEAR_WIELD2))
    if obj_get_value(pole, 0) * 2 >= axion_dice(g, 0):
        quality += 2
    elif obj_get_value(pole, 0) >= axion_dice(g, 0):
        quality += 1

    if quality <= 1:
        weight = rand_number(g, 0, 2)
    elif quality <= 3:
        weight = rand_number(g, 3, 4)
        obj_set_cost(fish, int(obj_get_cost(fish) + (obj_get_cost(fish) * 0.20)))
        obj_set_value(fish, 0, obj_get_value(fish, 0) + 1)
    elif quality <= 6:
        weight = rand_number(g, 5, 9)
        obj_set_cost(fish, int(obj_get_cost(fish) + (obj_get_cost(fish) * 0.5)))
        obj_set_value(fish, 0, obj_get_value(fish, 0) + 3)
    else:
        weight = rand_number(g, 10, 15)
        obj_set_cost(fish, obj_get_cost(fish) + (obj_get_cost(fish) * 2))
        obj_set_value(fish, 0, obj_get_value(fish, 0) + 5)
    obj_set_weight(fish, obj_get_weight(fish) + weight)

    obj_set_value(pole, 0, 0)
    obj_to_room(g, fish, char_get_in_room(ch))
    fish_weight = obj_get_weight(fish)  # before the get, whose triggers may take the fish
    do_get(g, ch, "fish", 0, 0)
    send_to_char(g, ch, "@D[@cFish Weight@D: @G{:d}@D]@n\r\n", fish_weight)
    _stop_fishing(ch)


def _fish_tick(g: GameWorld, ch: char_data) -> None:
    """A pulse of ch's fishing"""
    if char_get_accuracy_mod(ch) <= 0 and char_get_fishstate(ch) == FISH_REELING:  # We've caught it
        if char_get_accuracy(ch) >= rand_number(g, 60, 100):
            quality = rand_number(g, 0, 3) + rand_number(g, 0, 3) + rand_number(g, 0, 3)
        elif char_get_accuracy(ch) >= rand_number(g, 45, 60):
            quality = rand_number(g, 0, 3) + rand_number(g, 0, 3)
        else:
            quality = rand_number(g, 0, 3)
        _catch_fish(g, ch, quality)
        return
    if rand_number(g, 1, 5) < 3:
        return

    state = char_get_fishstate(ch)
    if state == FISH_REELING and rand_number(g, 1, 100) <= 80:
        if char_get_accuracy(ch) >= 80:
            char_set_accuracy_mod(ch, char_get_accuracy_mod(ch) - rand_number(g, 6, 10))
        elif char_get_accuracy(ch) >= 40:
            char_set_accuracy_mod(ch, char_get_accuracy_mod(ch) - rand_number(g, 5, 8))
        else:
            char_set_accuracy_mod(ch, char_get_accuracy_mod(ch) - rand_number(g, 1, 4))
        act(g, "@CYou reel the line on your pole some.@n", True, ch, None, None, act_target(act_to.actor))
        act(g, "@c$n@C reels the line on $s pole slowly.@n", True, ch, None, None, act_target(act_to.room))
        send_to_char(
            g, ch, "@D[@wDistance@D: @Y{:d}@D]@n\r\n", char_get_accuracy_mod(ch) if char_get_accuracy_mod(ch) > 0 else 0
        )
    elif state == FISH_REELING and rand_number(g, 1, 58) <= 55:
        act(
            g,
            "@CYou struggle as the fish fights against your attempts to reel it in!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(g, "@c$n@C struggles with the fish on the end of $s pole!@n", True, ch, None, None, act_target(act_to.room))
    elif state == FISH_REELING or (state == FISH_HOOKED and rand_number(g, 1, 20) >= 12):  # Lose the fish
        act(
            g,
            "@CYou feel the line go slack and realize you've lost the fish! You reel your line back in...@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(g, "@c$n@C frowns and then begins to reel in $s line.@n", True, ch, None, None, act_target(act_to.room))
        char_set_accuracy_mod(ch, 0)
        char_set_fishstate(ch, FISH_NOFISH)
        char_plr_set(ch, player_flag.fishing, False)
        if state == FISH_REELING and _has_pole(ch):  # the bait goes with a fish that was being reeled
            obj_set_value(nn(char_get_equipment(ch, WEAR_WIELD2)), 0, 0)
    elif state == FISH_BITE and rand_number(g, 1, 20) >= 12:
        act(g, "@CYou feel as if the fish has stopped biting...@n", True, ch, None, None, act_target(act_to.actor))
        char_set_fishstate(ch, FISH_NOFISH)
    elif state not in (FISH_HOOKED, FISH_BITE) and (
        (room_flagged(g, char_get_in_room(ch), room_flag.fishfresh) and rand_number(g, 1, 10) >= 8)
        or (not room_flagged(g, char_get_in_room(ch), room_flag.fishfresh) and rand_number(g, 1, 20) >= 18)
    ):
        act(
            g,
            "@CYou feel a fish biting on your line! Better @Ghook@C it!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        char_set_fishstate(ch, FISH_BITE)


def _fish_cast(g: GameWorld, ch: char_data) -> None:
    if char_plr_flagged(ch, player_flag.fishing):
        send_to_char(g, ch, "You are already fishing! Syntax: fish stop\r\n")
        return
    if not room_flagged(g, char_get_in_room(ch), room_flag.fishing):
        send_to_char(g, ch, "This is not an area you can fish at.\r\n")
        return
    if char_aff_flagged(ch, aff_flag.flying):
        send_to_char(g, ch, "You can't fish while flying.\r\n")
        return
    if char_get_fighting(g, ch):
        send_to_char(g, ch, "You can't fish while fighting!\r\n")
        return
    pole = char_get_equipment(ch, WEAR_WIELD2)
    if pole is None:
        send_to_char(g, ch, _NO_POLE)
        return
    if obj_get_type_flag(pole) != ITEM_FISHPOLE:
        send_to_char(g, ch, _NOT_POLE)
        return
    if obj_get_value(pole, 0) == 0:
        send_to_char(g, ch, "There is no bait on your line!\r\n")
        return
    reveal_hiding(g, ch, 0)
    act(
        g,
        "@CYou pull your arm back and then spring it forward, casting the baited line. A moment later there is a splash as the hook enters the water.@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.actor),
    )
    act(
        g,
        "@c$n@C pulls $s arm back and then springs it foward, casting the line of $s fishing pole into the water.@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.room),
    )
    char_set_accuracy_mod(ch, rand_number(g, 30, 80))
    char_plr_set(ch, player_flag.fishing, True)
    send_to_char(g, ch, "@D[@wDistance@D: @Y{:d}@D]@n\r\n", char_get_accuracy_mod(ch))


def _fish_hook(g: GameWorld, ch: char_data) -> None:
    if not char_plr_flagged(ch, player_flag.fishing):
        send_to_char(g, ch, _NOT_EVEN)
        return
    state = char_get_fishstate(ch)
    if state == FISH_NOFISH:
        send_to_char(g, ch, "You do not have a fish biting on your line.\r\n")
        return
    if state == FISH_REELING:
        send_to_char(g, ch, "You are already trying to reel the fish in!\r\n")
        return
    if state == FISH_HOOKED:
        send_to_char(g, ch, "You already have the fish hooked! Reel it in!\r\n")
        return
    if axion_dice(g, -18) > char_get_accuracy(ch):
        reveal_hiding(g, ch, 0)
        act(
            g,
            "@CYou pull hard but the fish spits the hook out a second before you pull! You return to waiting for a bite...@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@c$n@C pulls hard on $s fishing line, but a moment later $e frowns and returns to fishing.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        char_set_fishstate(ch, FISH_NOFISH)
        return
    reveal_hiding(g, ch, 0)
    act(
        g,
        "@CYou pull hard on your line and feel that you have managed to hook the fish and start reeling it in!@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.actor),
    )
    act(
        g,
        "@c$n@C pulls hard on $s fishing line and starts to struggle with the fish on the other end!@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.room),
    )
    char_set_fishstate(ch, FISH_REELING)


def _fish_apply(g: GameWorld, ch: char_data, what: str) -> None:
    pole = char_get_equipment(ch, WEAR_WIELD2)
    if pole is None:
        send_to_char(g, ch, _NO_POLE)
        return
    if obj_get_type_flag(pole) != ITEM_FISHPOLE:
        send_to_char(g, ch, _NOT_POLE)
        return
    if obj_get_value(pole, 0) != 0:
        send_to_char(g, ch, "Your fishing pole already has bait on its hook.\r\n")
        return
    if not what:
        send_to_char(g, ch, "Syntax: fish apply (bait)\r\n")
        return
    bait = find_carried(g, ch, search_target(what), "You don't have that bait.\r\n")
    if reject(bait, g, ch):
        return
    if obj_get_type_flag(bait) != ITEM_FISHBAIT:
        send_to_char(g, ch, "That isn't fishing bait!\r\n")
        return
    reveal_hiding(g, ch, 0)
    act(g, "@CYou carefully apply the $p@C to your hook.@n", True, ch, bait, None, act_target(act_to.actor))
    act(g, "@c$n@C carefully applies $p@C to $s fishing pole's hook.@n", True, ch, bait, None, act_target(act_to.room))
    obj_set_value(pole, 0, obj_get_cost(bait))
    extract_obj(g, bait)


def _fish_stop(g: GameWorld, ch: char_data) -> None:
    if not char_plr_flagged(ch, player_flag.fishing):
        send_to_char(g, ch, _NOT_EVEN)
        return
    reveal_hiding(g, ch, 0)
    act(g, "@CYou reel in your line and stop fishing.@n", True, ch, None, None, act_target(act_to.actor))
    act(g, "@c$n@C reels in $s fishing line and stops fishing.@n", True, ch, None, None, act_target(act_to.room))
    _stop_fishing(ch)


# ---- ink ----


def _combine_ink(g: GameWorld, ch: char_data, first: str, second: str) -> None:
    obj = find_carried(
        g, ch, search_target(first), "You do not have the first bottle that you were wanting to combine.\r\n"
    )
    if reject(obj, g, ch):
        return
    obj2 = find_carried(
        g, ch, search_target(second), "You do not have the second bottle that you were wanting to combine.\r\n"
    )
    if reject(obj2, g, ch):
        return
    if obj_get_vnum(g, obj) != obj_vnum(3424) or obj_get_vnum(g, obj2) != obj_vnum(3424):
        send_to_char(g, ch, "That is not an ink bottle!\r\n")
        return
    if obj_get_value(obj, 6) <= 0:
        send_to_char(g, ch, "There isn't any ink in the first bottle!\r\n")
        return
    if obj_get_value(obj2, 6) <= 0:
        send_to_char(g, ch, "There isn't any ink in the second bottle!\r\n")
        return
    # The fuller bottle takes the other's ink, up to 24
    into, from_ = obj, obj2
    if obj_get_value(obj2, 6) > obj_get_value(obj, 6):
        into, from_ = from_, into
    obj_set_value(into, 6, min(obj_get_value(into, 6) + obj_get_value(from_, 6), 24))
    send_to_char(g, ch, "You combine the ink of the two bottles into one bottle, and discard the leftovers.\r\n")
    extract_obj(g, from_)


def _extract_ink(g: GameWorld, ch: char_data, obj: obj_data, skill: int, chance: int) -> None:
    if obj_get_value(obj, VAL_MAXMATURE) != 0 and obj_get_value(obj, VAL_MATURITY) < obj_get_value(obj, VAL_MAXMATURE):
        send_to_char(g, ch, "It's not mature enough to extract from!\r\n")
        return
    bottle = None  # the last empty one carried
    for item in char_inventory(g, ch):
        if obj_get_vnum(g, item) == obj_vnum(3423):
            bottle = item
    cost = int((getMaxKI(g, ch) * 0.35) + 500)
    if bottle is None:
        send_to_char(g, ch, "You do not have an empty bottle to put the extracted ink in.\r\n")
        return
    if obj_get_value(bottle, 6) + 4 >= 24:
        cost += int(getMaxKI(g, ch) * 0.5)
    if getCurKI(g, ch) < cost:
        send_to_char(g, ch, "You do not have enough ki! @D[@rNeeded@D: @R{}@D]@n\r\n", add_commas(cost))
        return

    decCurKI(g, ch, cost, 0)
    if skill < chance:
        act(
            g,
            "@WWith your ki flowing carefully into your hands you take a hold of the @G$p@W and begin to strip it of its leaves. Once it has been stripped you go to squeeze the ink carefully from the leaves into the bottle, but unfortunately the ink explodes into a mess instead!@n",
            True,
            ch,
            obj,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@C$n@W takes a hold of the @G$p@W and begins to strip it of its leaves. Once it has been stripped $e bundles up the leaves in $s hands and begins to squeeze. A nasty explosion of a mess is all that follows!@n",
            True,
            ch,
            obj,
            None,
            act_target(act_to.room),
        )
        improve_skill(g, ch, SKILL_EXTRACT, 0)
        extract_obj(g, obj)
        char_set_wait(ch, PULSE_3SEC)
        return
    act(
        g,
        "@WWith your ki flowing carefully into your hands you take a hold of the @G$p@W and begin to strip it of its leaves. Once it has been stripped you go to squeeze the ink carefully from the leaves into the bottle, and manage to get every last drop of ink into it.@n",
        True,
        ch,
        obj,
        None,
        act_target(act_to.actor),
    )
    act(
        g,
        "@C$n@W takes a hold of the @G$p@W and begins to strip it of its leaves. Once it has been stripped $e bundles up the leaves in $s hands and begins to squeeze ink carefully from the leaves into a bottle.@n",
        True,
        ch,
        obj,
        None,
        act_target(act_to.room),
    )
    extract_obj(g, obj)
    obj_set_value(bottle, 6, obj_get_value(bottle, 6) + rand_number(g, 4, 6))
    if obj_get_value(bottle, 6) >= 24:  # A full bottle is sealed with ki
        filled = nn(read_object(g, obj_vnum(3424)))
        extract_obj(g, bottle)
        obj_set_value(filled, 6, 24)
        obj_to_char(g, filled, ch)
        decCurKI(g, ch, 0, 0)
        act(
            g,
            "@GAs the last of the ink fills the bottle you infuse a final burst of ki into the bottle.@n",
            True,
            ch,
            filled,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@GAs the last of the ink fills the bottle @g$n@G infuses a final burst of ki into the bottle.@n ",
            True,
            ch,
            filled,
            None,
            act_target(act_to.room),
        )
    else:
        send_to_char(
            g,
            ch,
            "You will need to fill the bottle before giving it a final infusion of ki to complete the process.\r\n",
        )
    improve_skill(g, ch, SKILL_EXTRACT, 0)
    char_set_wait(ch, PULSE_3SEC)


# ---- runes ----


@dataclass(frozen=True, slots=True)
class _rune_effect:
    """What a rune does to whoever wears it"""

    name: str
    per_skill: float  # duration, per point of runic
    affect: aff_flag  # aff_flag.dontuse: Gebo, which teaches instead
    spell: int
    gained: str


_KENAZ = _rune_effect("Kenaz", 0.16, aff_flag.infravision, SKILL_RUNIC, "@GYou can now see in the dark!")
_ALGIZ = _rune_effect("Algiz", 0.05, aff_flag.earmor, SKILL_PUNCH, "@GYou now have Ethereal Armor!")
_OAGAZ = _rune_effect("Oagaz", 0.04, aff_flag.echains, SKILL_KNEE, "@GYou now are protected by Ethereal Chains!")
_LAGUZ = _rune_effect("Laguz", 0.04, aff_flag.waterbreath, SKILL_SBC, "@GYou now have water breathing!")
_WUNJO = _rune_effect(
    "Wunjo",
    0.08,
    aff_flag.wunjo,
    SKILL_SLAM,
    "@GYou are now blessed with a deeper understanding of things you experience!",
)
_PURISAZ = _rune_effect(
    "Purisaz", 0.06, aff_flag.potent, SKILL_HEELDROP, "@GYou feel as if your inner energy is more potent!"
)
_GEBO = _rune_effect("Gebo", 0, aff_flag.dontuse, 0, "")


@dataclass(frozen=True, slots=True)
class _rune:
    word: str
    ink: int
    ink_checked: bool  # quirk: Kenaz is written without checking the ink
    on_self: _rune_effect
    on_other: _rune_effect | None  # quirk: Laguz writes Oagaz on others; None: Oagaz does nothing to others
    practised: bool  # quirk: Oagaz neither improves the skill nor takes time
    room_name: str  # quirk: what the room sees written on someone else, if not the name
    shows_unclamped: bool  # quirk: Purisaz on others shows the duration before it's raised to 1


_RUNES = (
    _rune("kenaz", 1, False, _KENAZ, _KENAZ, True, "", False),
    _rune("algiz", 2, True, _ALGIZ, _ALGIZ, True, "", False),
    _rune("oagaz", 3, True, _OAGAZ, None, False, "", False),
    _rune("laguz", 4, True, _LAGUZ, _OAGAZ, True, "", False),
    _rune("wunjo", 4, True, _WUNJO, _WUNJO, True, "", False),
    _rune("purisaz", 4, True, _PURISAZ, _PURISAZ, True, "PUrisaz", True),
    _rune("gebo", 10, True, _GEBO, _GEBO, True, "", False),
)


def _write_rune(
    g: GameWorld,
    ch: char_data,
    vict: char_data,
    r: _rune,
    effect: _rune_effect,
    bottle: obj_data,
    inkcost: int,
    skill: int,
    cost: int,
) -> None:
    flash = "" if effect.affect != aff_flag.dontuse else " The rune flashes out of existence immediately!"
    decCurKI(g, ch, cost, 0)
    if vict is ch:
        act(
            g,
            str_format(
                "@BYou dip your brush into the ink and infuse your ki skillfully into it. You pull the brush out and paint the @D'@C{}@D'@B rune on your skin!{}@n",
                effect.name,
                flash,
            ),
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            str_format(
                "@b$n@B dips $s brush into a bottle of ink and at the same time the ink starts to glow. Skillfully $e then writes the @D'@C{}@D'@B rune on $s skin.{}@n",
                effect.name,
                flash,
            ),
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
    else:
        to_char = str_format(
            "@BYou dip your brush into the ink and infuse your ki skillfully into it. You pull the brush out and paint the @D'@C{}@D'@B rune on @b$N's@B skin!{}@n",
            effect.name,
            flash,
        )
        to_vict = str_format(
            "@b$n@B dips $s brush into a bottle of ink and at the same time the ink starts to glow. Skillfully $e then writes the @D'@C{}@D'@B rune on @RYOUR@B skin.{}@n",
            effect.name,
            flash,
        )
        to_room = str_format(
            "@b$n@B dips $s brush into a bottle of ink and at the same time the ink starts to glow. Skillfully $e then writes the @D'@C{}@D'@B rune on @b$N's@B skin.{}@n",
            r.room_name or effect.name,
            flash,
        )
        act_triple(g, act_msgs(to_char, to_vict, to_room, True), ch, None, vict)
    send_to_char(g, ch, "@D[@B{:d}@b ink used.@D]@n\r\n", inkcost)

    if effect.affect == aff_flag.dontuse:
        char_set_practice_points(g, vict, char_get_practice_points(g, vict) + 125)
        send_to_char(
            g,
            vict,
            "@GYou feel like you've just gained a lot of knowledge. Now if only you could apply it. @D[@m+125 PS@D]@n\r\n",
        )
    else:
        duration = int(skill * effect.per_skill)
        if vict is not ch and r.shows_unclamped:
            send_to_char(g, vict, "{} @D(@WLasts@D: @w{:d}@D)@n\r\n", effect.gained, duration)
        duration = max(duration, 1)
        if vict is ch or not r.shows_unclamped:
            send_to_char(g, vict, "{} @D(@WLasts@D: @w{:d}@D)@n\r\n", effect.gained, duration)
        assign_affect(g, vict, effect.affect, effect.spell, duration, 0, 0, 0, 0, 0, 0)

    obj_set_value(bottle, 6, obj_get_value(bottle, 6) - inkcost)
    if obj_get_value(bottle, 6) <= 0:  # The bottle is left empty
        extract_obj(g, bottle)
        obj_to_char(g, nn(read_object(g, obj_vnum(3423))), ch)


# ---- silk ----


@dataclass(frozen=True, slots=True)
class _silk_grade:
    """What each bundle of silk weaves into; any other gives the plain piece"""

    bundle: int
    armor_mult: int
    str_: int
    intel: int
    price: float
    level: int


_SILK_GRADES = (
    _silk_grade(16708, 20, 4, 4, 4, 80),
    _silk_grade(16700, 15, 3, 3, 4, 75),
    _silk_grade(16701, 10, 3, 3, 3, 50),
    _silk_grade(16702, 6, 2, 2, 2, 25),
    _silk_grade(16703, 4, 1, 1, 1.5, 5),
)
_PLAIN_SILK = _silk_grade(0, 1, 0, 0, 1, 0)

# What can be woven, and the word that picks it up
_SILK_PIECES = (("head", 16705, "headsash"), ("wrist", 16706, "wristband"), ("belt", 16707, "belt"))

# The bundles silk is spun into, best first, by the skill needed
_SILK_BUNDLES = ((100, 16700), (90, 16701), (80, 16702), (50, 16703), (0, 16704))

_BUNDLES = tuple(obj_vnum(v) for v in (16700, 16701, 16702, 16703, 16704, 16708))


def valid_silk(g: GameWorld, obj: obj_data) -> bool:
    """This determines of an object is a suitable bundle of silk or not"""
    vnum = obj_get_vnum(g, obj)
    return vnum is not None and vnum in _BUNDLES


def _weave_silk(g: GameWorld, ch: char_data, what: str, prob: int, perc: int) -> None:
    if not what:
        send_to_char(g, ch, "Syntax: silk weave (head | wrist | belt)\r\n")
        return
    obj = next(
        (o for o in char_inventory(g, ch) if valid_silk(g, o) and not obj_extra_flagged(o, extra_flag.forged)), None
    )
    if obj is None:
        send_to_char(g, ch, "You do not have an acceptable bundle of silk in your inventory!\r\n")
        return
    piece = next((p for p in _SILK_PIECES if str_eq_nocase(what, p[0])), None)
    if piece is None:
        send_to_char(g, ch, "Syntax: silk weave (head | wrist | belt)")
        return
    if prob <= perc:
        act(
            g,
            "@WYou attempt to weave $p@W into the desired piece but end up ruining the entire bundle instead.@n",
            True,
            ch,
            obj,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@C$n@W attempts to weave $p@W into some type of clothing but ends up ruining the entire bundle instead.@n",
            True,
            ch,
            obj,
            None,
            act_target(act_to.room),
        )
        extract_obj(g, obj)
        char_set_wait(ch, PULSE_4SEC)
        return

    _, vnum, keyword = piece
    weaved = nn(read_object(g, obj_vnum(vnum)))
    obj_to_room(g, weaved, char_get_in_room(ch))
    bundle = obj_get_vnum(g, obj)
    grade = next((s for s in _SILK_GRADES if bundle == obj_vnum(s.bundle)), _PLAIN_SILK)
    weaved.affected[0].location = 17
    weaved.affected[0].modifier = 500 * grade.armor_mult
    obj_set_cost(weaved, int(obj_get_cost(weaved) * grade.price))
    obj_set_value(weaved, 0, grade.level)
    obj_set_level(weaved, grade.level)
    if grade.str_ > 0:
        weaved.affected[1].location = 1
        weaved.affected[1].modifier = grade.str_
    if grade.intel > 0:
        weaved.affected[2].location = 3
        weaved.affected[2].modifier = grade.intel
    act(
        g,
        "@WYou attempt to weave the bundle and manage to create $p@W!@n",
        True,
        ch,
        weaved,
        None,
        act_target(act_to.actor),
    )
    act(
        g,
        "@C$n@W attempts to weave a bundle into something and manages to create $p@W!@n",
        True,
        ch,
        weaved,
        None,
        act_target(act_to.room),
    )
    do_get(g, ch, keyword, 0, 0)
    extract_obj(g, obj)
    char_set_wait(ch, PULSE_4SEC)


def _spin_silk(g: GameWorld, ch: char_data, prob: int, perc: int) -> None:
    cost = int(((getMaxKI(g, ch) * 0.01) * (prob * 0.20)) + (char_get_aff_abils_intel(ch) * char_get_level(ch)))
    if getCurKI(g, ch) < cost:
        send_to_char(g, ch, "You do not have enough ki to weave any bundles of silk.\r\n")
        return
    char_set_wait(ch, PULSE_3SEC)

    # Kurzaks are sometimes extraordinarily good at it
    superoll, skill = rand_number(g, 1, 100), char_get_skill(ch, SKILL_SILK)
    super_chance = 0 if not char_is_kurzak(ch) else 8 if skill >= 100 else 6 if skill >= 60 else 3 if skill >= 40 else 0
    if super_chance > superoll:
        obj = nn(read_object(g, obj_vnum(16708)))
        obj_to_room(g, obj, char_get_in_room(ch))
        act(
            g,
            "@YYou concentrate your ki into your silk sacs and begin to spit silk out of your mouth. You gently weave the silk and in no time at all you have a $p@Y piled at your feet!@n",
            True,
            ch,
            obj,
            None,
            act_target(act_to.actor),
        )
        send_to_char(g, ch, "@YIt's SUPER grand!@n\r\n")
        act(
            g,
            "@C$n@W seems to concentrate for a moment before spitting out a golden colored silk from $s mouth. Gently $e weaves the silk and in no time at all $e has a $p@W piled at $s feet!@n",
            True,
            ch,
            obj,
            None,
            act_target(act_to.room),
        )
        decCurKI(g, ch, cost, 0)
        return
    if prob <= perc:
        act(
            g,
            "@WYou concentrate your ki into your silk sacs and begin to spit silk out of your mouth. You end up making a poorly formed puddle of goo...@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@C$n@W seems to concentrate for a moment before spitting out a poorly formed puddle of goo...@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        decCurKI(g, ch, cost, 0)
        improve_skill(g, ch, SKILL_SILK, 1)
        return
    vnum = next(v for least, v in _SILK_BUNDLES if prob >= least)
    obj = nn(read_object(g, obj_vnum(vnum)))
    obj_to_room(g, obj, char_get_in_room(ch))
    act(
        g,
        "@WYou concentrate your ki into your silk sacs and begin to spit silk out of your mouth. You gently weave the silk and in no time at all you have a $p@W piled at your feet!@n",
        True,
        ch,
        obj,
        None,
        act_target(act_to.actor),
    )
    act(
        g,
        "@C$n@W seems to concentrate for a moment before spitting out a golden colored silk from $s mouth. Gently $e weaves the silk and in no time at all $e has a $p@W piled at $s feet!@n",
        True,
        ch,
        obj,
        None,
        act_target(act_to.room),
    )
    decCurKI(g, ch, cost, 0)


# ---- cooking ----

# The ingredients, in the order a cook is told what's missing: (their vnums, name, plural, after), for
# "You need N <name><plural><after> for this recipe."
_INGREDIENT_KINDS: tuple[tuple[tuple[obj_vnum, ...], str, str, str], ...] = (
    ((RCP_TOMATO,), "tomato", "es", ""),
    ((RCP_POTATO,), "potato", "es", ""),
    ((RCP_ONION,), "onion", "s", ""),
    ((RCP_APPLEPLUM,), "appleplum", "s", ""),
    ((RCP_FROZENBERRY,), "frozen berry", "s", ""),
    ((RCP_CARAMBOLA,), "carambola", "s", ""),
    ((RCP_LETTUCE,), "head", "s", " of lettuce"),
    ((RCP_FLOUR,), "cup", "s", " of white flour"),
    ((RCP_RICE,), "cup", "s", " of white rice"),
    ((RCP_GARLIC,), "garlic clove", "s", ""),
    ((RCP_CARROT,), "carrot", "s", ""),
    ((RCP_CUCUMBER,), "cucumber", "s", ""),
    ((RCP_GREENBEAN,), "green bean", "s", ""),
    ((RCP_NORMAL_MEAT,), "normal raw steak", "s", ""),
    ((RCP_CHILIPEPPER,), "chili pepper", "s", ""),
    ((RCP_BLACKBASS, RCP_FLOUNDER, RCP_NARRI, RCP_GRAVELREBOI), "black bass, flounder, narri, or gravel reboi", "", ""),
    (
        (RCP_SILVERTROUT, RCP_SILVEREEL, RCP_VALBISH, RCP_VOOSPIKE),
        "silver trout, silver eel, valbish, or voos pike",
        "",
        "",
    ),
    ((RCP_STRIPEDBASS, RCP_COBIA, RCP_GUSBLAT, RCP_SHADOWFISH), "striped bass, cobia, gusblat, or shadowfish", "", ""),
    ((RCP_BLUECATFISH, RCP_TAMBOR, RCP_REPEEIL, RCP_SHADEEEL), "blue catfish, tambor, repeeil, or shadeeel", "", ""),
)
(_TOMATO, _POTATO, _ONION, _APPLEPLUM, _FBERRY, _CARAMBOLA, _LETTUCE, _FLOUR, _RICE, _GARLIC, _CARROT, _CUCUMBER, _GREENBEAN,
 _NORMMEAT, _REDPEP, _NORMFISH, _GOODFISH, _GREATFISH, _BESTFISH) = range(len(_INGREDIENT_KINDS))  # fmt: skip


@dataclass(frozen=True, slots=True)
class _dish:
    """The dishes, by the number a cook asks for"""

    portions: tuple[tuple[int, int], ...]  # (ingredient, count)
    difficulty: int  # added to the roll
    campfire: bool  # can be cooked over a campfire
    meal: obj_vnum
    psbonus: int
    expbonus: int


_DISHES = (
    _dish(((_NORMMEAT, 1),), 8, True, MEAL_STEAK, 1, 5),
    _dish(((_TOMATO, 2),), 0, False, MEAL_TOMATO_SOUP, 2, 15),
    _dish(((_POTATO, 2),), 0, False, MEAL_POTATO_SOUP, 1, 20),
    _dish(
        ((_POTATO, 1), (_TOMATO, 1), (_CARROT, 1), (_GREENBEAN, 1), (_ONION, 1)), 0, False, MEAL_VEGETABLE_SOUP, 3, 45
    ),
    _dish(((_NORMMEAT, 1), (_POTATO, 1), (_TOMATO, 1), (_GARLIC, 1)), 0, False, MEAL_MEAT_STEW, 2, 50),
    _dish(((_NORMMEAT, 1), (_REDPEP, 4), (_TOMATO, 2)), 0, False, MEAL_CHILI_SOUP, 0, 100),
    _dish(((_NORMFISH, 1),), 6, True, MEAL_NORM_FISH, 2, 12),
    _dish(((_GOODFISH, 1),), 10, True, MEAL_GOOD_FISH, 3, 40),
    _dish(((_GREATFISH, 1),), 12, True, MEAL_GREAT_FISH, 5, 80),
    _dish(((_BESTFISH, 1),), 16, True, MEAL_BEST_FISH, 7, 125),
    _dish(((_RICE, 1),), 0, False, MEAL_COOKED_RICE, 1, 8),
    _dish(((_RICE, 1), (_NORMFISH, 1)), 0, False, MEAL_SUSHI, 2, 20),
    _dish(((_FLOUR, 1),), 0, False, MEAL_BREAD, 1, 8),
    _dish(((_TOMATO, 1), (_CUCUMBER, 1), (_CARROT, 1), (_LETTUCE, 1)), 0, False, MEAL_SALAD, 5, 8),
    _dish(((_FLOUR, 1), (_APPLEPLUM, 1)), 0, False, MEAL_APPLEPLUM, 1, 9),
    _dish(((_FLOUR, 1), (_FBERRY, 1)), 0, False, MEAL_FBERRY_MUFFIN, 3, 12),
    _dish(((_FLOUR, 1), (_CARAMBOLA, 1)), 0, False, MEAL_CARAMBOLA_BREAD, 1, 9),
)


def _ingredient_of(vnum: obj_vnum) -> int:
    return next((k for k, kind in enumerate(_INGREDIENT_KINDS) if vnum in kind[0]), -1)


def _gather_ingredients(g: GameWorld, ch: char_data, d: _dish, use_up: bool) -> bool:
    """Goes through what ch carries for the dish's ingredients, using them up if use_up. Returns whether ch has them
    all; if not, ch is told what's missing."""
    needed = [0] * len(_INGREDIENT_KINDS)
    for kind, count in d.portions:
        needed[kind] += count

    for obj in char_inventory(g, ch):
        v = obj_get_vnum(g, obj)
        k = -1 if v is None or v == obj_vnum(0) else _ingredient_of(v)
        if k < 0 or needed[k] <= 0:
            continue
        needed[k] -= 1
        if use_up:
            extract_obj(g, obj)
    if use_up or not any(n > 0 for n in needed):
        return True

    for k, (_, name, plural, after) in enumerate(_INGREDIENT_KINDS):
        if needed[k] > 0:
            send_to_char(
                g,
                ch,
                "@WYou need @m{:d}@W {}{}{} for this recipe.@n\r\n",
                needed[k],
                name,
                plural if needed[k] > 1 else "",
                after,
            )
    return False


@ported("do_restring")
def do_restring(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    d = char_get_desc(ch)
    if (
        d is None or opt_lt(char_get_in_room(ch), room_vnum(178)) or opt_gt(char_get_in_room(ch), room_vnum(184))
    ):  # the menu needs someone typing
        return
    if char_get_gold(ch) < 5000:
        send_to_char(g, ch, "You need at least 5,000 zenni to initiate an equipment restring.\r\n")
        return
    obj = find_carried(
        g,
        ch,
        search_target(arg),
        "You don't have a that equipment to restring in your inventory.\r\nSyntax: restring (obj name)\r\n",
    )
    if reject(obj, g, ch):
        return
    if obj_extra_flagged(obj, extra_flag.custom):
        send_to_char(g, ch, "You can not restring a custom piece. Why? Because you already restrung it you dummy.\r\n")
        return
    start_restring(g, nn(char_get_desc(ch)), obj)


@ported("do_fish")
def do_fish(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch):
        return

    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)
    if not arg:
        send_to_char(g, ch, "Syntax: fish ( cast | hook | reel | apply | stop)\r\n")
    elif str_eq_nocase(arg, "cast"):
        _fish_cast(g, ch)
    elif str_eq_nocase(arg, "hook"):
        _fish_hook(g, ch)
    elif str_eq_nocase(arg, "apply"):
        _fish_apply(g, ch, arg2)
    elif str_eq_nocase(arg, "stop"):
        _fish_stop(g, ch)
    else:
        send_to_char(g, ch, "Syntax: fish ( cast | hook | reel | apply | stop )\r\n")


def fish_update(g: GameWorld) -> None:
    """A pulse of everyone's fishing (the heartbeat's)."""
    for ch in each_char(g):
        if not char_plr_flagged(ch, player_flag.fishing):
            continue
        if not room_flagged(g, char_get_in_room(ch), room_flag.fishing) or not _has_pole(ch):
            _stop_fishing(ch)
        else:
            _fish_tick(g, ch)


@ported("do_extract")
def do_extract(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if not char_get_skill(ch, SKILL_EXTRACT):
        send_to_char(g, ch, "You do not know how to extract!\r\n")
        return

    skill, chance = char_get_skill(ch, SKILL_EXTRACT), axion_dice(g, 0)
    arg, rest = take_word(argument)
    arg2, rest = take_arg(rest)
    arg3, rest = take_arg(rest)
    if not arg:
        send_to_char(g, ch, "Syntax: extract (object)\r\n")
        send_to_char(g, ch, "Syntax: extract combine (bottle1) (bottle2)\r\n")
        return
    if str_eq_nocase(arg, "combine"):
        _combine_ink(g, ch, arg2, arg3)
        return

    obj = find_carried(g, ch, search_target(arg), "You do not have that item.\r\n")
    if reject(obj, g, ch):
        return
    if obj_get_vnum(g, obj) != obj_vnum(3425):
        send_to_char(g, ch, "That is not something you can extract from.\r\n")
        return
    _extract_ink(g, ch, obj, skill, chance)


@ported("do_runic")
def do_runic(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if not char_get_skill(ch, SKILL_RUNIC):
        send_to_char(g, ch, "You do not know how to write down runes.\r\n")
        return

    skill = char_get_skill(ch, SKILL_RUNIC)
    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)
    if char_get_fighting(g, ch):
        send_to_char(g, ch, "You are too busy fighting to write runes!\r\n")
        return
    if not arg or not arg2:
        send_to_char(g, ch, "Syntax: runic (target) (skill)\r\n")
        send_to_char(g, ch, "@D----@GRunic Skills@D----@n\r\n")
        send_to_char(
            g,
            ch,
            "@Rkenaz\n{}\n{}\n{}\n{}\n{}\n{}@n\n",
            "@Galgiz" if skill >= 40 else "",
            "@moagaz" if skill >= 40 else "",
            "@CLaguz" if skill >= 50 else "",
            "@Ywunjo" if skill >= 60 else "",
            "@rpurisaz" if skill >= 80 else "",
            "@mgebo" if skill >= 100 else "",
        )
        return

    # The fullest bottle of ink, the first of them
    bottle: obj_data | None = None
    amount = 0
    for obj in char_inventory(g, ch):
        if obj_get_vnum(g, obj) == obj_vnum(3424) and obj_get_value(obj, 6) > amount:
            bottle = obj
            amount = obj_get_value(obj, 6)
    brush = any(obj_get_vnum(g, obj) == obj_vnum(3427) for obj in char_inventory(g, ch))
    if bottle is None:
        send_to_char(g, ch, "You do not have a bottle with enough ink in it.\r\n")
        return
    if not brush:
        send_to_char(g, ch, "You do not have a brush!\r\n")
        return

    cost = int(getMaxKI(g, ch) * 0.05)
    bonus, inkcost = 0, 0
    if char_is_hoshijin(ch):
        bonus = 10
    else:
        inkcost += 2

    vict = find_char(g, ch, search_target(arg), find_flag.char_room, "You can't seem to find that person.\r\n")
    if reject(vict, g, ch):
        return
    if getCurKI(g, ch) < cost:
        send_to_char(g, ch, "You do not have enough ki to write runes.\r\n")
        return
    if skill + bonus < axion_dice(g, 0) and rand_number(g, 1, 5) == 5:
        act(
            g,
            "@BYou dip your brush into the ink, but as you infuse your ki you balance the flow wrong and end up destroying the ink bottle!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@b$n@B dips $s runic brush into a bottle filled with shimmering ink. @b$n@B appears to concentrate for a moment before a look of panic dons $s face. Just at that moment the bottle of ink explodes! Strange...@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        extract_obj(g, bottle)
        improve_skill(g, ch, SKILL_RUNIC, 1)
        decCurKI(g, ch, cost, 0)
        char_set_wait(ch, PULSE_3SEC)
        return
    if skill + bonus < axion_dice(g, 0):
        decCurKI(g, ch, cost, 0)
        act(
            g,
            "@BYou dip your brush into the ink, but as you infuse your ki you balance the flow wrong and end up evaporating some ink!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@b$n@B dips $s runic brush into a bottle filled with shimmering ink. @b$n@B appears to concentrate for a moment before some ink evaporates. Strange...@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        improve_skill(g, ch, SKILL_RUNIC, 1)
        obj_set_value(bottle, 6, max(obj_get_value(bottle, 6) - rand_number(g, 1, 3), 0))
        char_set_wait(ch, PULSE_3SEC)
        return

    r = next((r for r in _RUNES if str_eq_nocase(arg2, r.word)), None)
    if r is None:  # quirk: this list leaves out Laguz
        send_to_char(g, ch, "Syntax: runic (target) (skill)\r\n")
        send_to_char(g, ch, "@D----@GRunic Skills@D----@n\r\n")
        send_to_char(
            g,
            ch,
            "@Rkenaz\n{}\n{}\n{}\n{}\n{}@n\n",
            "@Galgiz" if skill >= 40 else "",
            "@moagaz" if skill >= 40 else "",
            "@Ywunjo" if skill >= 60 else "",
            "@rpurisaz" if skill >= 80 else "",
            "@mgebo" if skill >= 100 else "",
        )
        return
    inkcost += r.ink
    if r.ink_checked and amount < inkcost:
        send_to_char(g, ch, "You do not have a bottle with enough ink. @D[@bInkcost@D: @R{:d}@D]@n\r\n", inkcost)
        return
    effect = r.on_self if vict is ch else r.on_other
    if effect is not None:
        _write_rune(g, ch, vict, r, effect, bottle, inkcost, skill, cost)
    if not r.practised:
        return
    improve_skill(g, ch, SKILL_RUNIC, 1)
    char_set_wait(ch, PULSE_3SEC)


@ported("do_resize")
def do_resize(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)

    if not char_get_skill(ch, SKILL_BUILD):
        send_to_char(g, ch, "You do not have the skill to resize equipment!\r\n")
        return
    if char_get_skill(ch, SKILL_BUILD) < 80:
        send_to_char(g, ch, "Your build skill must be at least level 80 before you can resize equipment.\r\n")
        return
    if not arg or not arg2:
        send_to_char(g, ch, "Syntax: resize (obj) (small | medium)\r\n")
        return
    obj = find_carried(g, ch, search_target(arg), "You don't have that object!\r\n")
    if reject(obj, g, ch):
        return
    if not wearable_obj(obj):
        send_to_char(g, ch, "That is not equipment! You can only resize equipment.\r\n")
        return
    if getCurST(g, ch) < obj_get_weight(obj) + cdiv(getMaxST(g, ch), 40):
        send_to_char(g, ch, "You do not have enough stamina to resize this object at this time.\r\n")
        return

    if str_eq_nocase(arg2, "small"):
        size = SIZE_SMALL
    elif str_eq_nocase(arg2, "medium"):
        size = SIZE_MEDIUM
    else:
        send_to_char(g, ch, "Syntax: resize (obj) (small | medium)\r\n")
        return
    if obj_get_size(obj) == size:
        send_to_char(
            g,
            ch,
            "The equipment is already small sized.\r\n"
            if size == SIZE_SMALL
            else "The equipment is already medium sized.\r\n",
        )
        return
    act(g, "@WYou carefully adjust the size of @c$p@W.@n", True, ch, obj, None, act_target(act_to.actor))
    act(g, "@C$n@W carefully adjusts the size of @c$p@W.@n", True, ch, obj, None, act_target(act_to.room))
    obj_set_size(obj, size)
    decCurST(g, ch, obj_get_weight(obj) + cdiv(getMaxST(g, ch), 40), 0)


@ported("do_bury")
def do_bury(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """This is the mortal dig command."""
    if not char_has_arms(g, ch):
        send_to_char(g, ch, "You have no arms!\r\n")
        return
    if char_get_grappling(g, ch) or char_get_grappled(g, ch):
        send_to_char(g, ch, "You are busy grappling with someone!\r\n")
        return
    if char_get_absorbing(g, ch) or char_get_absorbby(g, ch):
        send_to_char(g, ch, "You are busy struggling with someone!\r\n")
        return

    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)
    if not arg:
        send_to_char(g, ch, "Syntax: dig [bury (item) | uncover]\r\n")
        return

    sect = room_sect(g, char_get_in_room(ch))
    if sect not in (SECT_FIELD, SECT_HILLS, SECT_FOREST, SECT_DESERT, SECT_MOUNTAIN):
        send_to_char(g, ch, "You are not in a room with enough available dirt or sand to dig.\r\n")
        return
    sand = sect == SECT_DESERT

    fobj: obj_data | None = None  # the last buried here
    for buried in room_contents(g, char_get_in_room(ch)):
        if obj_extra_flagged(buried, extra_flag.buried):
            fobj = buried

    if str_eq_nocase(arg, "bury"):
        if not arg2:
            send_to_char(g, ch, "Bury what?\r\n")
            return
        obj = find_carried(g, ch, search_target(arg2), "You don't have that object to bury.\r\n")
        if reject(obj, g, ch):
            return
        if fobj is not None:
            send_to_char(g, ch, "There is already something buried near here.\r\n")
            return
        if not sand:
            act(
                g,
                "@yYou start digging in a spot of soft dirt. Once you have an appropriately sized hole you drop @G$p@y in and then cover it.@n",
                True,
                ch,
                obj,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n@y starts digging in a spot of soft dirt. Once $e has an appropriately sized hole $e drops @G$p@y in and then covers it.@n",
                True,
                ch,
                obj,
                None,
                act_target(act_to.room),
            )
        else:
            act(
                g,
                "@YYou start digging in a spot of soft sand. Once you have an appropriately sized hole you drop @G$p@Y in and then cover it.@n",
                True,
                ch,
                obj,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n@Y starts digging in a spot of soft sand. Once $e has an appropriately sized hole $e drops @G$p@Y in and then covers it.@n",
                True,
                ch,
                obj,
                None,
                act_target(act_to.room),
            )
        obj_from_char(g, obj)
        obj_to_room(g, obj, char_get_in_room(ch))
        obj_extra_set(obj, extra_flag.buried, True)
        return
    if not str_eq_nocase(arg, "uncover"):
        send_to_char(g, ch, "Syntax: dig [bury (item) | uncover]\r\n")
        return
    if fobj is None:
        send_to_char(g, ch, "There is nothing buried here.\r\n")
        return
    if not sand:
        act(
            g,
            "@yYou slowly dig and reveal @G$p@y buried in the dirt! You pull it out and set it on the ground before covering the hole back up.@n",
            True,
            ch,
            fobj,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@C$n@y starts digging and shortly reveals @G$p@y buried in the dirt! Quickly $e pulls it out and sets it on the ground before covering the hole back up.@n",
            True,
            ch,
            fobj,
            None,
            act_target(act_to.room),
        )
    else:
        act(
            g,
            "@YYou slowly dig and reveal @G$p@Y buried in the sand! You pull it out and set it on the ground before covering the hole back up.@n",
            True,
            ch,
            fobj,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@C$n@Y starts digging and shortly reveals @G$p@Y buried in the sand! Quickly $e pulls it out and sets it on the ground before covering the hole back up.@n",
            True,
            ch,
            fobj,
            None,
            act_target(act_to.room),
        )
    obj_extra_set(fobj, extra_flag.buried, False)


@ported("do_silk")
def do_silk(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if not know_skill(g, ch, SKILL_SILK):
        return

    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)
    prob, perc = char_get_skill(ch, SKILL_SILK), rand_number(g, 1, 120)

    if str_eq_nocase(arg, "weave"):
        _weave_silk(g, ch, arg2, prob, perc)
    elif str_eq_nocase(arg, "bundle"):
        _spin_silk(g, ch, prob, perc)
    else:
        send_to_char(g, ch, "Syntax: silk (weave | bundle)\r\n")


@ported("do_cook")
def do_cook(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if char_is_npc(ch):
        return
    cook_elem = cook_element(g, char_get_in_room(ch))
    if not cook_elem:
        send_to_char(g, ch, "You need a campfire or Flambus Stove nearby to cook.\r\n")
        return
    if not char_get_skill(ch, SKILL_COOKING):
        send_to_char(g, ch, "You don't even know the basics!\r\n")
        return

    skill, prob = char_get_skill(ch, SKILL_COOKING), axion_dice(g, 0)
    if not arg:
        send_to_char(g, ch, "@D---------------------@RCooking@D---------------------@n\r\n")
        send_to_char(g, ch, "@Y 1@B) @CCooked Steak\t\t@Y17@B) @CCarambola Bread@n\r\n")
        send_to_char(g, ch, "@Y 2@B) @CTomato Soup\t\t@n\r\n")
        send_to_char(g, ch, "@Y 3@B) @CPotato Soup\t\t@n\r\n")
        send_to_char(g, ch, "@Y 4@B) @CVegetable Soup\t\t@n\r\n")
        send_to_char(g, ch, "@Y 5@B) @CMeat Stew\t\t\t@n\r\n")
        send_to_char(g, ch, "@Y 6@B) @CChili Soup\t\t@n\r\n")
        send_to_char(g, ch, "@Y 7@B) @CGrilled Fish\t\t@n\r\n")
        send_to_char(g, ch, "@Y 8@B) @CGood Grilled Fish\t\t@n\r\n")
        send_to_char(g, ch, "@Y 9@B) @CGreat Grilled Fish\t@n\r\n")
        send_to_char(g, ch, "@Y10@B) @CMagnificent Grilled Fish\t@n\r\n")
        send_to_char(g, ch, "@Y11@B) @CCooked White Rice\t\t@n\r\n")
        send_to_char(g, ch, "@Y12@B) @CSushi\t\t\t@n\r\n")
        send_to_char(g, ch, "@Y13@B) @CWhite Bread\t\t@n\r\n")
        send_to_char(g, ch, "@Y14@B) @CBasic Salad\t\t@n\r\n")
        send_to_char(g, ch, "@Y15@B) @CAppleplum Chasan\t\t@n\r\n")
        send_to_char(g, ch, "@Y16@B) @CFrozen Berry Muffin\t@n\r\n")
        send_to_char(g, ch, "@wSyntax: cook (recipe number)@n\r\n")
        return

    num = parse_int(arg)
    if num < 1 or num > len(_DISHES):
        send_to_char(g, ch, "That is not a valid dish!\r\n")
        return
    d = _DISHES[num - 1]
    prob += d.difficulty

    if not _gather_ingredients(g, ch, d, False):
        return
    if cook_elem == 1 and not d.campfire:
        send_to_char(g, ch, "You can not cook that dish over a campfire.\r\n")
        return
    _gather_ingredients(g, ch, d, True)
    if skill < prob:
        act(
            g,
            "@wYou screw up the preparation of the recipe and end up wasting the ingredients!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@C$n@w starts to prepare some food, but ends up ruining the ingredients instead!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        improve_skill(g, ch, SKILL_COOKING, 0)
        char_set_wait(ch, PULSE_2SEC)
        return

    meal = nn(read_object(g, d.meal))
    obj_to_char(g, meal, ch)
    psbonus, expbonus = d.psbonus, d.expbonus
    if char_get_bonuses(ch, BONUS_RECIPE):
        psbonus += 1
        expbonus += 3
    act(
        g,
        "@wYou carefully prepare the ingredients and then start cooking them. After a while of patience  and skillful care you successfully make @D'@C$p@D'@w!@n",
        True,
        ch,
        meal,
        None,
        act_target(act_to.actor),
    )
    act(
        g,
        "@C$n@w carefully prepares some ingredients and starts cooking them. After a while of patience and skillful care $e succeeds in making @D'@C$p@D'@w!@n",
        True,
        ch,
        meal,
        None,
        act_target(act_to.room),
    )
    improve_skill(g, ch, SKILL_COOKING, 0)

    if psbonus > 0 and skill * 0.10 > 0:
        psbonus = int((skill * 0.10) * psbonus)
    if expbonus > 0:
        expbonus = skill * expbonus
    obj_set_value(meal, VAL_FOOD_PSBONUS, psbonus)
    obj_set_value(meal, VAL_FOOD_EXPBONUS, expbonus)
    char_set_wait(ch, PULSE_2SEC)


@ported("do_feed")
def do_feed(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """Feed senzu to someone you are grouped with. Why? TEAMWORK!"""
    if char_is_npc(ch):
        return

    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)
    if not arg:
        send_to_char(g, ch, "Feed a senzu to whom?\r\n")
        return
    vict = find_char(g, ch, search_target(arg), find_flag.char_room, "That target isn't here.\r\n")
    if reject(vict, g, ch):
        return
    if char_is_android(vict):
        send_to_char(g, ch, "They are unaffected by senzu beans.\r\n")
        return
    obj = find_carried(g, ch, search_target(arg2), "You need to give them a senzu.\r\n")
    if reject(obj, g, ch):
        return
    if obj_get_type_flag(obj) != ITEM_POTION:
        send_to_char(g, ch, "You can only feed senzu beans.\r\n")
        return
    if obj_extra_flagged(obj, extra_flag.forged):
        send_to_char(g, ch, "They can't swallow that, it is fake!\r\n")
        return
    if obj_extra_flagged(obj, extra_flag.broken):
        send_to_char(g, ch, "They can't swallow that, it is broken!\r\n")
        return
    if char_get_fighting(g, vict):
        send_to_char(g, ch, "They are a bit busy at the moment!\r\n")
        return
    if not grouped_with(g, ch, vict):
        send_to_char(g, ch, "You need to be grouped with them first.\r\n")
        return
    act_triple(
        g,
        act_msgs(
            "@WYou take $p@W and pop it into @C$N@W's mouth!@n",
            "@C$n@W takes $p@W and pops it into YOUR mouth!@n",
            "@C$n@W takes $p@W and pops it into @c$N@W's mouth!@n",
            True,
        ),
        ch,
        obj,
        vict,
    )
    mag_objectmagic(g, vict, obj, "")


@ported("do_spoil")
def do_spoil(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """This allows players to decapitate a corpse for a sick trophy."""
    if char_is_npc(ch):
        return

    arg, _ = take_arg(argument)
    if not arg:
        send_to_char(g, ch, "What corpse do you want to decapitate?\r\n")
        return
    obj = find_in_room(g, ch, search_target(arg), "No corpse around here by that name.\r\n")
    if reject(obj, g, ch):
        return
    if obj_get_value(obj, VAL_CORPSE_HEAD) == 0:
        send_to_char(g, ch, "That corpse is already missing its head.\r\n")
        return

    # A blade cuts it off; the weapon in the first hand, if there is one, else the second
    weapon = char_get_equipment(ch, WEAR_WIELD1) or char_get_equipment(ch, WEAR_WIELD2)
    damtype = obj_get_value(weapon, VAL_WEAPON_DAMTYPE) if weapon is not None else -1
    if damtype in (TYPE_SLASH - TYPE_HIT, TYPE_PIERCE - TYPE_HIT, TYPE_STAB - TYPE_HIT):
        act(
            g,
            "@C$n@W reaches down and @rcuts@W the head off of @R$p@W!@n",
            True,
            ch,
            obj,
            None,
            act_target(act_to.room),
        )
        act(g, "@WYou reach down and @rcut@W the head off of @R$p@W!@n", True, ch, obj, None, act_target(act_to.actor))
    else:
        act(
            g,
            "@C$n@W reaches down and @rtears@W the head off of @R$p@W!@n",
            True,
            ch,
            obj,
            None,
            act_target(act_to.room),
        )
        act(g, "@WYou reach down and @rtear@W the head off of @R$p@W!@n", True, ch, obj, None, act_target(act_to.actor))
    obj_set_value(obj, VAL_CORPSE_HEAD, 0)

    head = create_obj(g)
    obj_set_item_number(head, None)
    obj_set_in_room(head, None)
    part = obj_get_name(obj)
    for word in ("headless", "corpse", "half", "burnt", "chunks", "beaten", "bloody"):
        part = search_replace(part, word, "")
    part = trim(part)
    obj_set_name(head, str_format("bloody head {}", part))
    obj_set_description(head, str_format("@wThe bloody head of {}@w is lying here@n", part))
    obj_set_short_description(head, str_format("@wThe bloody head of {}@w@n", part))

    obj_set_type_flag(head, ITEM_OTHER)
    obj_wear_set(head, wear_flag.take, True)
    obj_extra_set(head, extra_flag.unique_save, True)
    obj_set_value(head, 0, 0)
    obj_set_value(head, 1, 0)
    obj_set_value(head, 2, 0)
    obj_set_value(head, 3, 0)
    obj_set_value(head, 4, 1)
    obj_set_value(head, 5, 1)
    obj_set_weight(head, rand_number(g, 4, 10))
    obj_set_cost_per_day(head, 0)
    add_unique_id(g, head)
    obj_to_room(g, head, char_get_in_room(ch))
    obj_from_room(g, head)
    obj_to_char(g, head, ch)

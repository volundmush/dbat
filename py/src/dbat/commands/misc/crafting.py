"""Crafting, fishing and cooking, as libs/dbat/src/commands/misc/crafting.cpp: restring, fish (and fish_update, the
heartbeat's fishing), extract (ink), runic, resize, bury (dig), silk, cook, feed and spoil; valid_silk.

Restringing opens the custom object editor, which raises until the OLC menus are ported (P6); feeding a senzu casts
its spell, which raises until the spells are (P5h)."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dataclasses import dataclass

from dbat.commands.act_item import do_get
from dbat.commands.base import Command, Name
from dbat.commands.cmdargs import find_carried, find_char, find_in_room, reject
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
    POS_RESTING,
    POS_STANDING,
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
    AffFlag,
    ExtraFlag,
    FindFlag,
    PlayerFlag,
    RoomFlag,
    WearFlag,
    act_to,
)
from dbat.entities import Character, Object
from dbat.entities.character_utils import (
    send_to_imm,
)
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.iterate import room_contents
from dbat.entities.objects import create_obj, obj_get_vnum, read_object
from dbat.entities.relocate import obj_to_room
from dbat.entities.room_utils import cook_element, room_of, room_sect
from dbat.net.messages import act, act_msgs, act_target, act_triple
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.skills import Skill
from dbat.structs import GameWorld, obj_vnum, room_vnum
from dbat.systems.search import search_target
from dbat.systems.spell_parser import mag_objectmagic
from dbat.util.args import take_arg, take_word
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import add_commas, parse_int, search_replace, str_eq_nocase, trim
from dbat.vnum import opt_gt, opt_lt
lazy from dbat.olc.obj_edit import start_restring

__all__ = [
    "CmdCook",
    "CmdDecapitate",
    "CmdDig",
    "CmdExtract",
    "CmdFeed",
    "CmdFish",
    "CmdResize",
    "CmdRestring",
    "CmdRunic",
    "CmdSilk",
    "fish_update",
    "valid_silk",
]

# ---- fishing ----

_NO_POLE = "You are not holding a fishing pole.\r\n"
_NOT_POLE = "You do not have a fishing pole in your hand!\r\n"
_NOT_EVEN = "You are not even fishing!\r\n"


def _has_pole(ch: Character) -> bool:
    pole = ch.worn[WEAR_WIELD2]
    return pole is not None and pole.type_flag == ITEM_FISHPOLE


def _stop_fishing(ch: Character) -> None:
    set_flag(ch, PlayerFlag.FISHING, False)
    ch.accuracy_mod = 0
    ch.fishstate = FISH_NOFISH


# Where fish of which kinds are caught: four kinds from first, from the most common up (fresh, planet, first)
_FISHING_WATERS = (
    (True, RoomFlag.EARTH, 1000),
    (True, RoomFlag.AETHER, 1012),
    (False, RoomFlag.EARTH, 1004),
    (False, RoomFlag.NAMEK, 1008),
)


def _catch_fish(g: GameWorld, ch: Character, quality: int) -> None:
    here = ch.in_room
    fresh = has_flag(room_of(g, here), RoomFlag.FISHFRESH)
    num = 1000
    first = next(
        (
            first
            for w_fresh, planet, first in _FISHING_WATERS
            if w_fresh == fresh and has_flag(room_of(g, here), planet)
        ),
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
    pole = nn(ch.worn[WEAR_WIELD2])
    if pole.value[(0)] * 2 >= axion_dice(g, 0):
        quality += 2
    elif pole.value[(0)] >= axion_dice(g, 0):
        quality += 1

    if quality <= 1:
        weight = rand_number(g, 0, 2)
    elif quality <= 3:
        weight = rand_number(g, 3, 4)
        fish.cost = int(fish.cost + (fish.cost * 0.20))
        fish.value[(0)] = fish.value[(0)] + 1
    elif quality <= 6:
        weight = rand_number(g, 5, 9)
        fish.cost = int(fish.cost + (fish.cost * 0.5))
        fish.value[(0)] = fish.value[(0)] + 3
    else:
        weight = rand_number(g, 10, 15)
        fish.cost = fish.cost + (fish.cost * 2)
        fish.value[(0)] = fish.value[(0)] + 5
    fish.weight = fish.weight + weight

    pole.value[(0)] = 0
    obj_to_room(g, fish, ch.in_room)
    fish_weight = fish.weight  # before the get, whose triggers may take the fish
    do_get(g, ch, "fish", None, 0)
    ch.send("@D[@cFish Weight@D: @G{:d}@D]@n\r\n", fish_weight)
    _stop_fishing(ch)


def _fish_tick(g: GameWorld, ch: Character) -> None:
    """A pulse of ch's fishing"""
    if ch.accuracy_mod <= 0 and ch.fishstate == FISH_REELING:  # We've caught it
        if ch.accuracy >= rand_number(g, 60, 100):
            quality = rand_number(g, 0, 3) + rand_number(g, 0, 3) + rand_number(g, 0, 3)
        elif ch.accuracy >= rand_number(g, 45, 60):
            quality = rand_number(g, 0, 3) + rand_number(g, 0, 3)
        else:
            quality = rand_number(g, 0, 3)
        _catch_fish(g, ch, quality)
        return
    if rand_number(g, 1, 5) < 3:
        return

    state = ch.fishstate
    if state == FISH_REELING and rand_number(g, 1, 100) <= 80:
        if ch.accuracy >= 80:
            ch.accuracy_mod = ch.accuracy_mod - rand_number(g, 6, 10)
        elif ch.accuracy >= 40:
            ch.accuracy_mod = ch.accuracy_mod - rand_number(g, 5, 8)
        else:
            ch.accuracy_mod = ch.accuracy_mod - rand_number(g, 1, 4)
        act(g, "@CYou reel the line on your pole some.@n", True, ch, None, None, act_target(act_to.actor))
        act(g, "@c$n@C reels the line on $s pole slowly.@n", True, ch, None, None, act_target(act_to.room))
        ch.send("@D[@wDistance@D: @Y{:d}@D]@n\r\n", ch.accuracy_mod if ch.accuracy_mod > 0 else 0)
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
        ch.accuracy_mod = 0
        ch.fishstate = FISH_NOFISH
        set_flag(ch, PlayerFlag.FISHING, False)
        if state == FISH_REELING and _has_pole(ch):  # the bait goes with a fish that was being reeled
            nn(ch.worn[WEAR_WIELD2]).value[(0)] = 0
    elif state == FISH_BITE and rand_number(g, 1, 20) >= 12:
        act(g, "@CYou feel as if the fish has stopped biting...@n", True, ch, None, None, act_target(act_to.actor))
        ch.fishstate = FISH_NOFISH
    elif state not in (FISH_HOOKED, FISH_BITE) and (
        (has_flag(room_of(g, ch.in_room), RoomFlag.FISHFRESH) and rand_number(g, 1, 10) >= 8)
        or (not has_flag(room_of(g, ch.in_room), RoomFlag.FISHFRESH) and rand_number(g, 1, 20) >= 18)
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
        ch.fishstate = FISH_BITE


def _fish_cast(g: GameWorld, ch: Character) -> None:
    if has_flag(ch, PlayerFlag.FISHING):
        ch.send("You are already fishing! Syntax: fish stop\r\n")
        return
    if not has_flag(room_of(g, ch.in_room), RoomFlag.FISHING):
        ch.send("This is not an area you can fish at.\r\n")
        return
    if has_flag(ch, AffFlag.FLYING):
        ch.send("You can't fish while flying.\r\n")
        return
    if ch.fighting:
        ch.send("You can't fish while fighting!\r\n")
        return
    pole = ch.worn[WEAR_WIELD2]
    if pole is None:
        ch.send(_NO_POLE)
        return
    if pole.type_flag != ITEM_FISHPOLE:
        ch.send(_NOT_POLE)
        return
    if pole.value[(0)] == 0:
        ch.send("There is no bait on your line!\r\n")
        return
    ch.reveal_hiding(0)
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
    ch.accuracy_mod = rand_number(g, 30, 80)
    set_flag(ch, PlayerFlag.FISHING, True)
    ch.send("@D[@wDistance@D: @Y{:d}@D]@n\r\n", ch.accuracy_mod)


def _fish_hook(g: GameWorld, ch: Character) -> None:
    if not has_flag(ch, PlayerFlag.FISHING):
        ch.send(_NOT_EVEN)
        return
    state = ch.fishstate
    if state == FISH_NOFISH:
        ch.send("You do not have a fish biting on your line.\r\n")
        return
    if state == FISH_REELING:
        ch.send("You are already trying to reel the fish in!\r\n")
        return
    if state == FISH_HOOKED:
        ch.send("You already have the fish hooked! Reel it in!\r\n")
        return
    if axion_dice(g, -18) > ch.accuracy:
        ch.reveal_hiding(0)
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
        ch.fishstate = FISH_NOFISH
        return
    ch.reveal_hiding(0)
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
    ch.fishstate = FISH_REELING


def _fish_apply(g: GameWorld, ch: Character, what: str) -> None:
    pole = ch.worn[WEAR_WIELD2]
    if pole is None:
        ch.send(_NO_POLE)
        return
    if pole.type_flag != ITEM_FISHPOLE:
        ch.send(_NOT_POLE)
        return
    if pole.value[(0)] != 0:
        ch.send("Your fishing pole already has bait on its hook.\r\n")
        return
    if not what:
        ch.send("Syntax: fish apply (bait)\r\n")
        return
    bait = find_carried(g, ch, search_target(what), "You don't have that bait.\r\n")
    if reject(bait, g, ch):
        return
    if bait.type_flag != ITEM_FISHBAIT:
        ch.send("That isn't fishing bait!\r\n")
        return
    ch.reveal_hiding(0)
    act(g, "@CYou carefully apply the $p@C to your hook.@n", True, ch, bait, None, act_target(act_to.actor))
    act(g, "@c$n@C carefully applies $p@C to $s fishing pole's hook.@n", True, ch, bait, None, act_target(act_to.room))
    pole.value[(0)] = bait.cost
    bait.extract()


def _fish_stop(g: GameWorld, ch: Character) -> None:
    if not has_flag(ch, PlayerFlag.FISHING):
        ch.send(_NOT_EVEN)
        return
    ch.reveal_hiding(0)
    act(g, "@CYou reel in your line and stop fishing.@n", True, ch, None, None, act_target(act_to.actor))
    act(g, "@c$n@C reels in $s fishing line and stops fishing.@n", True, ch, None, None, act_target(act_to.room))
    _stop_fishing(ch)


# ---- ink ----


def _combine_ink(g: GameWorld, ch: Character, first: str, second: str) -> None:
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
        ch.send("That is not an ink bottle!\r\n")
        return
    if obj.value[(6)] <= 0:
        ch.send("There isn't any ink in the first bottle!\r\n")
        return
    if obj2.value[(6)] <= 0:
        ch.send("There isn't any ink in the second bottle!\r\n")
        return
    # The fuller bottle takes the other's ink, up to 24
    into, from_ = obj, obj2
    if obj2.value[(6)] > obj.value[(6)]:
        into, from_ = from_, into
    into.value[(6)] = min(into.value[(6)] + from_.value[(6)], 24)
    ch.send("You combine the ink of the two bottles into one bottle, and discard the leftovers.\r\n")
    from_.extract()


def _extract_ink(g: GameWorld, ch: Character, obj: Object, skill: int, chance: int) -> None:
    if obj.value[VAL_MAXMATURE] != 0 and obj.value[VAL_MATURITY] < obj.value[VAL_MAXMATURE]:
        ch.send("It's not mature enough to extract from!\r\n")
        return
    bottle = None  # the last empty one carried
    for item in ch.inventory:
        if obj_get_vnum(g, item) == obj_vnum(3423):
            bottle = item
    cost = int((ch.maximum_ki() * 0.35) + 500)
    if bottle is None:
        ch.send("You do not have an empty bottle to put the extracted ink in.\r\n")
        return
    if bottle.value[(6)] + 4 >= 24:
        cost += int(ch.maximum_ki() * 0.5)
    if ch.current_ki() < cost:
        ch.send("You do not have enough ki! @D[@rNeeded@D: @R{}@D]@n\r\n", add_commas(cost))
        return

    ch.lose_ki(cost, 0)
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
        ch.improve_skill(Skill.EXTRACT, 0)
        obj.extract()
        ch.wait = PULSE_3SEC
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
    obj.extract()
    bottle.value[(6)] = bottle.value[(6)] + rand_number(g, 4, 6)
    if bottle.value[(6)] >= 24:  # A full bottle is sealed with ki
        filled = nn(read_object(g, obj_vnum(3424)))
        bottle.extract()
        filled.value[(6)] = 24
        ch.inventory.add(filled)
        ch.lose_ki(0, 0)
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
        ch.send("You will need to fill the bottle before giving it a final infusion of ki to complete the process.\r\n")
    ch.improve_skill(Skill.EXTRACT, 0)
    ch.wait = PULSE_3SEC


# ---- runes ----


@dataclass(frozen=True, slots=True)
class _rune_effect:
    """What a rune does to whoever wears it"""

    name: str
    per_skill: float  # duration, per point of runic
    affect: AffFlag  # aff_flag.dontuse: Gebo, which teaches instead
    spell: Skill | None  # the affect's type (a skill, despite the name; none for Gebo)
    gained: str


_KENAZ = _rune_effect("Kenaz", 0.16, AffFlag.INFRAVISION, Skill.RUNIC, "@GYou can now see in the dark!")
_ALGIZ = _rune_effect("Algiz", 0.05, AffFlag.EARMOR, Skill.PUNCH, "@GYou now have Ethereal Armor!")
_OAGAZ = _rune_effect("Oagaz", 0.04, AffFlag.ECHAINS, Skill.KNEE, "@GYou now are protected by Ethereal Chains!")
_LAGUZ = _rune_effect("Laguz", 0.04, AffFlag.WATERBREATH, Skill.SPECIAL_BEAM_CANNON, "@GYou now have water breathing!")
_WUNJO = _rune_effect(
    "Wunjo",
    0.08,
    AffFlag.WUNJO,
    Skill.SLAM,
    "@GYou are now blessed with a deeper understanding of things you experience!",
)
_PURISAZ = _rune_effect(
    "Purisaz", 0.06, AffFlag.POTENT, Skill.HEELDROP, "@GYou feel as if your inner energy is more potent!"
)
_GEBO = _rune_effect("Gebo", 0, AffFlag.DONTUSE, None, "")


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
    ch: Character,
    vict: Character,
    r: _rune,
    effect: _rune_effect,
    bottle: Object,
    inkcost: int,
    skill: int,
    cost: int,
) -> None:
    flash = "" if effect.affect != AffFlag.DONTUSE else " The rune flashes out of existence immediately!"
    ch.lose_ki(cost, 0)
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
    ch.send("@D[@B{:d}@b ink used.@D]@n\r\n", inkcost)

    if effect.affect == AffFlag.DONTUSE:
        vict.practice_points = vict.practice_points + 125
        vict.send(
            "@GYou feel like you've just gained a lot of knowledge. Now if only you could apply it. @D[@m+125 PS@D]@n\r\n"
        )
    else:
        duration = int(skill * effect.per_skill)
        if vict is not ch and r.shows_unclamped:
            vict.send("{} @D(@WLasts@D: @w{:d}@D)@n\r\n", effect.gained, duration)
        duration = max(duration, 1)
        if vict is ch or not r.shows_unclamped:
            vict.send("{} @D(@WLasts@D: @w{:d}@D)@n\r\n", effect.gained, duration)
        vict.assign_affect(effect.affect, effect.spell, duration, 0, 0, 0, 0, 0, 0)

    bottle.value[(6)] = bottle.value[(6)] - inkcost
    if bottle.value[(6)] <= 0:  # The bottle is left empty
        bottle.extract()
        ch.inventory.add(nn(read_object(g, obj_vnum(3423))))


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


def valid_silk(g: GameWorld, obj: Object) -> bool:
    """This determines of an object is a suitable bundle of silk or not"""
    vnum = obj_get_vnum(g, obj)
    return vnum is not None and vnum in _BUNDLES


def _weave_silk(g: GameWorld, ch: Character, what: str, prob: int, perc: int) -> None:
    if not what:
        ch.send("Syntax: silk weave (head | wrist | belt)\r\n")
        return
    obj = next((o for o in ch.inventory if valid_silk(g, o) and not has_flag(o, ExtraFlag.FORGED)), None)
    if obj is None:
        ch.send("You do not have an acceptable bundle of silk in your inventory!\r\n")
        return
    piece = next((p for p in _SILK_PIECES if str_eq_nocase(what, p[0])), None)
    if piece is None:
        ch.send("Syntax: silk weave (head | wrist | belt)")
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
        obj.extract()
        ch.wait = PULSE_4SEC
        return

    _, vnum, keyword = piece
    weaved = nn(read_object(g, obj_vnum(vnum)))
    obj_to_room(g, weaved, ch.in_room)
    bundle = obj_get_vnum(g, obj)
    grade = next((s for s in _SILK_GRADES if bundle == obj_vnum(s.bundle)), _PLAIN_SILK)
    weaved.affected[0].location = 17
    weaved.affected[0].modifier = 500 * grade.armor_mult
    weaved.cost = int(weaved.cost * grade.price)
    weaved.value[(0)] = grade.level
    weaved.level = grade.level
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
    do_get(g, ch, keyword, None, 0)
    obj.extract()
    ch.wait = PULSE_4SEC


def _spin_silk(g: GameWorld, ch: Character, prob: int, perc: int) -> None:
    cost = int(((ch.maximum_ki() * 0.01) * (prob * 0.20)) + (ch.aff_abils.intel * ch.total_level()))
    if ch.current_ki() < cost:
        ch.send("You do not have enough ki to weave any bundles of silk.\r\n")
        return
    ch.wait = PULSE_3SEC

    # Kurzaks are sometimes extraordinarily good at it
    superoll, skill = rand_number(g, 1, 100), ch.skill(Skill.SILK)
    super_chance = (
        0 if ch.sensei is not Sensei.KURZAK else 8 if skill >= 100 else 6 if skill >= 60 else 3 if skill >= 40 else 0
    )
    if super_chance > superoll:
        obj = nn(read_object(g, obj_vnum(16708)))
        obj_to_room(g, obj, ch.in_room)
        act(
            g,
            "@YYou concentrate your ki into your silk sacs and begin to spit silk out of your mouth. You gently weave the silk and in no time at all you have a $p@Y piled at your feet!@n",
            True,
            ch,
            obj,
            None,
            act_target(act_to.actor),
        )
        ch.send("@YIt's SUPER grand!@n\r\n")
        act(
            g,
            "@C$n@W seems to concentrate for a moment before spitting out a golden colored silk from $s mouth. Gently $e weaves the silk and in no time at all $e has a $p@W piled at $s feet!@n",
            True,
            ch,
            obj,
            None,
            act_target(act_to.room),
        )
        ch.lose_ki(cost, 0)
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
        ch.lose_ki(cost, 0)
        ch.improve_skill(Skill.SILK, 1)
        return
    vnum = next(v for least, v in _SILK_BUNDLES if prob >= least)
    obj = nn(read_object(g, obj_vnum(vnum)))
    obj_to_room(g, obj, ch.in_room)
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
    ch.lose_ki(cost, 0)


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


def _gather_ingredients(g: GameWorld, ch: Character, d: _dish, use_up: bool) -> bool:
    """Goes through what ch carries for the dish's ingredients, using them up if use_up. Returns whether ch has them
    all; if not, ch is told what's missing."""
    needed = [0] * len(_INGREDIENT_KINDS)
    for kind, count in d.portions:
        needed[kind] += count

    for obj in ch.inventory:
        v = obj_get_vnum(g, obj)
        k = -1 if v is None or v == obj_vnum(0) else _ingredient_of(v)
        if k < 0 or needed[k] <= 0:
            continue
        needed[k] -= 1
        if use_up:
            obj.extract()
    if use_up or not any(n > 0 for n in needed):
        return True

    for k, (_, name, plural, after) in enumerate(_INGREDIENT_KINDS):
        if needed[k] > 0:
            ch.send(
                "@WYou need @m{:d}@W {}{}{} for this recipe.@n\r\n",
                needed[k],
                name,
                plural if needed[k] > 1 else "",
                after,
            )
    return False


class CmdRestring(Command):
    names = ("restring",)
    min_position = POS_STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        d = ch.desc
        if (
            d is None or opt_lt(ch.in_room, room_vnum(178)) or opt_gt(ch.in_room, room_vnum(184))
        ):  # the menu needs someone typing
            return
        if ch.gold < 5000:
            ch.send("You need at least 5,000 zenni to initiate an equipment restring.\r\n")
            return
        obj = find_carried(
            g,
            ch,
            search_target(arg),
            "You don't have a that equipment to restring in your inventory.\r\nSyntax: restring (obj name)\r\n",
        )
        if reject(obj, g, ch):
            return
        if has_flag(obj, ExtraFlag.CUSTOM):
            ch.send("You can not restring a custom piece. Why? Because you already restrung it you dummy.\r\n")
            return
        start_restring(g, nn(ch.desc), obj)


class CmdFish(Command):
    names = (Name("fish", "fis"),)
    min_position = POS_STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if ch.is_npc():
            return

        arg, rest = take_arg(argument)
        arg2, rest = take_arg(rest)
        if not arg:
            ch.send("Syntax: fish ( cast | hook | reel | apply | stop)\r\n")
        elif str_eq_nocase(arg, "cast"):
            _fish_cast(g, ch)
        elif str_eq_nocase(arg, "hook"):
            _fish_hook(g, ch)
        elif str_eq_nocase(arg, "apply"):
            _fish_apply(g, ch, arg2)
        elif str_eq_nocase(arg, "stop"):
            _fish_stop(g, ch)
        else:
            ch.send("Syntax: fish ( cast | hook | reel | apply | stop )\r\n")


def fish_update(g: GameWorld) -> None:
    """A pulse of everyone's fishing (the heartbeat's)."""
    for ch in g.each_character():
        if not has_flag(ch, PlayerFlag.FISHING):
            continue
        if not has_flag(room_of(g, ch.in_room), RoomFlag.FISHING) or not _has_pole(ch):
            _stop_fishing(ch)
        else:
            _fish_tick(g, ch)


class CmdExtract(Command):
    names = (Name("extract", "extrac"),)
    min_position = POS_STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if not ch.skill(Skill.EXTRACT):
            ch.send("You do not know how to extract!\r\n")
            return

        skill, chance = ch.skill(Skill.EXTRACT), axion_dice(g, 0)
        arg, rest = take_word(argument)
        arg2, rest = take_arg(rest)
        arg3, rest = take_arg(rest)
        if not arg:
            ch.send("Syntax: extract (object)\r\n")
            ch.send("Syntax: extract combine (bottle1) (bottle2)\r\n")
            return
        if str_eq_nocase(arg, "combine"):
            _combine_ink(g, ch, arg2, arg3)
            return

        obj = find_carried(g, ch, search_target(arg), "You do not have that item.\r\n")
        if reject(obj, g, ch):
            return
        if obj_get_vnum(g, obj) != obj_vnum(3425):
            ch.send("That is not something you can extract from.\r\n")
            return
        _extract_ink(g, ch, obj, skill, chance)


class CmdRunic(Command):
    names = (Name("runic", "runi"),)
    min_position = POS_STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if not ch.skill(Skill.RUNIC):
            ch.send("You do not know how to write down runes.\r\n")
            return

        skill = ch.skill(Skill.RUNIC)
        arg, rest = take_arg(argument)
        arg2, rest = take_arg(rest)
        if ch.fighting:
            ch.send("You are too busy fighting to write runes!\r\n")
            return
        if not arg or not arg2:
            ch.send("Syntax: runic (target) (skill)\r\n")
            ch.send("@D----@GRunic Skills@D----@n\r\n")
            ch.send(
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
        bottle: Object | None = None
        amount = 0
        for obj in ch.inventory:
            if obj_get_vnum(g, obj) == obj_vnum(3424) and obj.value[(6)] > amount:
                bottle = obj
                amount = obj.value[(6)]
        brush = any(obj_get_vnum(g, obj) == obj_vnum(3427) for obj in ch.inventory)
        if bottle is None:
            ch.send("You do not have a bottle with enough ink in it.\r\n")
            return
        if not brush:
            ch.send("You do not have a brush!\r\n")
            return

        cost = int(ch.maximum_ki() * 0.05)
        bonus, inkcost = 0, 0
        if ch.race is Race.HOSHIJIN:
            bonus = 10
        else:
            inkcost += 2

        vict = find_char(g, ch, search_target(arg), FindFlag.CHAR_ROOM, "You can't seem to find that person.\r\n")
        if reject(vict, g, ch):
            return
        if ch.current_ki() < cost:
            ch.send("You do not have enough ki to write runes.\r\n")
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
            bottle.extract()
            ch.improve_skill(Skill.RUNIC, 1)
            ch.lose_ki(cost, 0)
            ch.wait = PULSE_3SEC
            return
        if skill + bonus < axion_dice(g, 0):
            ch.lose_ki(cost, 0)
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
            ch.improve_skill(Skill.RUNIC, 1)
            bottle.value[(6)] = max(bottle.value[(6)] - rand_number(g, 1, 3), 0)
            ch.wait = PULSE_3SEC
            return

        r = next((r for r in _RUNES if str_eq_nocase(arg2, r.word)), None)
        if r is None:  # quirk: this list leaves out Laguz
            ch.send("Syntax: runic (target) (skill)\r\n")
            ch.send("@D----@GRunic Skills@D----@n\r\n")
            ch.send(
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
            ch.send("You do not have a bottle with enough ink. @D[@bInkcost@D: @R{:d}@D]@n\r\n", inkcost)
            return
        effect = r.on_self if vict is ch else r.on_other
        if effect is not None:
            _write_rune(g, ch, vict, r, effect, bottle, inkcost, skill, cost)
        if not r.practised:
            return
        ch.improve_skill(Skill.RUNIC, 1)
        ch.wait = PULSE_3SEC


class CmdResize(Command):
    names = (Name("resize", "resiz"),)
    priority = 10
    min_position = POS_STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, rest = take_arg(argument)
        arg2, rest = take_arg(rest)

        if not ch.skill(Skill.BUILD):
            ch.send("You do not have the skill to resize equipment!\r\n")
            return
        if ch.skill(Skill.BUILD) < 80:
            ch.send("Your build skill must be at least level 80 before you can resize equipment.\r\n")
            return
        if not arg or not arg2:
            ch.send("Syntax: resize (obj) (small | medium)\r\n")
            return
        obj = find_carried(g, ch, search_target(arg), "You don't have that object!\r\n")
        if reject(obj, g, ch):
            return
        if not obj.is_wearable():
            ch.send("That is not equipment! You can only resize equipment.\r\n")
            return
        if ch.current_stamina() < obj.weight + ch.maximum_stamina() // 40:
            ch.send("You do not have enough stamina to resize this object at this time.\r\n")
            return

        if str_eq_nocase(arg2, "small"):
            size = SIZE_SMALL
        elif str_eq_nocase(arg2, "medium"):
            size = SIZE_MEDIUM
        else:
            ch.send("Syntax: resize (obj) (small | medium)\r\n")
            return
        if obj.size == size:
            ch.send(
                "The equipment is already small sized.\r\n"
                if size == SIZE_SMALL
                else "The equipment is already medium sized.\r\n"
            )
            return
        act(g, "@WYou carefully adjust the size of @c$p@W.@n", True, ch, obj, None, act_target(act_to.actor))
        act(g, "@C$n@W carefully adjusts the size of @c$p@W.@n", True, ch, obj, None, act_target(act_to.room))
        obj.size = size
        ch.lose_stamina(obj.weight + ch.maximum_stamina() // 40, 0)


class CmdDig(Command):
    """This is the mortal dig command."""

    names = ("dig",)

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if not ch.has_arms():
            ch.send("You have no arms!\r\n")
            return
        if ch.grappling or ch.grappled:
            ch.send("You are busy grappling with someone!\r\n")
            return
        if ch.absorbing or ch.absorbby:
            ch.send("You are busy struggling with someone!\r\n")
            return

        arg, rest = take_arg(argument)
        arg2, rest = take_arg(rest)
        if not arg:
            ch.send("Syntax: dig [bury (item) | uncover]\r\n")
            return

        sect = room_sect(g, ch.in_room)
        if sect not in (SECT_FIELD, SECT_HILLS, SECT_FOREST, SECT_DESERT, SECT_MOUNTAIN):
            ch.send("You are not in a room with enough available dirt or sand to dig.\r\n")
            return
        sand = sect == SECT_DESERT

        fobj: Object | None = None  # the last buried here
        for buried in room_contents(g, ch.in_room):
            if has_flag(buried, ExtraFlag.BURIED):
                fobj = buried

        if str_eq_nocase(arg, "bury"):
            if not arg2:
                ch.send("Bury what?\r\n")
                return
            obj = find_carried(g, ch, search_target(arg2), "You don't have that object to bury.\r\n")
            if reject(obj, g, ch):
                return
            if fobj is not None:
                ch.send("There is already something buried near here.\r\n")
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
            obj.leave()
            obj_to_room(g, obj, ch.in_room)
            set_flag(obj, ExtraFlag.BURIED, True)
            return
        if not str_eq_nocase(arg, "uncover"):
            ch.send("Syntax: dig [bury (item) | uncover]\r\n")
            return
        if fobj is None:
            ch.send("There is nothing buried here.\r\n")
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
        set_flag(fobj, ExtraFlag.BURIED, False)


class CmdSilk(Command):
    names = (Name("silk", "sil"),)
    min_position = POS_RESTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if not ch.knows_skill(Skill.SILK):
            return

        arg, rest = take_arg(argument)
        arg2, rest = take_arg(rest)
        prob, perc = ch.skill(Skill.SILK), rand_number(g, 1, 120)

        if str_eq_nocase(arg, "weave"):
            _weave_silk(g, ch, arg2, prob, perc)
        elif str_eq_nocase(arg, "bundle"):
            _spin_silk(g, ch, prob, perc)
        else:
            ch.send("Syntax: silk (weave | bundle)\r\n")


class CmdCook(Command):
    names = (Name("cook", "coo"),)
    min_position = POS_RESTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if ch.is_npc():
            return
        cook_elem = cook_element(g, ch.in_room)
        if not cook_elem:
            ch.send("You need a campfire or Flambus Stove nearby to cook.\r\n")
            return
        if not ch.skill(Skill.COOKING):
            ch.send("You don't even know the basics!\r\n")
            return

        skill, prob = ch.skill(Skill.COOKING), axion_dice(g, 0)
        if not arg:
            ch.send("@D---------------------@RCooking@D---------------------@n\r\n")
            ch.send("@Y 1@B) @CCooked Steak\t\t@Y17@B) @CCarambola Bread@n\r\n")
            ch.send("@Y 2@B) @CTomato Soup\t\t@n\r\n")
            ch.send("@Y 3@B) @CPotato Soup\t\t@n\r\n")
            ch.send("@Y 4@B) @CVegetable Soup\t\t@n\r\n")
            ch.send("@Y 5@B) @CMeat Stew\t\t\t@n\r\n")
            ch.send("@Y 6@B) @CChili Soup\t\t@n\r\n")
            ch.send("@Y 7@B) @CGrilled Fish\t\t@n\r\n")
            ch.send("@Y 8@B) @CGood Grilled Fish\t\t@n\r\n")
            ch.send("@Y 9@B) @CGreat Grilled Fish\t@n\r\n")
            ch.send("@Y10@B) @CMagnificent Grilled Fish\t@n\r\n")
            ch.send("@Y11@B) @CCooked White Rice\t\t@n\r\n")
            ch.send("@Y12@B) @CSushi\t\t\t@n\r\n")
            ch.send("@Y13@B) @CWhite Bread\t\t@n\r\n")
            ch.send("@Y14@B) @CBasic Salad\t\t@n\r\n")
            ch.send("@Y15@B) @CAppleplum Chasan\t\t@n\r\n")
            ch.send("@Y16@B) @CFrozen Berry Muffin\t@n\r\n")
            ch.send("@wSyntax: cook (recipe number)@n\r\n")
            return

        num = parse_int(arg)
        if num < 1 or num > len(_DISHES):
            ch.send("That is not a valid dish!\r\n")
            return
        d = _DISHES[num - 1]
        prob += d.difficulty

        if not _gather_ingredients(g, ch, d, False):
            return
        if cook_elem == 1 and not d.campfire:
            ch.send("You can not cook that dish over a campfire.\r\n")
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
            ch.improve_skill(Skill.COOKING, 0)
            ch.wait = PULSE_2SEC
            return

        meal = nn(read_object(g, d.meal))
        ch.inventory.add(meal)
        psbonus, expbonus = d.psbonus, d.expbonus
        if ch.bonuses[BONUS_RECIPE]:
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
        ch.improve_skill(Skill.COOKING, 0)

        if psbonus > 0 and skill * 0.10 > 0:
            psbonus = int((skill * 0.10) * psbonus)
        if expbonus > 0:
            expbonus = skill * expbonus
        meal.value[VAL_FOOD_PSBONUS] = psbonus
        meal.value[VAL_FOOD_EXPBONUS] = expbonus
        ch.wait = PULSE_2SEC


class CmdFeed(Command):
    """Feed senzu to someone you are grouped with. Why? TEAMWORK!"""

    names = (Name("feed", "fee"),)
    priority = 10
    min_position = POS_STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if ch.is_npc():
            return

        arg, rest = take_arg(argument)
        arg2, rest = take_arg(rest)
        if not arg:
            ch.send("Feed a senzu to whom?\r\n")
            return
        vict = find_char(g, ch, search_target(arg), FindFlag.CHAR_ROOM, "That target isn't here.\r\n")
        if reject(vict, g, ch):
            return
        if vict.race is Race.ANDROID:
            ch.send("They are unaffected by senzu beans.\r\n")
            return
        obj = find_carried(g, ch, search_target(arg2), "You need to give them a senzu.\r\n")
        if reject(obj, g, ch):
            return
        if obj.type_flag != ITEM_POTION:
            ch.send("You can only feed senzu beans.\r\n")
            return
        if has_flag(obj, ExtraFlag.FORGED):
            ch.send("They can't swallow that, it is fake!\r\n")
            return
        if has_flag(obj, ExtraFlag.BROKEN):
            ch.send("They can't swallow that, it is broken!\r\n")
            return
        if vict.fighting:
            ch.send("They are a bit busy at the moment!\r\n")
            return
        if not grouped_with(g, ch, vict):
            ch.send("You need to be grouped with them first.\r\n")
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


class CmdDecapitate(Command):
    """This allows players to decapitate a corpse for a sick trophy."""

    names = (Name("decapitate", "decapit"),)
    min_position = POS_STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if ch.is_npc():
            return

        arg, _ = take_arg(argument)
        if not arg:
            ch.send("What corpse do you want to decapitate?\r\n")
            return
        obj = find_in_room(g, ch, search_target(arg), "No corpse around here by that name.\r\n")
        if reject(obj, g, ch):
            return
        if obj.value[VAL_CORPSE_HEAD] == 0:
            ch.send("That corpse is already missing its head.\r\n")
            return

        # A blade cuts it off; the weapon in the first hand, if there is one, else the second
        weapon = ch.worn[WEAR_WIELD1] or ch.worn[WEAR_WIELD2]
        damtype = weapon.value[VAL_WEAPON_DAMTYPE] if weapon is not None else -1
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
            act(
                g,
                "@WYou reach down and @rcut@W the head off of @R$p@W!@n",
                True,
                ch,
                obj,
                None,
                act_target(act_to.actor),
            )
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
            act(
                g,
                "@WYou reach down and @rtear@W the head off of @R$p@W!@n",
                True,
                ch,
                obj,
                None,
                act_target(act_to.actor),
            )
        obj.value[VAL_CORPSE_HEAD] = 0

        head = create_obj(g)
        head.item_number = None
        head.in_room = None
        part = obj.name
        for word in ("headless", "corpse", "half", "burnt", "chunks", "beaten", "bloody"):
            part = search_replace(part, word, "")
        part = trim(part)
        head.name = str_format("bloody head {}", part)
        head.description = str_format("@wThe bloody head of {}@w is lying here@n", part)
        head.short_description = str_format("@wThe bloody head of {}@w@n", part)

        head.type_flag = ITEM_OTHER
        set_flag(head, WearFlag.TAKE, True)
        set_flag(head, ExtraFlag.UNIQUE_SAVE, True)
        head.value[(0)] = 0
        head.value[(1)] = 0
        head.value[(2)] = 0
        head.value[(3)] = 0
        head.value[(4)] = 1
        head.value[(5)] = 1
        head.weight = rand_number(g, 4, 10)
        head.cost_per_day = 0
        head.add_unique_id()
        obj_to_room(g, head, ch.in_room)
        head.leave()
        ch.inventory.add(head)

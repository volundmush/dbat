"""Fishing (crafting.cpp's fishing): casting, hooking, baits and stopping, the catch by its water and its quality, and
each pulse of everyone's fishing that the heartbeat plays (fish_update). The fish command is
commands/misc/crafting.py's."""

from __future__ import annotations

from dbat.commands.cmdargs import find_carried, reject
from dbat.commands.objects import CmdGet
from dbat.consts import (
    AffFlag,
    FishState,
    ItemType,
    PlayerFlag,
    RoomFlag,
    WearSlot,
    act_to,
)
from dbat.entities import Character
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.relocate import obj_to_room
from dbat.net.messages import act, act_target
from dbat.structs import GameWorld, obj_vnum
from dbat.systems.search import search_target
from dbat.util.asserts import nn
from dbat.util.rng import axion_dice, rand_number

__all__ = ["fish_apply", "fish_cast", "fish_hook", "fish_stop", "fish_update"]


_NO_POLE = "You are not holding a fishing pole.\r\n"


_NOT_POLE = "You do not have a fishing pole in your hand!\r\n"


_NOT_EVEN = "You are not even fishing!\r\n"


def _has_pole(ch: Character) -> bool:
    pole = ch.equipment[WearSlot.OFFHAND]
    return pole is not None and pole.type_flag == ItemType.FISHING_POLE


def _stop_fishing(ch: Character) -> None:
    set_flag(ch, PlayerFlag.FISHING, False)
    ch.accuracy_mod = 0
    ch.fishstate = FishState.NONE


# Where fish of which kinds are caught: four kinds from first, from the most common up (fresh, planet, first)
_FISHING_WATERS = (
    (True, RoomFlag.EARTH, 1000),
    (True, RoomFlag.AETHER, 1012),
    (False, RoomFlag.EARTH, 1004),
    (False, RoomFlag.NAMEK, 1008),
)


def _catch_fish(ch: Character, quality: int) -> None:
    g = ch.world
    here = ch.in_room
    fresh = has_flag(g.room(here), RoomFlag.FISHFRESH)
    num = 1000
    first = next(
        (first for w_fresh, planet, first in _FISHING_WATERS if w_fresh == fresh and has_flag(g.room(here), planet)),
        None,
    )
    if first is not None:
        roll = rand_number(g, 1, 10)
        num = first + (0 if roll <= 4 else 1 if roll <= 7 else 2 if roll <= 9 else 3)

    fish = g.read_object(obj_vnum(num))
    if fish is None:
        g.send_to_imm("Error: Fish success with no fish! Report to Iovan!\r\n")
        return
    act(
        "@CYou manage to pull a $p@C from the water and onto the ground in front of you!@n",
        True,
        ch,
        fish,
        None,
        act_target(act_to.actor),
    )
    act(
        "@c$n@C manages to pull a $p@C from the water and onto the ground in front of $m!@n",
        True,
        ch,
        fish,
        None,
        act_target(act_to.room),
    )

    if quality <= 0 and rand_number(g, 1, 20) >= 17:
        quality += rand_number(g, 2, 7)
    pole = nn(ch.equipment[WearSlot.OFFHAND])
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
    obj_to_room(fish, ch.in_room)
    fish_weight = fish.weight  # before the get, whose triggers may take the fish
    CmdGet.run(ch, "fish")
    ch.send("@D[@cFish Weight@D: @G{:d}@D]@n\r\n", fish_weight)
    _stop_fishing(ch)


def _fish_tick(ch: Character) -> None:
    """A pulse of ch's fishing"""
    g = ch.world
    if ch.accuracy_mod <= 0 and ch.fishstate == FishState.REELING:  # We've caught it
        if ch.accuracy >= rand_number(g, 60, 100):
            quality = rand_number(g, 0, 3) + rand_number(g, 0, 3) + rand_number(g, 0, 3)
        elif ch.accuracy >= rand_number(g, 45, 60):
            quality = rand_number(g, 0, 3) + rand_number(g, 0, 3)
        else:
            quality = rand_number(g, 0, 3)
        _catch_fish(ch, quality)
        return
    if rand_number(g, 1, 5) < 3:
        return

    state = ch.fishstate
    if state == FishState.REELING and rand_number(g, 1, 100) <= 80:
        if ch.accuracy >= 80:
            ch.accuracy_mod = ch.accuracy_mod - rand_number(g, 6, 10)
        elif ch.accuracy >= 40:
            ch.accuracy_mod = ch.accuracy_mod - rand_number(g, 5, 8)
        else:
            ch.accuracy_mod = ch.accuracy_mod - rand_number(g, 1, 4)
        act("@CYou reel the line on your pole some.@n", True, ch, None, None, act_target(act_to.actor))
        act("@c$n@C reels the line on $s pole slowly.@n", True, ch, None, None, act_target(act_to.room))
        ch.send("@D[@wDistance@D: @Y{:d}@D]@n\r\n", ch.accuracy_mod if ch.accuracy_mod > 0 else 0)
    elif state == FishState.REELING and rand_number(g, 1, 58) <= 55:
        act(
            "@CYou struggle as the fish fights against your attempts to reel it in!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act("@c$n@C struggles with the fish on the end of $s pole!@n", True, ch, None, None, act_target(act_to.room))
    elif state == FishState.REELING or (state == FishState.HOOKED and rand_number(g, 1, 20) >= 12):  # Lose the fish
        act(
            "@CYou feel the line go slack and realize you've lost the fish! You reel your line back in...@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act("@c$n@C frowns and then begins to reel in $s line.@n", True, ch, None, None, act_target(act_to.room))
        ch.accuracy_mod = 0
        ch.fishstate = FishState.NONE
        set_flag(ch, PlayerFlag.FISHING, False)
        if state == FishState.REELING and _has_pole(ch):  # the bait goes with a fish that was being reeled
            nn(ch.equipment[WearSlot.OFFHAND]).value[(0)] = 0
    elif state == FishState.BITE and rand_number(g, 1, 20) >= 12:
        act("@CYou feel as if the fish has stopped biting...@n", True, ch, None, None, act_target(act_to.actor))
        ch.fishstate = FishState.NONE
    elif state not in (FishState.HOOKED, FishState.BITE) and (
        (has_flag(g.room(ch.in_room), RoomFlag.FISHFRESH) and rand_number(g, 1, 10) >= 8)
        or (not has_flag(g.room(ch.in_room), RoomFlag.FISHFRESH) and rand_number(g, 1, 20) >= 18)
    ):
        act(
            "@CYou feel a fish biting on your line! Better @Ghook@C it!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        ch.fishstate = FishState.BITE


def fish_cast(ch: Character) -> None:
    g = ch.world
    if has_flag(ch, PlayerFlag.FISHING):
        ch.send("You are already fishing! Syntax: fish stop\r\n")
        return
    if not has_flag(g.room(ch.in_room), RoomFlag.FISHING):
        ch.send("This is not an area you can fish at.\r\n")
        return
    if has_flag(ch, AffFlag.FLYING):
        ch.send("You can't fish while flying.\r\n")
        return
    if ch.fighting:
        ch.send("You can't fish while fighting!\r\n")
        return
    pole = ch.equipment[WearSlot.OFFHAND]
    if pole is None:
        ch.send(_NO_POLE)
        return
    if pole.type_flag != ItemType.FISHING_POLE:
        ch.send(_NOT_POLE)
        return
    if pole.value[(0)] == 0:
        ch.send("There is no bait on your line!\r\n")
        return
    ch.reveal_hiding(0)
    act(
        "@CYou pull your arm back and then spring it forward, casting the baited line. A moment "
        "later there is a splash as the hook enters the water.@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.actor),
    )
    act(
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


def fish_hook(ch: Character) -> None:
    g = ch.world
    if not has_flag(ch, PlayerFlag.FISHING):
        ch.send(_NOT_EVEN)
        return
    state = ch.fishstate
    if state == FishState.NONE:
        ch.send("You do not have a fish biting on your line.\r\n")
        return
    if state == FishState.REELING:
        ch.send("You are already trying to reel the fish in!\r\n")
        return
    if state == FishState.HOOKED:
        ch.send("You already have the fish hooked! Reel it in!\r\n")
        return
    if axion_dice(g, -18) > ch.accuracy:
        ch.reveal_hiding(0)
        act(
            "@CYou pull hard but the fish spits the hook out a second before you pull! You return to "
            "waiting for a bite...@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            "@c$n@C pulls hard on $s fishing line, but a moment later $e frowns and returns to fishing.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        ch.fishstate = FishState.NONE
        return
    ch.reveal_hiding(0)
    act(
        "@CYou pull hard on your line and feel that you have managed to hook the fish and start reeling it in!@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.actor),
    )
    act(
        "@c$n@C pulls hard on $s fishing line and starts to struggle with the fish on the other end!@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.room),
    )
    ch.fishstate = FishState.REELING


def fish_apply(ch: Character, what: str) -> None:
    pole = ch.equipment[WearSlot.OFFHAND]
    if pole is None:
        ch.send(_NO_POLE)
        return
    if pole.type_flag != ItemType.FISHING_POLE:
        ch.send(_NOT_POLE)
        return
    if pole.value[(0)] != 0:
        ch.send("Your fishing pole already has bait on its hook.\r\n")
        return
    if not what:
        ch.send("Syntax: fish apply (bait)\r\n")
        return
    bait = find_carried(ch, search_target(what), "You don't have that bait.\r\n")
    if reject(bait, ch):
        return
    if bait.type_flag != ItemType.FISH_BAIT:
        ch.send("That isn't fishing bait!\r\n")
        return
    ch.reveal_hiding(0)
    act("@CYou carefully apply the $p@C to your hook.@n", True, ch, bait, None, act_target(act_to.actor))
    act("@c$n@C carefully applies $p@C to $s fishing pole's hook.@n", True, ch, bait, None, act_target(act_to.room))
    pole.value[(0)] = bait.cost
    bait.extract()


def fish_stop(ch: Character) -> None:
    if not has_flag(ch, PlayerFlag.FISHING):
        ch.send(_NOT_EVEN)
        return
    ch.reveal_hiding(0)
    act("@CYou reel in your line and stop fishing.@n", True, ch, None, None, act_target(act_to.actor))
    act("@c$n@C reels in $s fishing line and stops fishing.@n", True, ch, None, None, act_target(act_to.room))
    _stop_fishing(ch)


def fish_update(g: GameWorld) -> None:
    """A pulse of everyone's fishing (the heartbeat's)."""
    for ch in g.each_character():
        if not has_flag(ch, PlayerFlag.FISHING):
            continue
        if not has_flag(g.room(ch.in_room), RoomFlag.FISHING) or not _has_pole(ch):
            _stop_fishing(ch)
        else:
            _fish_tick(ch)

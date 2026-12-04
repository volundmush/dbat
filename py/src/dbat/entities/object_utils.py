"""What is left of libs/dbat/src/entities/object_utils.cpp once an object's own logic became its methods (Object,
PYTHON_PORT.md §8.8): money, and the broken-object update."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dbat.consts import (
    VAL_ALL_HEALTH,
    WearFlag,
)
from dbat.structs import GameWorld, obj_vnum
from dbat.util.asserts import nn
from dbat.util.log import mud_log
from dbat.util.rng import rand_number
lazy from dbat.entities.objects import obj_get_vnum
lazy from dbat.entities.relocate import obj_to_room
lazy from dbat.entities.room_utils import room_set_gravity

__all__ = ["WEARABLE", "broken_update", "money_desc"]

WEARABLE = (WearFlag.FINGER, WearFlag.NECK, WearFlag.BODY, WearFlag.HEAD, WearFlag.LEGS, WearFlag.FEET,
             WearFlag.HANDS, WearFlag.ARMS, WearFlag.SHIELD, WearFlag.ABOUT, WearFlag.WAIST, WearFlag.WRIST,
             WearFlag.WIELD, WearFlag.EYE, WearFlag.PACK, WearFlag.SH, WearFlag.EAR)  # fmt: skip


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


_RAND_GRAVITY = (0, 10, 20, 30, 40, 50, 100, 200, 300, 400, 500, 1000, 5000, 10000)


def broken_update(g: GameWorld) -> None:
    """(object_systems.cpp) Broken gravity generators and ATMs on the ground misbehave.
    quirk: once a generator's gravity changes, every generator after it in the pass changes too"""
    dice = rand_number(g, 2, 12)
    grav_change = False
    for k in g.each_object():
        if k.carried_by is not None:
            continue
        if rand_number(g, 1, 2) == 2:
            continue
        health = k.value[VAL_ALL_HEALTH]  # Indicated the health of the object in question
        here = k.in_room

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
                k.weight = _RAND_GRAVITY[grav_roll]
                g.send_to_room(here, "@RThe gravity generator malfunctions! The gravity level has changed!@n\r\n")

        if obj_get_vnum(g, k) == obj_vnum(3034) and here is not None:  # ATM
            if health <= 10:
                g.send_to_room(
                    here,
                    "@RThe ATM machine shoots smoking bills from its money slot. The bills burn up as they float through the air!@n\r\n",
                )
            elif health <= 40 and dice <= 8:
                g.send_to_room(here, "@RGibberish flashes across the cracked ATM info screen.@n\r\n")
            elif health <= 80 and dice == 4:
                g.send_to_room(here, "@GThe damaged ATM spits out some money while flashing ERROR on its screen!@n\r\n")
                money = g.create_money(rand_number(g, 1, 30))
                obj_to_room(g, nn(money), here)
            elif health <= 99 and dice < 4:
                g.send_to_room(here, "@RThe ATM machine emits a loud grinding sound from inside.@n\r\n")

        dice = rand_number(g, 2, 12)  # Reset the dice

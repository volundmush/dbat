"""Keeping one's balance, and losing it."""

from __future__ import annotations

from typing import Final

from dbat.consts import Position, act_to
from dbat.entities import Character
from dbat.net.messages import act, act_target
from dbat.skills import Skill
from dbat.util.rng import axion_dice, rand_number

__all__ = ["balance_roll", "knock_down"]

# A mob's rolls by its level: (at least, from, to)
_MOB_BALANCE: Final = ((100, 80, 100), (80, 75, 90), (70, 70, 80), (60, 65, 75), (50, 50, 60))
_MOB_FOOTING: Final = ((100, 35, 45), (90, 25, 35), (70, 15, 25), (50, 10, 15), (30, 5, 10))


def _mob_roll(ch: Character, tiers: tuple[tuple[int, int, int], ...]) -> int:
    for least, low, high in tiers:
        if ch.total_level() >= least:
            return rand_number(ch.world, low, high)
    return 0


def balance_roll(ch: Character) -> int:
    """For getting into a better combat position."""
    if ch.is_npc():
        return _mob_roll(ch, _MOB_BALANCE)
    skill = ch.skill(Skill.BALANCE)
    return skill if skill > 50 else 0


def knock_down(ch: Character) -> None:
    """ch is knocked off their feet, unless their balance saves them."""
    g = ch.world
    chance = _mob_roll(ch, _MOB_FOOTING) if ch.is_npc() else int(ch.skill(Skill.BALANCE) * 0.5)
    if chance > axion_dice(g, 0):
        act(g, "@mYou are @GALMOST@m knocked off your feet, but your great balance helps you keep your footing!@n",
            True, ch, None, None, act_target(act_to.actor))  # fmt: skip
        act(g, "@W$n@m is @GALMOST@m knocked off $s feet, but $s great balance helps $m keep $s footing!@n", True, ch,
            None, None, act_target(act_to.room))  # fmt: skip
        return
    act(g, "@mYou are knocked off your feet!@n", True, ch, None, None, act_target(act_to.actor))
    act(g, "@W$n@m is knocked off $s feet!@n", True, ch, None, None, act_target(act_to.room))
    ch.position = Position.SITTING

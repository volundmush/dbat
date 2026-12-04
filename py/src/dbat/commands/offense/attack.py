"""attack: a blow with a weapon."""

from __future__ import annotations

from dbat.combat.engine.weapon import MainBlow
from dbat.consts import Position

__all__ = ["CmdAttack"]


class CmdAttack(MainBlow):
    names = ("attack",)
    priority = 10
    min_position = Position.FIGHTING

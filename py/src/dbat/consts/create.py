"""How new players' stats are set."""

from __future__ import annotations

from dbat.game_enum import GameEnum

__all__ = [
    "CreationMethod",
]


class CreationMethod(GameEnum):
    """How a new player's stats are set. A member is `NAME = id, label`."""

    METHOD_1 = 0, "[Standard - Random rolls, ordered assignment]"
    METHOD_2 = 1, "[Player Assigned - Random rolls, player adjust to taste]"
    METHOD_3 = 2, "[Points Pool - Player assigns scores from points pool]"
    METHOD_4 = 3, "[Racial Template - All races start from template values, adjusted by class]"
    METHOD_5 = 4, "[Class Template - All classes start from template values, adjusted by race]"

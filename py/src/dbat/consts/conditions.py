"""What a character gets less of."""

from __future__ import annotations

from dbat.game_enum import GameEnum

__all__ = ["Condition"]


class Condition(GameEnum):
    """What a character gets less of as time passes: 0 is none left, and below it, not needed."""

    DRUNK = 0, "drunk"
    HUNGER = 1, "hunger"
    THIRST = 2, "thirst"

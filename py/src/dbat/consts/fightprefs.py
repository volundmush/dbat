"""What a character fights best with."""

from __future__ import annotations

from dbat.game_enum import GameEnum

__all__ = ["FightPreference"]


class FightPreference(GameEnum):
    """What a character fights best with; None is a balanced fighter."""

    THROWING = 1, "throwing"
    HAND_TO_HAND = 2, "hand to hand"
    KI = 3, "ki"
    WEAPON = 4, "weapon"

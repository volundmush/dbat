"""A character's abilities."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dbat.game_enum import GameEnum

if TYPE_CHECKING:
    from dbat.structs import abil_data

__all__ = ["Stat"]


class Stat(GameEnum):
    """An ability. A member is `NAME = id, label, short, field`: short is what players type, and field where abil_data
    keeps it."""

    short: str
    field: str

    def __init__(self, id: int, label: str, short: str, field: str) -> None:
        self.short = short
        self.field = field

    STRENGTH = 0, "strength", "str", "str"
    INTELLIGENCE = 1, "intelligence", "int", "intel"
    WISDOM = 2, "wisdom", "wis", "wis"
    AGILITY = 3, "agility", "agl", "dex"
    CONSTITUTION = 4, "constitution", "con", "con"
    SPEED = 5, "speed", "spd", "cha"

    def of(self, abilities: abil_data) -> int:
        """This one of a character's real or affected abilities."""
        return getattr(abilities, self.field)

    def set_in(self, abilities: abil_data, value: int) -> None:
        setattr(abilities, self.field, value)

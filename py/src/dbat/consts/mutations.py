"""The mutations a mutant has two of."""

from __future__ import annotations

from dbat.game_enum import GameEnum

__all__ = ["Mutation"]


class Mutation(GameEnum):
    """A mutation. A member is `NAME = id, label, status`: status is its name as status has it."""

    status: str

    def __init__(self, id: int, label: str, status: str) -> None:
        self.status = status

    EXTREME_SPEED = 1, "Extreme Speed", "Extreme Speed"
    CELL_REGENERATION = 2, "Increased Cell Regen", "Increased Cell Regeneration"
    EXTREME_REFLEXES = 3, "Extreme Reflexes", "Extreme Reflexes"
    INFRAVISION = 4, "Infravision", "Infravision"
    NATURAL_CAMO = 5, "Natural Camo", "Natural Camo"
    LIMB_REGENERATION = 6, "Limb Regen", "Limb Regen"
    POISONOUS = 7, "Poisonous", "Poisonous (you can use the bite attack)"
    RUBBERY_BODY = 8, "Rubbery Body", "Rubbery Body"
    INNATE_TELEPATHY = 9, "Innate Telepathy", "Innate Telepathy"
    NATURAL_ENERGY = 10, "Natural Energy", "Natural Energy"

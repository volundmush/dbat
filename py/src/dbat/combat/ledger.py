"""What a mob's fights have taught (combat lessons, PORT_HISTORY.md §8.20): per player who fought it, the damage dealt
it, how much of that while it could fight back, the damage taken from it, and the experience paid for each so far.

The ledgers are the world's (g.combat_ledgers, by the mob's id), not the mob's own: a mob is made by copying every field
of its prototype, which would share one ledger among them. A mob's goes when the mob does, and not before, so that
leaving a fight, healing and coming back doesn't pay its lessons twice."""

from __future__ import annotations

from dataclasses import dataclass

__all__ = ["CombatLedger", "Lesson"]


@dataclass(slots=True, eq=False)
class Lesson:
    """One player's fight with one mob."""

    dealt: int = 0  # damage the player dealt the mob
    threatened: int = 0  # ... of it while the mob could threaten them
    taken: int = 0  # damage the mob dealt the player
    paid_dealing: int = 0  # experience paid for what they dealt
    paid_taking: int = 0  # ... and for what they took


type CombatLedger = dict[int, Lesson]  # by the player's id

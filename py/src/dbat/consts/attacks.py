"""How weapons hurt."""

from __future__ import annotations

from dbat.game_enum import GameEnum

__all__ = ["AttackType"]


class AttackType(GameEnum):
    """How a weapon hurts. A member is `NAME = id, label`; a weapon's value is number(), from 0."""

    HIT = 300, "hit"
    STING = 301, "sting"
    WHIP = 302, "whip"
    SLASH = 303, "slash"
    BITE = 304, "bite"
    BLUDGEON = 305, "bludgeon"
    CRUSH = 306, "crush"
    POUND = 307, "pound"
    CLAW = 308, "claw"
    MAUL = 309, "maul"
    THRASH = 310, "thrash"
    PIERCE = 311, "pierce"
    BLAST = 312, "blast"
    PUNCH = 313, "punch"
    STAB = 314, "stab"
    SUFFERING = 399, "suffering"

    def number(self) -> int:
        """The number a weapon's value has for it."""
        return self.id - AttackType.HIT.id

    @classmethod
    def of_weapons(cls) -> tuple[AttackType, ...]:
        """Those a weapon can have, by number()."""
        return tuple(a for a in cls if a is not AttackType.SUFFERING)

    @classmethod
    def by_number(cls, n: int) -> AttackType | None:
        """The one a weapon's value names; None for a number without one."""
        return cls.by_id(cls.HIT.id + n)

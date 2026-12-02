"""A character's sex."""

from __future__ import annotations

from dbat.game_enum import GameEnum

__all__ = ["Sex"]


class Sex(GameEnum):
    """A sex. A member is `NAME = id, label, he, him, his, described` (the last is how a stranger is)."""

    he: str
    him: str
    his: str
    described: str

    def __init__(self, id: int, label: str, he: str, him: str, his: str, described: str) -> None:
        self.he = he
        self.him = him
        self.his = his
        self.described = described

    NEUTRAL = 0, "neutral", "it", "it", "its", "questionably gendered"
    MALE = 1, "male", "he", "him", "his", "male"
    FEMALE = 2, "female", "she", "her", "her", "female"

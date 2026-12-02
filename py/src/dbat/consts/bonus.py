"""The traits chosen at creation."""

from __future__ import annotations

from dbat.game_enum import GameEnum

__all__ = ["BonusTrait"]


class BonusTrait(GameEnum):
    """A trait chosen at creation, good or bad (from SOFT). A member is `NAME = id, label`."""

    THRIFTY = 0, "Thrifty"
    PRODIGY = 1, "Prodigy"
    QUICK_STUDY = 2, "Quick Study"
    DIEHARD = 3, "Die Hard"
    BRAWLER = 4, "Brawler"
    DESTROYER = 5, "Destroyer"
    HARD_WORKER = 6, "Hard Worker"
    HEALER = 7, "Healer"
    LOYAL = 8, "Loyal"
    BRAWNY = 9, "Brawny"
    SCHOLARLY = 10, "Scholarly"
    SAGE = 11, "Sage"
    AGILE = 12, "Agile"
    QUICK = 13, "Quick"
    STURDY = 14, "Sturdy"
    THICK_SKIN = 15, "Thick Skin"
    RECIPE = 16, "Recipe Int"
    FIREPROOF = 17, "Fireproof"
    POWER_HIT = 18, "Powerhitter"
    HEALTHY = 19, "Healthy"
    INSOMNIAC = 20, "Insomniac"
    EVASIVE = 21, "Evasive"
    WALL = 22, "The Wall"
    ACCURATE = 23, "Accurate"
    LEECH = 24, "Energy Leech"
    GOOD_MEMORY = 25, "Good Memory"
    SOFT = 26, "Soft Touch"
    LATE = 27, "Late Sleeper"
    IMPULSE = 28, "Impulse Shop"
    SICKLY = 29, "Sickly"
    PUNCHING_BAG = 30, "Punching Bag"
    PUSHOVER = 31, "Pushover"
    POOR_DEPTH = 32, "Poor Depth Perception"
    THIN_SKIN = 33, "Thin Skin"
    FIRE_PRONE = 34, "Fireprone"
    INTOLERANT = 35, "Energy Intollerant"
    COWARD = 36, "Coward"
    ARROGANT = 37, "Arrogant"
    UNFOCUSED = 38, "Unfocused"
    SLACKER = 39, "Slacker"
    SLOW_LEARNER = 40, "Slow Learner"
    MASOCHISTIC = 41, "Masochistic"
    MUTE = 42, "Mute"
    WIMP = 43, "Wimp"
    DULL = 44, "Dull"
    FOOLISH = 45, "Foolish"
    CLUMSY = 46, "Clumsy"
    SLOW = 47, "Slow"
    FRAIL = 48, "Frail"
    SADISTIC = 49, "Sadistic"
    LONER = 50, "Loner"
    BAD_MEMORY = 51, "Bad Memory"

    def is_negative(self) -> bool:
        """Whether it's one that gives points, rather than costs them."""
        return self.id >= BonusTrait.SOFT.id

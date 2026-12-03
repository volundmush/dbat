"""The channels kept for players."""

from __future__ import annotations

from dbat.game_enum import GameEnum

__all__ = [
    "History",
]


class History(GameEnum):
    """A channel whose last lines are kept for a player. A member is `NAME = id, label`."""

    ALL = 0, "all"
    SAY = 1, "say"
    GOSSIP = 2, "ooc"
    WIZNET = 3, "wiznet"
    TELL = 4, "tell"
    SHOUT = 5, "shout"
    GRATS = 6, "grats"
    HOLLER = 7, "holler"
    AUCTION = 8, "newbie"
    SNET = 9, "snet"

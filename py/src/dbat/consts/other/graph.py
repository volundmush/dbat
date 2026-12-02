"""What a search for the way to a room gives when it isn't a direction."""

from __future__ import annotations

from dbat.game_enum import GameEnum

__all__ = ["SearchResult"]


class SearchResult(GameEnum):
    """Why find_first_step() has no direction to give."""

    ERROR = -1, "error"
    ALREADY_THERE = -2, "already there"
    TOO_FAR = -3, "too far"
    NO_PATH = -4, "no path"

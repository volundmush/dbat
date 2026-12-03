"""An auction's states."""

from __future__ import annotations

from dbat.game_enum import GameEnum

__all__ = [
    "AuctionState",
]


class AuctionState(GameEnum):
    """How far an auction has got, and what is said of it."""

    NULL_STATE = 0, "null state"
    OFFERING = 1, "offering"
    GOING_ONCE = 2, "going once"
    GOING_TWICE = 3, "going twice"
    LAST_CALL = 4, "last call"
    SOLD = 5, "sold"
    NORMAL_CANCEL = 6, "normal cancel"
    QUIT_CANCEL = 7, "quit cancel"
    WIZ_CANCEL = 8, "wiz cancel"
    STAT = 9, "stat"
    BID = 10, "bid"

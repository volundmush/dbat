"""The boards whose new posts players are told of."""

from __future__ import annotations

from dbat.game_enum import GameEnum

__all__ = ["NewsBoard"]


class NewsBoard(GameEnum):
    """A board (or for REQUEST, the request file) a character's last look at is kept of. A member is
    `NAME = id, label, newest`: newest is where the world keeps its newest post's time."""

    newest: str

    def __init__(self, id: int, label: str, newest: str) -> None:
        self.newest = newest

    MORTAL = 0, "Mortal", "BOARDNEWMORT"
    IMMORTAL = 1, "Immortal", "BOARDNEWIMM"
    REQUEST = 2, "Request", "BOARDNEWCOD"
    PUNISHMENT = 3, "Punishment", "BOARDNEWDUO"
    BUILDER = 4, "Builder", "BOARDNEWBUI"

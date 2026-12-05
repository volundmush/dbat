"""The old player_path(), by the C++'s number for each kind of player file, until its users move to
dbat.storage.paths.player_file() (PYTHON_PORT.md §8.15)."""

from __future__ import annotations

from dbat.io.paths import BY_MODE
from dbat.storage.paths import PlayerFile, player_file

__all__ = ["player_path"]


def player_path(mode: int, name: str) -> str | None:
    """The file of kind mode for the player or account called name, or None (logged, for an empty name)."""
    kind = BY_MODE.get(mode)
    if not name:
        return player_file(kind or PlayerFile.PLAYER, name)  # (logs it)
    return None if kind is None else player_file(kind, name)

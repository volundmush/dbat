"""The players' files, as libs/dbat/src/db/fileop.cpp: so far player_path()."""

from __future__ import annotations

from dbat.io.paths import player_file
from dbat.util.log import mud_log

__all__ = ["player_path"]


def player_path(mode: int, name: str) -> str | None:
    """The file of kind mode for the player or account called name, or None (logged, for an empty name)."""
    if not name:
        mud_log("SYSERR: NULL pointer or empty string passed to get_filename(), {} or {}.", "(nil)", "(nil)")
        return None
    return player_file(mode, name)

"""The old names of dbat.storage.paths, by the C++'s number for each kind of player file, until their users move
(PYTHON_PORT.md §8.15)."""

from __future__ import annotations

from dbat.consts.other.fileop import (
    ALIAS_FILE,
    CRASH_FILE,
    CUSTOME_FILE,
    ETEXT_FILE,
    INTRO_FILE,
    NEW_OBJ_FILES,
    PET_FILE,
    PLR_FILE,
    SCRIPT_VARS_FILE,
    SENSE_FILE,
    USER_FILE,
)
from dbat.storage.paths import PlayerFile, ensure_directory, file_size, list_directory, touch, why_unreadable
from dbat.storage.paths import player_file as _player_file

__all__ = ["BY_MODE", "ensure_directory", "file_size", "list_directory", "player_file", "touch", "why_unreadable"]

# The C++'s numbers for the kinds of player file
BY_MODE: dict[int, PlayerFile] = {
    CRASH_FILE: PlayerFile.RENT,
    ALIAS_FILE: PlayerFile.ALIAS,
    ETEXT_FILE: PlayerFile.TEXT,
    SCRIPT_VARS_FILE: PlayerFile.VARIABLES,
    NEW_OBJ_FILES: PlayerFile.RENT,
    PLR_FILE: PlayerFile.PLAYER,
    PET_FILE: PlayerFile.PET,
    USER_FILE: PlayerFile.ACCOUNT,
    INTRO_FILE: PlayerFile.INTRO,
    SENSE_FILE: PlayerFile.SENSE,
    CUSTOME_FILE: PlayerFile.CUSTOMS,
}


def player_file(mode: int, name: str) -> str | None:
    """The file of kind mode (PLR_FILE and the rest) for the player or account called name; None for an empty name or
    an unknown kind."""
    kind = BY_MODE.get(mode)
    return None if kind is None else _player_file(kind, name, quiet=True)

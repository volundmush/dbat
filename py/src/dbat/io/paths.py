"""Where the game's files are, and the few things done to directories, as libs/dbat/src/io/paths.cpp. Paths are
relative to the data directory, which the game makes its working directory."""

from __future__ import annotations

import contextlib
import errno
import os

from dbat.consts.other.db import (
    LIB_INTRO,
    LIB_PLRALIAS,
    LIB_PLRFILES,
    LIB_PLROBJS,
    LIB_PLRTEXT,
    LIB_PLRVARS,
    LIB_SENSE,
    LIB_USER,
    SUF_ALIAS,
    SUF_CUSTOM,
    SUF_INTRO,
    SUF_MEM,
    SUF_OBJS,
    SUF_PET,
    SUF_PLR,
    SUF_SENSE,
    SUF_TEXT,
    SUF_USER,
)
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
from dbat.io.files import encode
from dbat.util.ctype import lower
from dbat.util.log import mud_log
from dbat.util.stringutils import until_nul

__all__ = ["ensure_directory", "file_size", "list_directory", "player_file", "touch", "why_unreadable"]

# Each kind of player file: its directory and its suffix
_KINDS: dict[int, tuple[str, str]] = {
    CRASH_FILE: (LIB_PLROBJS, SUF_OBJS),
    ALIAS_FILE: (LIB_PLRALIAS, SUF_ALIAS),
    ETEXT_FILE: (LIB_PLRTEXT, SUF_TEXT),
    SCRIPT_VARS_FILE: (LIB_PLRVARS, SUF_MEM),
    NEW_OBJ_FILES: (LIB_PLROBJS, SUF_OBJS),
    PLR_FILE: (LIB_PLRFILES, SUF_PLR),
    PET_FILE: (LIB_PLRFILES, SUF_PET),
    USER_FILE: (LIB_USER, SUF_USER),
    INTRO_FILE: (LIB_INTRO, SUF_INTRO),
    SENSE_FILE: (LIB_SENSE, SUF_SENSE),
    CUSTOME_FILE: (LIB_USER, SUF_CUSTOM),
}


_BUCKETS = (("a", "e", "A-E"), ("f", "j", "F-J"), ("k", "o", "K-O"), ("p", "t", "P-T"), ("u", "z", "U-Z"))


def _bucket(first: str) -> str:
    """The directory players are kept in by the first letter of their name."""
    for low, high, name in (
        ("a", "e", "A-E"),
        ("f", "j", "F-J"),
        ("k", "o", "K-O"),
        ("p", "t", "P-T"),
        ("u", "z", "U-Z"),
    ):
        if low <= first <= high:
            return name
    return "ZZZ"


def player_file(mode: int, name: str) -> str | None:
    """The file of kind mode (PLR_FILE, CRASH_FILE and the rest) for the player or account called name: its kind's
    directory, a bucket by the name's first letter ("A-E" to "U-Z", or "ZZZ"), and the name in lower case with the
    kind's suffix, as "plrfiles/K-O/kelvarin.plr". None for an empty name or an unknown kind."""
    kind = _KINDS.get(mode)
    if not name or kind is None:
        return None
    low = lower(until_nul(name))
    return f"{kind[0]}{_bucket(low[:1])}/{low}.{kind[1]}"


def ensure_directory(path: str) -> bool:
    """Makes path a directory, with any directories above it, as `mkdir -p` does; True if it is one now."""
    with contextlib.suppress(OSError):
        os.makedirs(path, exist_ok=True)
    return os.path.isdir(path)


def list_directory(path: str) -> list[str] | None:
    """The names in the directory path, sorted byte by byte; None if it can't be read."""
    try:
        names = os.listdir(path)
    except OSError:
        return None
    return sorted(names, key=encode)


def touch(path: str) -> bool:
    """Makes path exist, as `touch` does, without changing what it holds; False, and logged, if it couldn't."""
    try:
        with open(path, "ab"):
            pass
    except OSError as e:
        mud_log("SYSERR: {}: {}", path, e.strerror or str(e))
        return False
    return True


def why_unreadable(path: str) -> str:
    """Why the file at path can't be opened for reading, as strerror() words it."""
    try:
        st = os.stat(path)
    except FileNotFoundError:
        return os.strerror(errno.ENOENT)
    except OSError as e:
        return e.strerror or str(e)
    if os.path.isdir(path) and st:
        return os.strerror(errno.EISDIR)
    return os.strerror(errno.EACCES)


def file_size(path: str) -> int:
    """How many bytes the file at path holds; OSError (its strerror saying why) if that can't be told."""
    return os.path.getsize(path)

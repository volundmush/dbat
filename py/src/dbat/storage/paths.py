"""Where the game's files are, and the few things done to directories, as libs/dbat/src/io/paths.cpp. Paths are
relative to the data directory, which the game makes its working directory; they are strings, as the logs and the
load errors print them."""

from __future__ import annotations

import contextlib
import errno
import os
from enum import Enum

from dbat.util.ctype import lower
from dbat.util.encoding import encode
from dbat.util.log import mud_log
from dbat.util.stringutils import until_nul

__all__ = [
    "PlayerFile",
    "ensure_directory",
    "file_size",
    "list_directory",
    "player_file",
    "remove_file",
    "touch",
    "why_unreadable",
]


class PlayerFile(Enum):
    """Each kind of file kept for a player or an account: its directory and its suffix."""

    PLAYER = ("plrfiles/", "plr")
    RENT = ("plrobjs/", "new")  # (the C++'s CRASH_FILE and NEW_OBJ_FILES)
    ALIAS = ("plralias/", "alias")
    TEXT = ("plrtext/", "text")
    VARIABLES = ("plrvars/", "mem")
    PET = ("plrfiles/", "pet")
    ACCOUNT = ("user/", "usr")
    INTRO = ("intro/", "itr")
    SENSE = ("sense/", "sen")
    CUSTOMS = ("user/", "cus")

    @property
    def directory(self) -> str:
        return self.value[0]

    @property
    def suffix(self) -> str:
        return self.value[1]


_BUCKETS = (("a", "e", "A-E"), ("f", "j", "F-J"), ("k", "o", "K-O"), ("p", "t", "P-T"), ("u", "z", "U-Z"))


def _bucket(first: str) -> str:
    """The directory players are kept in by the first letter of their name."""
    return next((name for low, high, name in _BUCKETS if low <= first <= high), "ZZZ")


def player_file(kind: PlayerFile, name: str, *, quiet: bool = False) -> str | None:
    """The file of that kind for the player or account called name: its kind's directory, a bucket by the name's
    first letter ("A-E" to "U-Z", or "ZZZ"), and the name in lower case with the kind's suffix, as
    "plrfiles/K-O/kelvarin.plr". None for an empty name, logged unless quiet."""
    if not name:
        if not quiet:
            mud_log("SYSERR: NULL pointer or empty string passed to get_filename(), {} or {}.", "(nil)", "(nil)")
        return None
    low = lower(until_nul(name))
    return f"{kind.directory}{_bucket(low[:1])}/{low}.{kind.suffix}"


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


def remove_file(path: str) -> None:
    """Removes the file at path, if it can be."""
    with contextlib.suppress(OSError):
        os.remove(path)

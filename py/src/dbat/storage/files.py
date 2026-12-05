"""Reading and writing the game's files (PYTHON_PORT.md §0, "Text encoding"; libs/dbat/src/io/writer.cpp).

A file is read as bytes and decoded as UTF-8 with "surrogateescape": valid UTF-8 (all of today's data but six files'
junk bytes) becomes characters, and any other byte is kept as a surrogate escape, which encoding writes back as the
same byte. So a load and a save never change what they don't mean to. Line ends are kept as they are (no newline
translation): many strings hold "\\r\\n".

A file is written whole, so that a crash never leaves half of one: to <path>.tmp, pushed out to the disk, and renamed
over <path>, which always holds either what it held before or all of what was written. With a backup, what <path>
held before is kept as <path>.bak. On any failure, <path> is left as it was and the failure is logged.
"""

from __future__ import annotations

import contextlib
import os
import shutil

from dbat.legacy.text import TextReader
from dbat.load_error import load_error
from dbat.util.encoding import decode, encode
from dbat.util.formatting import Formattable, str_format
from dbat.util.log import mud_log

__all__ = ["TextFile", "append", "decode", "encode", "open_text", "read", "replace", "write_bytes"]


def read(path: str | os.PathLike[str]) -> str:
    """The file's text; OSError if it can't be read."""
    with open(path, "rb") as f:
        return decode(f.read())


def open_text(path: str) -> TextReader:
    """A reader of the file at path, named by it; load_error if it can't be read."""
    try:
        return TextReader(path, read(path))
    except OSError:
        raise load_error(path, 0, "can't be opened") from None


def write_bytes(path: str | os.PathLike[str], data: bytes) -> None:
    with open(path, "wb") as f:
        f.write(data)


def _log_failure(operation: str, filename: str, error: OSError) -> None:
    mud_log("SYSERR: atomic save: {} failed for {}: {}", operation, filename, error.strerror or str(error))


def _sync_directory(path: str) -> None:
    directory = os.path.dirname(path) or "."
    try:
        fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    except OSError as e:
        _log_failure("fsync directory", directory, e)
        return
    try:
        os.fsync(fd)
    except OSError as e:
        if e.errno != 22:  # EINVAL: the filesystem can't sync directories
            _log_failure("fsync directory", directory, e)
    finally:
        os.close(fd)


def _remove(path: str) -> None:
    with contextlib.suppress(OSError):
        os.remove(path)


def replace(path: str, text: str, backup: bool = False) -> bool:
    """Replaces path with text, whole or not at all; False, and logged, if it couldn't."""
    tmp = path + ".tmp"
    try:
        f = open(tmp, "wb")  # noqa: SIM115 - closed below, in the order the C++ does
    except OSError as e:
        _log_failure("fopen", tmp, e)
        return False
    try:
        f.write(encode(text))
        f.flush()
    except OSError as e:
        _log_failure("write", tmp, e)
        f.close()
        _remove(tmp)
        return False
    try:
        os.fsync(f.fileno())
    except OSError as e:
        _log_failure("fsync", tmp, e)
        f.close()
        _remove(tmp)
        return False
    try:
        f.close()
    except OSError as e:
        _log_failure("fclose", tmp, e)
        _remove(tmp)
        return False

    if backup:  # best effort: a missing backup never stops the save
        bak = path + ".bak"
        try:
            if os.path.lexists(bak):
                os.remove(bak)
        except OSError as e:
            _log_failure("remove old backup", bak, e)
        if os.path.exists(path):
            try:
                shutil.copyfile(path, bak)
            except OSError as e:
                _log_failure("copy backup", bak, e)
    try:
        os.replace(tmp, path)
    except OSError as e:
        _log_failure("rename", tmp, e)
        _remove(tmp)
        return False
    _sync_directory(path)
    return True


def append(path: str, text: str) -> bool:
    """Adds text to the end of the file at path, making the file if there isn't one; False if it couldn't be opened
    or written."""
    try:
        with open(path, "ab") as f:
            f.write(encode(text))
    except OSError:
        return False
    return True


class TextFile:
    """A file built up in memory and then written whole, by replace()."""

    __slots__ = ("_parts", "backup", "path")

    def __init__(self, path: str, backup: bool = False) -> None:
        self.path = path
        self.backup = backup
        self._parts: list[str] = []

    @property
    def text(self) -> str:
        """What has been written so far."""
        return "".join(self._parts)

    def write(self, s: str) -> None:
        self._parts.append(s)

    def print(self, fmt: str, *args: Formattable) -> None:
        """Text formatted as str_format() formats it."""
        self._parts.append(str_format(fmt, *args))

    def commit(self) -> bool:
        """Replaces the file with what was written; False, and logged, if it couldn't."""
        return replace(self.path, self.text, self.backup)

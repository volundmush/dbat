"""The old writer, a file built up in memory and written whole by dbat.storage.files.replace(), until its users move
(PYTHON_PORT.md §8.15).

    out = text_writer(path)
    out.print("#{:d}\\n", vnum)
    ...
    return out.commit()
"""

from __future__ import annotations

from dbat.storage.files import append as append_file
from dbat.storage.files import replace as replace_file
from dbat.util.formatting import Formattable, str_format

__all__ = ["append_file", "replace_file", "text_writer"]


class text_writer:
    """A file built up in memory and then written all at once."""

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
        return replace_file(self.path, self.text, self.backup)

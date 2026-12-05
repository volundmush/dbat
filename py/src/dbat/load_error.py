"""Why a file couldn't be loaded, as libs/dbat/include/dbat/io/load_error.hpp (raised by dbat.legacy and dbat.storage).

The C++ loaders return std::expected<T, load_error>; the Python ones return T or raise load_error, and whoever
calls them decides what happens (the boot stops, a player's file is refused, and so on).
"""

from __future__ import annotations

__all__ = ["load_error"]


class load_error(Exception):
    def __init__(self, path: str, line: int, message: str) -> None:
        super().__init__(path, line, message)
        self.path = path  # the file, as it was opened
        self.line = line  # from 1; 0 when the error isn't on a line, such as a file that can't be opened
        self.message = message

    def text(self) -> str:
        """ "world/obj/3.obj:142: object #312: expected 13 flag fields, got 4" """
        return f"{self.path}:{self.line}: {self.message}" if self.line else f"{self.path}: {self.message}"

    def __str__(self) -> str:
        return self.text()

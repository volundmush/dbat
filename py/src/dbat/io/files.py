"""How the game's files become text and back (PYTHON_PORT.md §0, "Text encoding").

A file is read as bytes and decoded as UTF-8 with "surrogateescape": valid UTF-8 (all of today's data but six files'
junk bytes) becomes characters, and any other byte is kept as a surrogate escape, which encoding writes back as the
same byte. So a load and a save never change what they don't mean to. Line ends are kept as they are (no newline
translation): many strings hold "\\r\\n".
"""

from __future__ import annotations

import os

__all__ = ["decode", "encode", "read_text", "write_bytes"]


def decode(data: bytes) -> str:
    return data.decode("utf-8", "surrogateescape")


def encode(text: str) -> bytes:
    return text.encode("utf-8", "surrogateescape")


def read_text(path: str | os.PathLike[str]) -> str:
    with open(path, "rb") as f:
        return decode(f.read())


def write_bytes(path: str | os.PathLike[str], data: bytes) -> None:
    with open(path, "wb") as f:
        f.write(data)

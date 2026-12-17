"""How the game's text becomes bytes and back, for its files and its connections alike (PORT_HISTORY.md §0, "Text
encoding"): UTF-8 with "surrogateescape", so that any byte that isn't valid UTF-8 is kept as it was."""

from __future__ import annotations

__all__ = ["decode", "encode"]


def decode(data: bytes) -> str:
    return data.decode("utf-8", "surrogateescape")


def encode(text: str) -> bytes:
    return text.encode("utf-8", "surrogateescape")

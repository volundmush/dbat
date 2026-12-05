"""The old names of dbat.storage.files' encoding and reading, until their users move (PYTHON_PORT.md §8.15)."""

from __future__ import annotations

from dbat.storage.files import decode, encode, write_bytes
from dbat.storage.files import read as read_text

__all__ = ["decode", "encode", "read_text", "write_bytes"]

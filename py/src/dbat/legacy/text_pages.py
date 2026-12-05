"""The text pages (news, the motd, credits and the rest), as libs/dbat/src/db/text/textfiles.cpp: each line as fgets()
into a READ_SIZE buffer read it, losing its last character as though it were the line end, with "\\r\\n" after it."""

from __future__ import annotations

from dbat.consts import MAX_STRING_LENGTH
from dbat.legacy.text import chopped_piece, fgets_piece
from dbat.util.log import mud_log

__all__ = ["loads"]


def loads(text: str, path: str) -> str | None:
    """The page, or None if it is too long (logged, naming path)."""
    parts: list[str] = []
    size = 0
    rest = text
    while rest:
        piece, rest = fgets_piece(rest)
        line = chopped_piece(piece)
        if size + len(line) + 3 > MAX_STRING_LENGTH:
            mud_log("SYSERR: {}: string too big ({:d} max)", path, MAX_STRING_LENGTH)
            return None
        parts.append(line + "\r\n")
        size += len(line) + 2
    return "".join(parts)

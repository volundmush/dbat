"""The text pages (news, the motd, credits and the rest), as libs/dbat/src/db/text/textfiles.cpp: each line with
"\\r\\n" after it."""

from __future__ import annotations

from dbat.consts import MAX_STRING_LENGTH
from dbat.legacy.text import TextReader, split_lines
from dbat.util.formatting import str_format
from dbat.util.log import mud_log

__all__ = ["last_lines", "loads"]


def loads(text: str, path: str) -> str | None:
    """The page, or None if it is too long (logged, naming path)."""
    parts: list[str] = []
    size = 0
    for line in split_lines(text):
        if size + len(line) + 3 > MAX_STRING_LENGTH:
            mud_log("SYSERR: {}: string too big ({:d} max)", path, MAX_STRING_LENGTH)
            return None
        parts.append(line + "\r\n")
        size += len(line) + 2
    return "".join(parts)


def last_lines(reader: TextReader, wanted: int) -> str:
    """The file's last lines (by get_line()'s rules), up to wanted (and 5000), each with "\r\n" after it."""
    lines = list(reader.lines())
    wanted = max(0, min(wanted, len(lines), 5000))
    return "".join(str_format("{}\r\n", line) for line in lines[len(lines) - wanted :])

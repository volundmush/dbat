"""The text pages (news, the motd, credits and the rest), as libs/dbat/src/db/text/textfiles.cpp: each line as fgets()
into a READ_SIZE buffer read it, losing its last character as though it were the line end, with "\\r\\n" after it."""

from __future__ import annotations

from dbat.consts import MAX_STRING_LENGTH
from dbat.legacy.text import LineCursor, TextReader, chopped_piece, fgets_piece
from dbat.util.formatting import str_format
from dbat.util.log import mud_log

__all__ = ["last_lines", "loads"]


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


def last_lines(reader: TextReader, wanted: int) -> str:
    """The file's last lines, up to wanted (and 5000), each with "\r\n" after it: counted as the get_line() loop counted
    them, so a line with no line end at the end of the file isn't (quirk)."""
    start = reader.here()
    lines = LineCursor(reader)
    num_lines = 0
    lines.next()
    while not lines.eof:
        num_lines += 1
        lines.next()
    reader.go_back(start)
    wanted = min(wanted, num_lines, 5000)
    buf = ""
    cur_line = 0
    again = LineCursor(reader)
    again.next()
    while not again.eof:
        cur_line += 1
        if cur_line > num_lines - wanted:
            buf += str_format("{}\r\n", again.line)
        again.next()
    return buf

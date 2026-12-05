"""A player's sense memory, sense/<bucket>/<name>.sen: the players' ids and mobs' vnums they have sensed, one to a
line, the newest last (libs/dbat/src/entities/senses.cpp)."""

from __future__ import annotations

from dbat.legacy.text import LineCursor, TextReader, scanf

__all__ = ["dumps", "remembered", "sensed"]


def sensed(reader: TextReader) -> list[int]:
    """The ids, as the check reads them: each line's, or the one before's if it has none (the first: -1337), with the
    last line read once more at the end (quirk: as feof() was tested before reading)."""
    found: list[int] = []
    n = -1337
    lines = LineCursor(reader)
    while not lines.eof:
        lines.next()
        n = scanf(lines.line.split("\0", 1)[0], "%d").get(0, n)
        found.append(n)
    return found


def remembered(reader: TextReader) -> list[int]:
    """The ids, as the writer reads them before adding one: at least 498, the last one standing in for those past
    the end (quirk); a file of more lines than that is read whole, where the old fixed list ran past its end."""
    found: list[int] = []
    n = 0
    lines = LineCursor(reader)
    while not lines.eof or len(found) < 498:
        lines.next()
        n = scanf(lines.line.split("\0", 1)[0], "%d").get(0, n)
        found.append(n)
    return found


def dumps(ids: list[int], newest: int) -> str:
    """The file: ids without their runs of repeats and without newest, then newest."""
    kept = [f"{n:d}\n" for x, n in enumerate(ids) if (x == 0 or ids[x - 1] != n) and n != newest]
    return "".join(kept) + f"{newest:d}\n"

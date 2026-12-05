"""A player's sense memory, sense/<bucket>/<name>.sen: the players' ids and mobs' vnums they have sensed, one to a
line, the newest last (libs/dbat/src/entities/senses.cpp)."""

from __future__ import annotations

from dbat.legacy.text import TextReader, scanf

__all__ = ["dumps", "remembered", "sensed"]


def sensed(reader: TextReader) -> list[int]:
    """The ids, each line's (a line without one passed over)."""
    return [n for line in reader.lines() if (n := scanf(line.split("\0", 1)[0], "%d")[0]) is not None]


remembered = sensed  # (the writer reads them the same way)


def dumps(ids: list[int], newest: int) -> str:
    """The file: ids without their runs of repeats and without newest, then newest."""
    kept = [f"{n:d}\n" for x, n in enumerate(ids) if (x == 0 or ids[x - 1] != n) and n != newest]
    return "".join(kept) + f"{newest:d}\n"

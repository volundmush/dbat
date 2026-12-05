"""The toplist, intro/P-T/toplist.itr, as libs/dbat/src/db/etc/toplist.cpp: "<name> <points>", a line for each of
its 25 places."""

from __future__ import annotations

from dbat.legacy.text import TextReader, scanf
from dbat.structs import GameWorld

__all__ = ["PLACES", "dumps", "loads"]

PLACES = 25


def loads(g: GameWorld, reader: TextReader) -> None:
    """The places, into g; any the file is short of are empty. A line whose points can't be read keeps them as they
    were."""
    lines = reader.lines()
    for x in range(PLACES):
        line = next(lines, None)
        if line is None:
            g.topname[x:PLACES] = [""] * (PLACES - x)
            return
        s = scanf(line, "%49s %lld")
        if s.read == 2:
            g.toppoint[x] = s[1]
        g.topname[x] = s.get(0, "")


def dumps(g: GameWorld) -> str:
    return "".join(f"{g.topname[x]} {g.toppoint[x]:d}\n" for x in range(PLACES))

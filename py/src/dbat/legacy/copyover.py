"""The copyover file, copyover.dat, as libs/dbat/src/net/copyover.cpp: who to bring back after a copyover, a line each,
"<socket> <name> <host> <load room> <account>", then the end marker "-1", and after it what else outlives the process
(" restrict <level>")."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass

from dbat.legacy.text import TextReader, scanf
from dbat.vnum import room_vnum

__all__ = ["Malformed", "Player", "Restrict", "dumps", "loads"]


@dataclass(frozen=True, slots=True)
class Player:
    sock: int
    name: str
    host: str
    loadroom: room_vnum
    user: str


@dataclass(frozen=True, slots=True)
class Malformed:
    """A line that isn't a player's."""


@dataclass(frozen=True, slots=True)
class Restrict:
    """The end marker's restriction."""

    level: int


def _marked_restriction(rest: str) -> int | None:
    """The restriction after the end marker's -1 (" restrict N"), if it has one, as sscanf("%*d restrict %d") reads
    it"""
    rest = rest.lstrip(" \t\n\v\f\r")
    if rest.startswith("restrict"):
        s = scanf(rest[8:], "%d")
        if s.read == 1:
            return s[0]
    return None


def loads(reader: TextReader) -> Iterator[Player | Malformed | Restrict]:
    """Each line, in order, up to the end marker (and its restriction, if it has one)."""
    while (line := reader.raw_line()) is not None:
        marker = scanf(line, "%d")
        if marker.read == 1 and marker[0] == -1:  # the end marker
            level = _marked_restriction(marker.rest)
            if level is not None:
                yield Restrict(level)
            return
        s = scanf(line, "%d %127s %127s %d %99s")
        if s.read != 5:
            yield Malformed()
            continue
        yield Player(s[0], s[1], s[2], room_vnum(s[3]), s[4])


def dumps(players: list[Player], restrict: int) -> str:
    out = [f"{p.sock:d} {p.name} {p.host} {p.loadroom.value:d} {p.user}\n" for p in players]
    # After the end marker, so that an older server ignores it. What else outlives the process goes here.
    return "".join(out) + f"-1 restrict {restrict:d}\n"

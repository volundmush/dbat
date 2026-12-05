"""The player index, plrfiles/index, as libs/dbat/src/db/players/index.cpp: a line for each player,

  <id> <name> <level> <flags> <last logon> <admin level> <ship> <ship room> <played>

and a "~" line to end it."""

from __future__ import annotations

from dbat.consts import AdminLevel
from dbat.game_enum import member_or
from dbat.legacy.text import TextReader, ascii_flags, scanf
from dbat.olc.genolc import flag_letters
from dbat.structs import player_index_element

__all__ = ["dumps", "loads"]


def loads(reader: TextReader) -> list[player_index_element]:
    """The index's players. Lines starting with "~" aren't counted, but the first that many lines are read (quirk: a
    "~" line before the end is read as a player, with the name of the one before, and the last player is left out);
    a line short of its name or flags has the one before's (quirk)."""
    lines = list(reader.lines())
    count = sum(1 for line in lines if not line.startswith("~"))
    table = [player_index_element() for _ in range(count)]
    name = bits = ""
    for p, line in zip(table, lines, strict=False):
        p.admlevel = AdminLevel.MORTAL  # in case they're not in the index yet
        s = scanf(line, "%lld %79s %d %63s %lld %d %d %d %lld")
        if s.read >= 1:
            p.id = s[0]
        name, p.level, bits = s.get(1, name), s.get(2, p.level), s.get(3, bits)
        p.admlevel = member_or(AdminLevel, s.get(5, p.admlevel), AdminLevel.MORTAL, f"the player index, {name}")
        p.ship, p.shiproom = s.get(6, p.ship), s.get(7, p.shiproom)
        p.last, p.played = s.get(4, 0), s.get(8, 0)
        p.name = name
        p.flags = p.flags.with_word(0, ascii_flags(bits, 0, "asciiflag_conv"))
    return table


def dumps(table: list[player_index_element]) -> str:
    """The index: every player with a name, then "~"."""
    lines = [
        f"{p.id:d} {p.name} {p.level:d} {flag_letters(p.flags.word(0))} {p.last:d} {p.admlevel:d} {p.ship:d} "
        f"{p.shiproom:d} {p.played:d}\n"
        for p in table
        if p.name
    ]
    return "".join(lines) + "~\n"

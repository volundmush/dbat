"""Copyover, as libs/dbat/src/net/copyover.cpp: so far game_info(), the warnings before one. (Running a copyover,
which hands the connections to a new process, is P6.)"""

from __future__ import annotations

from dbat.consts import CON_MEDIT, CON_OEDIT, CON_PLAYING, CON_REDIT
from dbat.entities.iterate import each_desc
from dbat.net.output import write_to_output
from dbat.structs import GameWorld

__all__ = ["game_info"]


def game_info(g: GameWorld, text: str) -> None:
    """A copyover notice to everyone playing (or editing rooms, objects or mobs)."""
    for i in each_desc(g):
        if i.connected != CON_PLAYING and i.connected not in (CON_REDIT, CON_OEDIT, CON_MEDIT):
            continue
        if i.character is None:
            continue
        write_to_output(g, i, "@r-@R=@D<@GCOPYOVER@D>@R=@r- @W")
        write_to_output(g, i, text)
        write_to_output(g, i, "@n\r\n@R>>>@GMake sure to pick up your bed items and save.@n\r\n")

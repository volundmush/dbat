"""Copyover, as libs/dbat/src/net/copyover.cpp: game_info() and copyover_check(), the warnings before one. (Running
a copyover, which hands the connections to a new process, is P6.)"""

from __future__ import annotations

from dbat.consts import CON_MEDIT, CON_OEDIT, CON_PLAYING, CON_REDIT
from dbat.entities.iterate import each_desc
from dbat.net.output import write_to_output
from dbat.structs import GameWorld
from dbat.util.cint import cdiv, cmod
from dbat.util.formatting import str_format

__all__ = ["copyover_check", "execute_copyover", "game_info"]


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


def copyover_check(g: GameWorld) -> None:
    """Counts a timed copyover down a second, warning everyone as it goes, and runs it at the end."""
    if not g.copyover_timer:
        return
    g.copyover_timer -= 1
    left = g.copyover_timer
    if not left:
        execute_copyover(g)
        return  # only if it was aborted
    # Each minute, then every ten seconds of the last minute, then every five of the last thirty
    if left > 59:
        if cmod(left, 60) == 0:
            game_info(g, str_format("A copyover will be performed in {:d} minute{}.", cdiv(left, 60),
                                    "s" if cdiv(left, 60) > 1 else ""))  # fmt: skip
    elif cmod(left, 10 if left > 29 else 5) == 0:
        game_info(g, str_format("A copyover will be performed in {:d} seconds.", left))


def execute_copyover(g: GameWorld) -> None:
    raise NotImplementedError("running a copyover (execute_copyover()): P7")

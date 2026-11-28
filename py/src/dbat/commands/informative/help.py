"""Help and history, as libs/dbat/src/commands/informative/help.cpp: so far add_history(), which the channels and
tells keep."""

from __future__ import annotations

import time

from dbat.consts import HIST_ALL, HIST_LENGTH
from dbat.entities.character_utils import char_is_npc
from dbat.entities.game_world import game_now
from dbat.structs import GameWorld, char_data
from dbat.util.formatting import str_format

__all__ = ["add_history"]


def add_history(g: GameWorld, ch: char_data, text: str, type_: int) -> None:
    """text, stamped with the hour and minute (local time, as localtime() gives it), added to ch's history of that
    type and to the whole of it."""
    if char_is_npc(ch) or ch.player_specials is None:
        return
    history = ch.player_specials.comm_hist[type_]
    now = time.localtime(game_now(g))
    history.append(str_format("{:02d}:{:02d} {}", now.tm_hour, now.tm_min, text))
    while len(history) > HIST_LENGTH:
        history.pop(0)
    # add this history message to ALL
    if type_ != HIST_ALL:
        add_history(g, ch, text, HIST_ALL)

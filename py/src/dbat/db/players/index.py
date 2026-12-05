"""The player index, plrfiles/index, as libs/dbat/src/db/players.cpp: a line for each player,

  <id> <name> <level> <flags> <last logon> <admin level> <ship> <ship room> <time played>

and "~". Also cleaning out the files of players gone too long.
"""

from __future__ import annotations

import time

from dbat.consts import SECS_PER_REAL_DAY, AdminLevel, PindexFlag
from dbat.structs import GameWorld, player_index_element
from dbat.util.ctype import lower
from dbat.util.log import mud_log
lazy from dbat.storage.players import delete_player_files, save_index

__all__ = [
    "PCLEAN_CRITERIA",
    "clean_pfiles",
    "create_entry",
    "pindex_set_flag",
    "remove_player",
]

# How long a player of each level may be away before their files are cleaned out: (level, days), up to level -1
# (config.cpp's pclean_criteria)
PCLEAN_CRITERIA = ((0, 0), (1, 30), (4, 90), (10, 180), (50, 360), (100, 360), (-1, 0))


def create_entry(g: GameWorld, name: str) -> int:
    """An index entry for name, a new one or a deleted character's of the same name; its place."""
    if g.top_of_p_table == -1:  # no table
        g.player_table = [player_index_element()]
        pos = g.top_of_p_table = 0
    else:
        pos = g.player_index(name)
        if pos == -1:  # new name
            g.top_of_p_table += 1
            g.player_table.append(player_index_element())
            pos = g.top_of_p_table
    g.player_table[pos] = player_index_element(name=lower(name))  # a reused slot still held the old character's
    return pos


def remove_player(g: GameWorld, pfilepos: int) -> None:
    """Removes every file a player has, and their name from the index."""
    p = g.player_table[pfilepos]
    if not p.name:
        return
    delete_player_files(p.name)
    last = time.asctime(time.localtime(p.last))
    mud_log("PCLEAN: {} Lev: {:d} Last: {}", p.name, p.level, last)
    p.name = ""
    save_index(g)


def clean_pfiles(g: GameWorld) -> None:
    """Cleans out the players flagged deleted, and those away longer than their level's criterion allows."""
    for i in range(g.top_of_p_table + 1):
        p = g.player_table[i]
        if PindexFlag.NODELETE in p.flags or not p.name:
            continue
        if PindexFlag.DELETED in p.flags:
            remove_player(g, i)
            continue
        for level, days in PCLEAN_CRITERIA:
            if level <= -1:
                break
            if p.admlevel >= AdminLevel.BUILDER:
                continue
            if p.level <= level and g.now() - p.last >= days * SECS_PER_REAL_DAY:
                remove_player(g, i)
                break


def pindex_set_flag(entry: player_index_element, flag: PindexFlag, on: bool) -> None:
    entry.flags = entry.flags.with_flag(flag, on)

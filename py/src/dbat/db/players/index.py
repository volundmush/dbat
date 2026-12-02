"""The player index, plrfiles/index, as libs/dbat/src/db/players.cpp: a line for each player,

  <id> <name> <level> <flags> <last logon> <admin level> <ship> <ship room> <time played>

and "~". Also cleaning out the files of players gone too long.
"""

from __future__ import annotations

import os
import time

from dbat.consts import INDEX_FILE, LIB_PLRFILES, MAX_FILES, SECS_PER_REAL_DAY, AdminLevel, PindexFlag
from dbat.db.fileop import player_path
from dbat.entities.game_world import game_now
from dbat.game_enum import member_or
from dbat.io.load_error import load_error
from dbat.io.reader import ascii_flags, fields, text_reader
from dbat.io.writer import text_writer
from dbat.olc.genolc import flag_letters
from dbat.structs import GameWorld, player_index_element
from dbat.util.ctype import lower
from dbat.util.log import mud_log
from dbat.util.stringutils import str_eq_nocase

__all__ = [
    "PCLEAN_CRITERIA",
    "build_player_index",
    "clean_pfiles",
    "create_entry",
    "get_id_by_name",
    "get_name_by_id",
    "get_ptable_by_name",
    "pindex_set_flag",
    "player_name_or",
    "remove_player",
    "save_player_index",
]

# How long a player of each level may be away before their files are cleaned out: (level, days), up to level -1
# (config.cpp's pclean_criteria)
PCLEAN_CRITERIA = ((0, 0), (1, 30), (4, 90), (10, 180), (50, 360), (100, 360), (-1, 0))


def build_player_index(g: GameWorld) -> None:
    """Reads plrfiles/index. Lines starting with "~" aren't counted, but the first that many lines are read (quirk: a
    "~" line before the end is read as a player, with the name of the one before, and the last player is left out);
    a line short of its name or flags has the one before's (quirk)."""
    try:
        reader = text_reader.open(f"{LIB_PLRFILES}{INDEX_FILE}")
    except load_error:
        g.top_of_p_table = -1
        mud_log("No player index file!  First new char will be IMP!")
        return
    lines: list[str] = []
    rec_count = 0
    while (line := reader.line()) is not None:
        lines.append(line)
        if not line.startswith("~"):
            rec_count += 1
    if rec_count == 0:
        g.player_table = []
        g.top_of_p_table = -1
        return

    g.player_table = [player_index_element() for _ in range(rec_count)]
    name = bits = ""
    for i in range(rec_count):
        p = g.player_table[i]
        p.admlevel = AdminLevel.MORTAL  # in case they're not in the index yet
        f = fields(lines[i])
        idn = f.number64(-1)
        if f.count == 1:
            p.id = idn
        name = f.word(name, 79)
        p.level = f.number(p.level)
        bits = f.word(bits, 63)
        last = f.number64(0)
        p.admlevel = member_or(AdminLevel, f.number(p.admlevel), AdminLevel.MORTAL, f"the player index, {name}")
        p.ship = f.number(p.ship)
        p.shiproom = f.number(p.shiproom)
        played = f.number64(0)
        p.last = last
        p.played = played
        p.name = name
        p.flags = p.flags.with_word(0, ascii_flags(bits, 0, "asciiflag_conv"))
        g.top_idnum = max(g.top_idnum, p.id)
    g.top_of_p_file = g.top_of_p_table = rec_count - 1


def create_entry(g: GameWorld, name: str) -> int:
    """An index entry for name, a new one or a deleted character's of the same name; its place."""
    if g.top_of_p_table == -1:  # no table
        g.player_table = [player_index_element()]
        pos = g.top_of_p_table = 0
    else:
        pos = get_ptable_by_name(g, name)
        if pos == -1:  # new name
            g.top_of_p_table += 1
            g.player_table.append(player_index_element())
            pos = g.top_of_p_table
    g.player_table[pos] = player_index_element(name=lower(name))  # a reused slot still held the old character's
    return pos


def save_player_index(g: GameWorld) -> None:
    out = text_writer(f"{LIB_PLRFILES}{INDEX_FILE}", True)
    for i in range(g.top_of_p_table + 1):
        p = g.player_table[i]
        if not p.name:
            continue
        out.write(
            f"{p.id:d} {p.name} {p.level:d} {flag_letters(p.flags.word(0))} {p.last:d} {p.admlevel:d} {p.ship:d} "
            f"{p.shiproom:d} {p.played:d}\n"
        )
    out.write("~\n")
    out.commit()


def get_ptable_by_name(g: GameWorld, name: str) -> int:
    for i in range(g.top_of_p_table + 1):
        if str_eq_nocase(g.player_table[i].name, name):
            return i
    return -1


def get_name_by_id(g: GameWorld, id_: int) -> str | None:
    for i in range(g.top_of_p_table + 1):
        if g.player_table[i].id == id_:
            return g.player_table[i].name
    return None


def get_id_by_name(g: GameWorld, name: str) -> int:
    i = get_ptable_by_name(g, name)
    return g.player_table[i].id if i >= 0 else -1


def remove_player(g: GameWorld, pfilepos: int) -> None:
    """Removes every file a player has, and their name from the index."""
    p = g.player_table[pfilepos]
    if not p.name:
        return
    for i in range(MAX_FILES):
        path = player_path(i, p.name)
        if path is not None and os.path.exists(path):
            os.remove(path)
    last = time.asctime(time.localtime(p.last))
    mud_log("PCLEAN: {} Lev: {:d} Last: {}", p.name, p.level, last)
    p.name = ""
    save_player_index(g)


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
            if p.level <= level and game_now(g) - p.last >= days * SECS_PER_REAL_DAY:
                remove_player(g, i)
                break


def player_name_or(g: GameWorld, id_: int, otherwise: str) -> str:
    """(players.cpp) The name of the player of that idnum, or otherwise."""
    name = get_name_by_id(g, id_)
    return name if name is not None else otherwise


def pindex_set_flag(entry: player_index_element, flag: PindexFlag, on: bool) -> None:
    entry.flags = entry.flags.with_flag(flag, on)

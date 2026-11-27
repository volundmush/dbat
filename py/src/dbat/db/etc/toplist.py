"""The toplist, as libs/dbat/src/db/etc/toplist.cpp: so far loading it."""

from __future__ import annotations

from dbat.consts import INTRO_FILE
from dbat.io.load_error import load_error
from dbat.io.paths import player_file
from dbat.io.reader import fields, text_reader
from dbat.structs import GameWorld
from dbat.util.log import mud_log

__all__ = ["topLoad"]


def topLoad(g: GameWorld) -> None:
    """25 places, a line each; any the file is short of are empty. A line whose points can't be read keeps them as
    they were."""
    path = player_file(INTRO_FILE, "toplist")
    try:
        if path is None:
            raise load_error("", 0, "")
        file = text_reader.open(path)
    except load_error:
        mud_log("ERROR: Toplist file does not exist.")
        return
    g.TOPLOADED = 1
    x = 0
    while x < 25:
        line = file.line()
        if line is None:
            break
        f = fields(line)
        name = f.word("", 49)
        points = f.number64(0)
        if f.count == 2:
            g.toppoint[x] = points
        g.topname[x] = name
        x += 1
    while x < 25:
        g.topname[x] = ""
        x += 1

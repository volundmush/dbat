"""Role-play, as libs/dbat/src/commands/informative/rp.cpp: so far the introductions file, which entering the game
reads. (The commands are P5.)"""

from __future__ import annotations

from dbat.consts import INTRO_FILE
from dbat.db.fileop import player_path
from dbat.entities.character_utils import char_get_name, char_is_npc
from dbat.io.load_error import load_error
from dbat.io.reader import fields, text_reader
from dbat.io.writer import text_writer
from dbat.structs import char_data
from dbat.util.log import mud_log
from dbat.util.stringutils import str_eq_nocase

__all__ = ["introCreate", "readIntro"]


def introCreate(ch: char_data) -> None:
    path = player_path(INTRO_FILE, char_get_name(ch))
    if path is None:
        return
    out = text_writer(path, True)
    out.write("Gibbles Gibbles\n")
    if not out.commit():
        mud_log("ERROR: could not save user, {}, to filename, {}.", char_get_name(ch), path)


def readIntro(ch: char_data, vict: char_data | None) -> int:
    """Whether ch knows vict by name (1, and always for an NPC), doesn't (0), or has no introductions file (2)."""
    if vict is None:
        return 0
    if char_is_npc(ch) or char_is_npc(vict):
        return 1
    path = player_path(INTRO_FILE, char_get_name(ch))
    if path is None:
        introCreate(ch)
        return 2
    try:
        file = text_reader.open(path)
    except load_error:
        return 2
    if vict is ch:
        return 0
    known = False
    while (line := file.line()) is not None:
        first = fields(line.split("\0", 1)[0])
        filler = first.word("", 49)
        if first.count and str_eq_nocase(char_get_name(vict), filler):
            known = True
    return 1 if known else 0

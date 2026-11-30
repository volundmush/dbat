"""A player's script variables, plrvars/<bucket>/<name>.mem, as libs/dbat/src/db/players/script_vars.cpp: a line for
each global variable a script set on them, "<name> <context> <value>", the name lowercased as it is read. Variables
whose names start with "-" aren't saved."""

from __future__ import annotations

import os

from dbat.consts import ADMLVL_GOD, LOG_NRM, SCRIPT_VARS_FILE
from dbat.db.fileop import player_path
from dbat.dg.dg_variables import add_var
from dbat.entities import Character
from dbat.entities.character_utils import char_get_name, char_is_npc
from dbat.io.load_error import load_error
from dbat.io.reader import c_atol, text_reader
from dbat.io.writer import text_writer
from dbat.structs import GameWorld, script_data
from dbat.util.args import skip_spaces, take_word
from dbat.util.log import mud_log, mudlog

__all__ = ["read_saved_vars", "save_char_vars"]


def read_saved_vars(ch: Character) -> None:
    """Loads a character's saved variables."""
    if ch.script is not None:  # from inside the game, the vars aren't removed: don't make them again
        return
    ch.script = script_data()  # the script, which holds the vars, comes first: later calls to "remote" need one
    fn = player_path(SCRIPT_VARS_FILE, char_get_name(ch))
    try:
        if fn is None:
            raise load_error("", 0, "")
        reader = text_reader.open(fn)
    except load_error:
        mud_log("{} had no variable file", char_get_name(ch))
        return
    while (line := reader.line()) is not None:
        name, rest = take_word(line)
        context, rest = take_word(rest)
        add_var(ch.script.global_vars, name, skip_spaces(rest), c_atol(context))


def save_char_vars(g: GameWorld, ch: Character) -> None:
    """Saves a character's variables out to disk."""
    if ch.script is None or char_is_npc(ch):  # no script, and so no variables, while the player is logging in
        return
    fn = player_path(SCRIPT_VARS_FILE, char_get_name(ch))
    if fn is None:
        return
    variables = ch.script.global_vars
    if variables.empty():
        if os.path.exists(fn):
            os.remove(fn)
        return
    out = text_writer(fn, True)
    for v in variables:  # context is always zero for now
        if not v.name.startswith("-"):  # don't save if it begins with -
            out.write(f"{v.name} {v.context:d} {v.value}\n")
    if not out.commit():
        mudlog(g, LOG_NRM, ADMLVL_GOD, True, "SYSERR: Could not write player variable file {}.", fn)

"""The context sensitive help for OLC, as libs/dbat/src/db/context_help.cpp: so far booting it (showing it comes with
OLC, P7)."""

from __future__ import annotations

import sys

from dbat.consts import CONTEXT_HELP_FILE, NUM_CONTEXTS
from dbat.io.load_error import load_error
from dbat.io.paths import why_unreadable
from dbat.io.reader import fields, text_reader
from dbat.structs import GameWorld
from dbat.util.log import mud_log

__all__ = ["NO_HELP", "boot_context_help"]

NO_HELP = "No help available (yet)!\r\n"


def boot_context_help(g: GameWorld) -> None:
    """The context help file, text/contexthelp: "#<context>" and its text up to a "~", for each context that has
    one."""
    g.context_help_list = [NO_HELP] * NUM_CONTEXTS  # init to "no help" string
    try:
        reader = text_reader.open(CONTEXT_HELP_FILE)
    except load_error:
        mud_log("No context help found : {}", why_unreadable(CONTEXT_HELP_FILE))
        return
    while (line := reader.line()) is not None:
        if not line.startswith("#"):
            continue
        f = fields(line[1:])
        num = f.number(0)
        if not f.count or num < 0 or num >= NUM_CONTEXTS:
            continue
        try:
            text = reader.tilde_string("Context sensitive help")
        except load_error as e:
            mud_log("SYSERR: {}", e.text())
            sys.exit(1)
        if not text:  # an empty one is no help, as it was (it was a null, which showing it would crash on)
            continue
        g.context_help_list[num] = text

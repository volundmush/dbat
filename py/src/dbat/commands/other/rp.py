"""Role-play tools for immortals and players, as libs/dbat/src/commands/other/rp.cpp: so far log_imm_action(), which
the item commands call. (The commands are P5f.)"""

from __future__ import annotations

import sys

from dbat.consts import REQUEST_FILE
from dbat.entities.game_world import game_now
from dbat.io.paths import file_size
from dbat.io.writer import append_file
from dbat.structs import GameWorld
from dbat.util.formatting import str_format
from dbat.util.stringutils import asctime_text

__all__ = ["log_imm_action"]


def log_imm_action(g: GameWorld, text: str) -> None:
    """An immortal's deed, written to the request file (unless it has grown too big)."""
    try:
        size = file_size(REQUEST_FILE)
    except OSError as e:
        print(f"SYSERR: Can't stat() file: {e.strerror}", file=sys.stderr)
        return
    if size >= g.config_info.operation.max_filesize * 4:
        return
    if not append_file(REQUEST_FILE, str_format("{:<15.15} :: {}\n", asctime_text(game_now(g))[4:], text)):
        print("SYSERR: log_imm_action", file=sys.stderr)

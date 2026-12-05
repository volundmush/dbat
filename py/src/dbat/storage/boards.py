"""Bulletin boards' files, etc/boards/<vnum> (dbat.legacy.boards): each board loaded at boot, a new one made the first
time its object is looked at, and saved as it changes (PYTHON_PORT.md §8.15)."""

from __future__ import annotations

import contextlib
import os
import time

from dbat.consts import BOARD_DIRECTORY, CURRENT_BOARD_VER, VAL_BOARD_ERASE, VAL_BOARD_READ, VAL_BOARD_WRITE
from dbat.legacy import boards
from dbat.load_error import load_error
from dbat.storage import files
from dbat.storage.paths import ensure_directory, list_directory
from dbat.structs import GameWorld, board_info
from dbat.util.log import mud_log
from dbat.util.stringutils import parse_int
from dbat.vnum import obj_vnum
lazy from dbat.systems.boards import memory_slot, message_saveable

__all__ = ["board_path", "create_board", "init_boards", "load_board", "save_board"]


def board_path(vnum: obj_vnum) -> str:
    return f"{BOARD_DIRECTORY}{vnum.value}"


def load_board(g: GameWorld, board_vnum: obj_vnum) -> board_info | None:
    """A board's file, or None if it can't be loaded; load_error if a message is broken. A board with no object whose
    file is a week old is deleted. The file is saved again, which also repairs anything corrected."""
    path = board_path(board_vnum)
    try:
        reader = files.open_text(path)
    except load_error:
        mud_log("Request to open board [vnum {:d}] failed - unable to open file '{}'.", board_vnum, path)
        return None
    t = boards.read_head(g, reader, board_vnum)
    if t is None:
        return None

    board = board_info(vnum=board_vnum)
    # if the object exists, the object trumps the board file settings
    obj = g.board_proto(board_vnum)
    if obj is None:
        mud_log("No associated object exists when attempting to create a board [vnum {:d}].", board_vnum)
        # auto delete only if the file hasn't been modified in the last 7 days
        try:
            modified: float | None = os.path.getmtime(path)
        except OSError:
            modified = None
        if modified is not None and time.time() - modified > 7 * 24 * 3600:
            mud_log("Deleting old board file '{}' [vnum {:d}].  7 days without modification & no associated object.",
                    path, board_vnum)  # fmt: skip
            with contextlib.suppress(OSError):
                os.remove(path)
            return None
        board.read_lvl, board.write_lvl, board.remove_lvl = t[0], t[1], t[2]
        board.version = t[4]
        mud_log("Board vnum {:d}, Version {:d}", board.vnum, board.version)
    else:
        levels = (obj.value[VAL_BOARD_READ], obj.value[VAL_BOARD_WRITE], obj.value[VAL_BOARD_ERASE])
        if tuple(t[:3]) != levels:
            mud_log("Mismatch in board <-> object read/write/remove settings for board [vnum: {:d}]. Correcting.",
                    board_vnum)  # fmt: skip
        board.read_lvl, board.write_lvl, board.remove_lvl = levels
        board.version = t[4]

    boards.read_body(reader, board, t[3], lambda msg: memory_slot(g, msg))
    save_board(g, board)
    return board


def init_boards(g: GameWorld) -> None:
    """Every board's file, at boot; the game stops if a message is broken."""
    if not ensure_directory(BOARD_DIRECTORY):
        mud_log("Unable to open/create directory '{}' - Exiting", BOARD_DIRECTORY)
        raise SystemExit(1)

    names = list_directory(BOARD_DIRECTORY)
    if names is None:
        mud_log("Funny, no board files found.\n")
        return

    # board files are named by vnum; skip ".cvsignore" and anything else
    for name in names:
        number = name.split("\0", 1)[0]
        if not (number and all("0" <= c <= "9" for c in number)):
            continue
        try:
            board = load_board(g, obj_vnum(parse_int(name)))
        except load_error as e:
            mud_log("SYSERR: {}", e.text())
            raise SystemExit(1) from None
        if board is not None:
            g.bboards.insert(0, board)

    messages = sum(len(b.messages) for b in g.bboards)
    mud_log("There are {:d} boards located; {:d} messages", len(g.bboards), messages)


def create_board(g: GameWorld, board_vnum: obj_vnum) -> board_info | None:
    """Creates an empty board for an object that has no board file yet, and adds it to g.bboards."""
    path = board_path(board_vnum)
    if os.path.exists(path):
        mud_log("Preexisting board file when attempting to create new board [vnum: {:d}]. Attempting to correct.",
                board_vnum)  # fmt: skip
        with contextlib.suppress(OSError):
            os.remove(path)

    board = board_info()
    obj = g.board_proto(board_vnum)
    if obj is None:
        mud_log("Creating board [vnum: {:d}] though no associated object with that vnum can be found. Using defaults.",
                board_vnum)  # fmt: skip
        board.read_lvl = board.write_lvl = board.remove_lvl = g.config_info.play.level_cap
    else:
        board.read_lvl = obj.value[VAL_BOARD_READ]
        board.write_lvl = obj.value[VAL_BOARD_WRITE]
        board.remove_lvl = obj.value[VAL_BOARD_ERASE]
    board.vnum = board_vnum
    board.version = CURRENT_BOARD_VER

    if not save_board(g, board):
        mud_log("Hm. Error while creating new board file [vnum: {:d}]. Unable to create new file.", board_vnum)
        return None
    g.bboards.insert(0, board)
    return board


def save_board(g: GameWorld, board: board_info | None) -> bool:
    if board is None:
        return False
    path = board_path(board.vnum)
    if not files.replace(path, boards.dumps(board, (m for m in board.messages if message_saveable(g, m)))):
        mud_log("Hm. Error while creating attempting to save board [vnum: {:d}].  Unable to create file '{}'",
                board.vnum, path)  # fmt: skip
        return False
    return True

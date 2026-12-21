"""Bulletin boards, in the database (M2c), each as its file etc/boards/<vnum> had it (dbat.legacy.boards, kept by
storage/etc_json.py as a document by name): each board loaded at boot, a new one made the first time its object is
looked at, and saved as it changes (PORT_HISTORY.md §8.15)."""

from __future__ import annotations

import time
from typing import cast

from dbat.consts import BOARD_DIRECTORY, CURRENT_BOARD_VER, VAL_BOARD_ERASE, VAL_BOARD_READ, VAL_BOARD_WRITE
from dbat.legacy import boards
from dbat.legacy.text import TextReader
from dbat.load_error import LoadError
from dbat.structs import Board, GameWorld
from dbat.util.encoding import encode
from dbat.util.log import mud_log
from dbat.vnum import obj_vnum
lazy from dbat.storage import etc_json
lazy from dbat.storage.world import stored
lazy from dbat.systems.boards import memory_slot, message_saveable

__all__ = ["board_path", "create_board", "init_boards", "load_board", "save_board"]


def board_path(vnum: obj_vnum) -> str:
    return f"{BOARD_DIRECTORY}{vnum.value}"


def load_board(g: GameWorld, board_vnum: obj_vnum) -> Board | None:
    """A board's file, or None if it can't be loaded; LoadError if a message is broken. A board with no object whose
    file is a week old is deleted. The file is saved again, which also repairs anything corrected."""
    path = board_path(board_vnum)
    document = cast("etc_json.BoardDocument | None", g.world_store.get("boards", board_vnum.value))
    if document is None:
        mud_log(f"Request to open board [vnum {board_vnum}] failed - unable to open file '{path}'.")
        return None
    reader = TextReader(path, etc_json.board_text(document))
    t = boards.read_head(g, reader, board_vnum)
    if t is None:
        return None

    board = Board(vnum=board_vnum)
    # if the object exists, the object trumps the board file settings
    obj = g.board_proto(board_vnum)
    if obj is None:
        mud_log(f"No associated object exists when attempting to create a board [vnum {board_vnum}].")
        # auto delete only if it hasn't been saved in the last 7 days
        if time.time() - document.saved_at > 7 * 24 * 3600:
            mud_log(
                f"Deleting old board file '{path}' [vnum {board_vnum}].  7 days without modification & no associated "
                "object."
            )
            _delete(g, board_vnum)
            return None
        board.read_lvl, board.write_lvl, board.remove_lvl = t[0], t[1], t[2]
        board.version = t[4]
        mud_log(f"Board vnum {board.vnum}, Version {board.version}")
    else:
        levels = (obj.value[VAL_BOARD_READ], obj.value[VAL_BOARD_WRITE], obj.value[VAL_BOARD_ERASE])
        if tuple(t[:3]) != levels:
            mud_log(
                f"Mismatch in board <-> object read/write/remove settings for board [vnum: {board_vnum}]. Correcting."
            )
        board.read_lvl, board.write_lvl, board.remove_lvl = levels
        board.version = t[4]

    boards.read_body(reader, board, t[3], lambda msg: memory_slot(g, msg))
    save_board(g, board)
    return board


def init_boards(g: GameWorld) -> None:
    """Every board, at boot (in their files' names' order, as the folder listed them); the game stops if a message is
    broken."""
    numbers = sorted((cast("etc_json.BoardDocument", d).board for d in g.world_store.all("boards")),
                     key=lambda n: encode(str(n)))  # fmt: skip
    for number in numbers:
        try:
            board = load_board(g, obj_vnum(number))
        except LoadError as e:
            mud_log(f"SYSERR: {e.text()}")
            raise SystemExit(1) from None
        if board is not None:
            g.bboards.insert(0, board)

    messages = sum(len(b.messages) for b in g.bboards)
    mud_log(f"There are {len(g.bboards)} boards located; {messages} messages")


def create_board(g: GameWorld, board_vnum: obj_vnum) -> Board | None:
    """Creates an empty board for an object that has no board file yet, and adds it to g.bboards."""
    if g.world_store.get("boards", board_vnum.value) is not None:
        mud_log(
            f"Preexisting board file when attempting to create new board [vnum: {board_vnum}]. Attempting to correct."
        )
        _delete(g, board_vnum)

    board = Board()
    obj = g.board_proto(board_vnum)
    if obj is None:
        mud_log(
            f"Creating board [vnum: {board_vnum}] though no associated object with that vnum can be found. Using "
            "defaults."
        )
        board.read_lvl = board.write_lvl = board.remove_lvl = g.config_info.play.level_cap
    else:
        board.read_lvl = obj.value[VAL_BOARD_READ]
        board.write_lvl = obj.value[VAL_BOARD_WRITE]
        board.remove_lvl = obj.value[VAL_BOARD_ERASE]
    board.vnum = board_vnum
    board.version = CURRENT_BOARD_VER

    if not save_board(g, board):
        mud_log(f"Hm. Error while creating new board file [vnum: {board_vnum}]. Unable to create new file.")
        return None
    g.bboards.insert(0, board)
    return board


def save_board(g: GameWorld, board: Board | None) -> bool:
    if board is None:
        return False
    path = board_path(board.vnum)
    text = boards.dumps(board, (m for m in board.messages if message_saveable(g, m)))
    document = etc_json.board_document(board.vnum.value, text, int(time.time()))
    if not stored(g, lambda: g.world_store.save("boards", [document]), f"SYSERR: Can't write {path}."):
        mud_log(
            f"Hm. Error while creating attempting to save board [vnum: {board.vnum}].  Unable to create file '{path}'"
        )
        return False
    return True


def _delete(g: GameWorld, board_vnum: obj_vnum) -> None:
    stored(g, lambda: g.world_store.delete("boards", board_vnum.value), f"SYSERR: Can't delete board {board_vnum}.")

"""Bulletin boards' files, as libs/dbat/src/db/boards.cpp: loading them at boot and saving them. (Reading, writing
and removing messages are commands, P5.)

Any ITEM_BOARD object is a board; its file etc/boards/<vnum> is created the first time it is looked at:

  Board File
  <read level> <write level> <remove level> <messages> <version>
  #<n>
  <poster>
  <timestamp>
  <subject>
  <text>~
  ...
  S<slot> <reader> <timestamp>      a message someone has read, in one of BOARD_MEMORY_SLOTS lists
"""

from __future__ import annotations

import contextlib
import os
import time

from dbat.consts import (
    BOARD_DIRECTORY,
    BOARD_MEMORY_SLOTS,
    CURRENT_BOARD_VER,
    VAL_BOARD_ERASE,
    VAL_BOARD_READ,
    VAL_BOARD_WRITE,
)
from dbat.db.players.index import get_id_by_name
from dbat.entities.accessors import obj_get_value
from dbat.io.files import encode
from dbat.io.load_error import load_error
from dbat.io.paths import ensure_directory, list_directory
from dbat.io.reader import fields, text_reader
from dbat.io.writer import text_writer
from dbat.structs import GameWorld, board_info, board_memory, board_msg, obj_data
from dbat.util.cint import cmod
from dbat.util.log import mud_log
from dbat.util.stringutils import parse_int
from dbat.vnum import obj_vnum

__all__ = [
    "board_vnum_of",
    "create_new_board",
    "init_boards",
    "locate_board",
    "save_board",
]

_SPACES = " \t\n\r\v\f"


def board_proto(g: GameWorld, vnum: obj_vnum) -> obj_data | None:
    """The prototype of a board's object, or None if it has none."""
    return g.obj_proto.find(vnum)


def board_path(vnum: obj_vnum) -> str:
    return f"{BOARD_DIRECTORY}{vnum.value}"


def memory_slot(g: GameWorld, msg: board_msg) -> int:
    """The memory[] bucket for a message. A deleted poster has id -1, which can make the sum negative."""
    slot = cmod(
        cmod(msg.timestamp, BOARD_MEMORY_SLOTS) + cmod(get_id_by_name(g, msg.name), BOARD_MEMORY_SLOTS),
        BOARD_MEMORY_SLOTS,
    )
    return slot + BOARD_MEMORY_SLOTS if slot < 0 else slot


def message_being_written(g: GameWorld, msg: board_msg) -> bool:
    """True if a player's editor is currently writing into this message."""
    for _, d in g.descriptors.visit():
        if not d.connected and d.str is not None:
            raise NotImplementedError("a descriptor's editor writing into a board message: P5")
    return False


def message_saveable(g: GameWorld, msg: board_msg) -> bool:
    """Saved messages: finished ones. Unfinished ones are written when their author saves them."""
    return bool(msg.data) and not message_being_written(g, msg)


def add_message_tail(board: board_info, msg: board_msg) -> None:
    last = board.messages
    msg.next = None
    if last is None:
        msg.prev = None
        board.messages = msg
        return
    while last.next is not None:
        last = last.next
    last.next = msg
    msg.prev = last


def parse_header(g: GameWorld, line: str, t: list[int], vnum: obj_vnum, path: str) -> None:
    """Reads the "Board File" level line: read write remove count version. Missing fields get defaults."""
    f = fields(line)
    for i in range(5):
        t[i] = f.number(t[i])
        if f.count != i + 1:
            break
    found = f.count
    if found == 5:
        return
    if found == 4:
        mud_log(
            "Parse error on board [vnum: {:d}], file '{}' - attempting to correct [4] args expecting 5.", vnum, path
        )
        t[4] = 1
    else:
        mud_log(
            "Parse error on board [vnum: {:d}], file '{}' - attempting to correct [< 4] args expecting 5.", vnum, path
        )
        t[0] = t[1] = t[2] = g.config_info.play.level_cap
        t[3] = -1
        t[4] = CURRENT_BOARD_VER


def parse_memory_line(g: GameWorld, board: board_info, line: str) -> None:
    """ "S<slot> <reader> <timestamp>": a read record. Kept only if it still matches a loaded message, so messages
    must be loaded first. Records are dropped silently: deleted messages are normal."""
    f = fields(line[1:])
    slot = f.number(0)
    reader = f.word("", 127)
    timestamp = f.number(0)
    if f.count != 3:
        return
    if slot < 0 or slot >= BOARD_MEMORY_SLOTS:
        return
    msg = board.messages
    while msg is not None:
        if msg.timestamp == timestamp and memory_slot(g, msg) == slot:
            break
        msg = msg.next
    if msg is None:
        return
    board.memory[slot] = board_memory(name=reader, timestamp=timestamp, next=board.memory[slot])


def parse_message(in_: text_reader, board: board_info) -> bool:
    """After a "#<n>" line: poster, timestamp, subject, then the text up to '~'. The poster and the timestamp are
    read as fscanf("%s\\n") and fscanf("%ld\\n") read them, so the whitespace after each goes too (quirk: the subject
    loses the spaces it starts with, and blank lines before it)."""
    rest = in_.text[in_.position :]
    f = fields(rest)
    poster = f.word("", 127)
    timestamp = f.number64(0)
    read = f.count == 2
    after = f.rest
    if read:
        after = after.lstrip(_SPACES)
    in_.bytes(len(encode(rest[: len(rest) - len(after)])))
    if not read:
        mud_log("Parse error in message for board [vnum: {:d}].  Skipping.", board.vnum)
        return False
    subject = in_.line() or ""
    data = in_.tilde_string(f"board {board.vnum.value}'s message")
    add_message_tail(board, board_msg(name=poster, timestamp=timestamp, subject=subject, data=data))
    return True


def load_board(g: GameWorld, board_vnum: obj_vnum) -> board_info | None:
    """A board's file (see the format above), or None if it can't be loaded; load_error if a message is broken."""
    path = board_path(board_vnum)
    try:
        file = text_reader.open(path)
    except load_error:
        mud_log("Request to open board [vnum {:d}] failed - unable to open file '{}'.", board_vnum, path)
        return None
    if (file.line() or "") != "Board File":
        mud_log("Invalid board file '{}' [vnum: {:d}] - failed to load.", path, board_vnum)
        return None

    # oddly enough, most errors in board files can be ignored, setting defaults
    t = [0] * 5
    parse_header(g, file.line() or "", t, board_vnum, path)
    if t[4] != CURRENT_BOARD_VER:
        mud_log(
            "SYSERR: Board file '{}' [vnum: {:d}] is format version {:d}; only version {:d} is supported. Not loaded.",
            path,
            board_vnum,
            t[4],
            CURRENT_BOARD_VER,
        )
        return None

    board = board_info(vnum=board_vnum)

    # if the object exists, the object trumps the board file settings
    obj = board_proto(g, board_vnum)
    if obj is None:
        mud_log("No associated object exists when attempting to create a board [vnum {:d}].", board_vnum)
        # auto delete only if the file hasn't been modified in the last 7 days
        try:
            modified = os.path.getmtime(path)
        except OSError:
            modified = None
        if modified is not None and time.time() - modified > 7 * 24 * 3600:
            mud_log(
                "Deleting old board file '{}' [vnum {:d}].  7 days without modification & no associated object.",
                path,
                board_vnum,
            )
            with contextlib.suppress(OSError):
                os.remove(path)
            return None
        board.read_lvl = t[0]
        board.write_lvl = t[1]
        board.remove_lvl = t[2]
        board.version = t[4]
        mud_log("Board vnum {:d}, Version {:d}", board.vnum, board.version)
    else:
        if (
            t[0] != obj_get_value(obj, VAL_BOARD_READ)
            or t[1] != obj_get_value(obj, VAL_BOARD_WRITE)
            or t[2] != obj_get_value(obj, VAL_BOARD_ERASE)
        ):
            mud_log(
                "Mismatch in board <-> object read/write/remove settings for board [vnum: {:d}]. Correcting.",
                board_vnum,
            )
        board.read_lvl = obj_get_value(obj, VAL_BOARD_READ)
        board.write_lvl = obj_get_value(obj, VAL_BOARD_WRITE)
        board.remove_lvl = obj_get_value(obj, VAL_BOARD_ERASE)
        board.version = t[4]
    board.num_messages = t[3]

    msg_num = 0
    while (line := file.line()) is not None:
        if line.startswith("S"):
            parse_memory_line(g, board, line)
        elif line.startswith("#"):
            msg_num += parse_message(file, board)

    if msg_num != board.num_messages:
        mud_log(
            "Board [vnum: {:d}] message count ({:d}) not equal to actual message count ({:d}). Correcting.",
            board.vnum,
            board.num_messages,
            msg_num,
        )
        board.num_messages = msg_num
    # rewrite the file, which also repairs anything corrected above
    save_board(g, board)
    return board


def _is_number_name(name: str) -> bool:
    return bool(name) and all("0" <= c <= "9" for c in name)


def init_boards(g: GameWorld) -> None:
    if not ensure_directory(BOARD_DIRECTORY):
        mud_log("Unable to open/create directory '{}' - Exiting", BOARD_DIRECTORY)
        raise SystemExit(1)

    names = list_directory(BOARD_DIRECTORY)
    if names is None:
        mud_log("Funny, no board files found.\n")
        return

    # board files are named by vnum; skip ".cvsignore" and anything else
    for name in names:
        if not _is_number_name(name.split("\0", 1)[0]):
            continue
        try:
            board = load_board(g, obj_vnum(parse_int(name)))
        except load_error as e:
            mud_log("SYSERR: {}", e.text())
            raise SystemExit(1) from None
        if board is not None:
            board.next = g.bboards
            g.bboards = board

    boards = messages = 0
    b = g.bboards
    while b is not None:
        m = b.messages
        while m is not None:
            messages += 1
            m = m.next
        boards += 1
        b = b.next
    mud_log("There are {:d} boards located; {:d} messages", boards, messages)


def create_new_board(g: GameWorld, board_vnum: obj_vnum) -> board_info | None:
    """Creates an empty board for an object that has no board file yet, and adds it to bboards."""
    path = board_path(board_vnum)
    if os.path.exists(path):
        mud_log(
            "Preexisting board file when attempting to create new board [vnum: {:d}]. Attempting to correct.",
            board_vnum,
        )
        with contextlib.suppress(OSError):
            os.remove(path)

    board = board_info()
    obj = board_proto(g, board_vnum)
    if obj is None:
        mud_log(
            "Creating board [vnum: {:d}] though no associated object with that vnum can be found. Using defaults.",
            board_vnum,
        )
        cap = g.config_info.play.level_cap
        board.read_lvl = board.write_lvl = board.remove_lvl = cap
    else:
        board.read_lvl = obj_get_value(obj, VAL_BOARD_READ)
        board.write_lvl = obj_get_value(obj, VAL_BOARD_WRITE)
        board.remove_lvl = obj_get_value(obj, VAL_BOARD_ERASE)
    board.vnum = board_vnum
    board.version = CURRENT_BOARD_VER

    if not save_board(g, board):
        mud_log("Hm. Error while creating new board file [vnum: {:d}]. Unable to create new file.", board_vnum)
        return None
    board.next = g.bboards
    g.bboards = board
    return board


def locate_board(g: GameWorld, board_vnum: obj_vnum) -> board_info | None:
    board = g.bboards
    while board is not None:
        if board.vnum == board_vnum:
            return board
        board = board.next
    return None


def save_board(g: GameWorld, board: board_info | None) -> bool:
    if board is None:
        return False
    out = text_writer(board_path(board.vnum))
    saved = 0
    msg = board.messages
    while msg is not None:
        if message_saveable(g, msg):
            saved += 1
        msg = msg.next
    out.print(
        "Board File\n{:d} {:d} {:d} {:d} {:d}\n",
        board.read_lvl,
        board.write_lvl,
        board.remove_lvl,
        saved,
        CURRENT_BOARD_VER,
    )
    i = 1
    msg = board.messages
    while msg is not None:
        if message_saveable(g, msg):
            out.print("#{:d}\n{}\n{:d}\n{}\n{}~\n", i, msg.name, msg.timestamp, msg.subject, msg.data)
            i += 1
        msg = msg.next
    for slot in range(BOARD_MEMORY_SLOTS):
        mem = board.memory[slot]
        while mem is not None:
            out.print("S{:d} {} {:d}\n", slot, mem.name, mem.timestamp)
            mem = mem.next
    if not out.commit():
        mud_log(
            "Hm. Error while creating attempting to save board [vnum: {:d}].  Unable to create file '{}'",
            board.vnum,
            out.path,
        )
        return False
    return True


def board_vnum_of(g: GameWorld, obj: obj_data) -> obj_vnum:
    """The board obj is, by its vnum (-1 for one with no prototype)."""
    from dbat.entities.objects import obj_get_vnum

    v = obj_get_vnum(g, obj)
    return v if v is not None else obj_vnum(-1)

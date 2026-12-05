"""Bulletin boards' files, etc/boards/<vnum>, as libs/dbat/src/db/boards.cpp:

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

from collections.abc import Callable, Iterable

from dbat.consts import BOARD_MEMORY_SLOTS, CURRENT_BOARD_VER
from dbat.legacy.text import TextReader, scanf
from dbat.structs import GameWorld, board_info, board_memory, board_msg
from dbat.util.log import mud_log
from dbat.vnum import obj_vnum

__all__ = ["dumps", "read_body", "read_head"]

_SPACES = " \t\n\r\v\f"


def _levels(g: GameWorld, line: str, vnum: obj_vnum, path: str) -> list[int]:
    """The "Board File" levels line: read, write, remove, count and version. Missing fields get defaults."""
    s = scanf(line, "%d %d %d %d %d")
    t = [s.get(i, 0) for i in range(5)]
    if s.read == 5:
        return t
    if s.read == 4:
        mud_log("Parse error on board [vnum: {:d}], file '{}' - attempting to correct [4] args expecting 5.", vnum,
                path)  # fmt: skip
        t[4] = 1
    else:
        mud_log("Parse error on board [vnum: {:d}], file '{}' - attempting to correct [< 4] args expecting 5.", vnum,
                path)  # fmt: skip
        t[0] = t[1] = t[2] = g.config_info.play.level_cap
        t[3] = -1
        t[4] = CURRENT_BOARD_VER
    return t


def read_head(g: GameWorld, reader: TextReader, vnum: obj_vnum) -> list[int] | None:
    """The file's first two lines: the levels, message count and version; None if it isn't a board file of the
    version read (as logged)."""
    path = reader.name
    if (reader.line() or "") != "Board File":
        mud_log("Invalid board file '{}' [vnum: {:d}] - failed to load.", path, vnum)
        return None
    # oddly enough, most errors in board files can be ignored, setting defaults
    t = _levels(g, reader.line() or "", vnum, path)
    if t[4] != CURRENT_BOARD_VER:
        mud_log("SYSERR: Board file '{}' [vnum: {:d}] is format version {:d}; only version {:d} is supported. Not "
                "loaded.", path, vnum, t[4], CURRENT_BOARD_VER)  # fmt: skip
        return None
    return t


def _memory_line(board: board_info, line: str, slot_of: Callable[[board_msg], int]) -> None:
    """ "S<slot> <reader> <timestamp>": a read record. Kept only if it still matches a loaded message, so messages
    must be loaded first. Records are dropped silently: deleted messages are normal."""
    s = scanf(line[1:], "%d %127s %d")
    if s.read != 3:
        return
    slot, reader, timestamp = s
    if slot < 0 or slot >= BOARD_MEMORY_SLOTS:
        return
    if any(msg.timestamp == timestamp and slot_of(msg) == slot for msg in board.messages):
        board.memory.setdefault(slot, []).insert(0, board_memory(name=reader, timestamp=timestamp))


def _message(reader: TextReader, board: board_info) -> bool:
    """After a "#<n>" line: poster, timestamp, subject, then the text up to '~'. The poster and the timestamp are
    read as fscanf("%s\\n") and fscanf("%ld\\n") read them, so the whitespace after each goes too (quirk: the subject
    loses the spaces it starts with, and blank lines before it)."""
    rest = reader.text[reader.position :]
    s = scanf(rest, "%127s %lld")
    read = s.read == 2
    after = s.rest.lstrip(_SPACES) if read else s.rest
    reader.bytes(len(rest[: len(rest) - len(after)].encode("utf-8", "surrogateescape")))
    if not read:
        mud_log("Parse error in message for board [vnum: {:d}].  Skipping.", board.vnum)
        return False
    subject = reader.line() or ""
    data = reader.tilde_string(f"board {board.vnum.value}'s message")
    board.messages.append(board_msg(name=s[0], timestamp=s[1], subject=subject, data=data))
    return True


def read_body(reader: TextReader, board: board_info, count: int, slot_of: Callable[[board_msg], int]) -> None:
    """The messages and read records after the head, into board (slot_of gives a message's memory slot); load_error
    if a message is broken."""
    for line in reader.lines():
        if line.startswith("S"):
            _memory_line(board, line, slot_of)
        elif line.startswith("#"):
            _message(reader, board)
    if len(board.messages) != count:
        mud_log("Board [vnum: {:d}] message count ({:d}) not equal to actual message count ({:d}). Correcting.",
                board.vnum, count, len(board.messages))  # fmt: skip


def dumps(board: board_info, saved: Iterable[board_msg]) -> str:
    """The board's file, with the messages saved (those finished)."""
    messages = list(saved)
    out = [
        f"Board File\n{board.read_lvl:d} {board.write_lvl:d} {board.remove_lvl:d} {len(messages):d} "
        f"{CURRENT_BOARD_VER:d}\n"
    ]
    out += [f"#{i:d}\n{m.name}\n{m.timestamp:d}\n{m.subject}\n{m.data}~\n" for i, m in enumerate(messages, 1)]
    out += [f"S{slot:d} {mem.name} {mem.timestamp:d}\n" for slot in sorted(board.memory) for mem in board.memory[slot]]
    return "".join(out)

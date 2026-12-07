"""Reading what a session's client sends, and queueing the lines typed (PYTHON_PORT.md §8.17), as
libs/dbat/src/net/input.cpp. What comes is kept a character for each byte (as Latin-1 reads it), so the C++'s byte
limits hold; a typed line keeps only printable ASCII."""

from __future__ import annotations

from enum import Enum, auto

from dbat.consts import MAX_INPUT_LENGTH, MAX_QUEUED_INPUT, MAX_RAW_INPUT_LENGTH, AdminLevel, LogLevel
from dbat.net.output import send_now
from dbat.net.platform import io_status
from dbat.util.args import skip_spaces
from dbat.util.log import mud_log, mudlog
lazy from dbat.net.session import GameSession

__all__ = ["ReadResult", "read_input", "receive", "substitute", "take_lines"]

NEWLINES = "\r\n"


class ReadResult(Enum):
    LINES = auto()  # whole lines came, and were queued
    WAITING = auto()  # nothing whole yet
    LOST = auto()  # the session is to be closed: its client is gone, or it flooded


def _find_newline(raw: str, start: int) -> int | None:
    """Where the next newline in raw is, from start on, if there is one."""
    for i in range(start, len(raw)):
        if raw[i] in NEWLINES:
            return i
    return None


def receive(t: GameSession) -> ReadResult:
    """Reads what has come for t's transport onto its raw input, until a newline comes: LINES (one has), WAITING, or
    LOST. Returns after the first read with nothing in it, so a client that sends no newline never holds the game up.
    (A driver whose own reader puts what comes on the raw input, an asyncio one, has the session take_lines()
    instead.)"""
    while True:
        room = MAX_RAW_INPUT_LENGTH - 1 - len(t.raw_input)
        if room == 0:
            mud_log("WARNING: process_input: about to close connection: input overflow")
            return ReadResult.LOST
        start = len(t.raw_input)
        got = t.transport.receive(room)
        if got.status == io_status.would_block:
            return ReadResult.WAITING
        if got.status != io_status.done:
            return ReadResult.LOST
        t.raw_input += got.data.decode("latin-1")
        if _find_newline(t.raw_input, start) is not None:  # only what just came is searched
            return ReadResult.LINES


def clean_line(raw: str) -> tuple[str, bool]:
    """The line in raw: backspace and DEL rub out, only printable ASCII is kept, and each $ is doubled, all within
    MAX_INPUT_LENGTH - 1 (a NUL byte, like any other unprintable one, is dropped); and whether it was cut, something
    printable left over ("Line too long")."""
    text: list[str] = []
    room = MAX_INPUT_LENGTH - 1
    i = 0
    while room > 1 and i < len(raw):  # (more than 1: room for a $ doubled)
        c = raw[i]
        if c in ("\b", "\x7f"):
            if text:
                room += len(text.pop())  # rubbing out a $ takes its double too
        elif " " <= c <= "~":
            text.append("$$" if c == "$" else c)
            room -= 2 if c == "$" else 1
        i += 1
    return "".join(text), any(" " <= c <= "~" for c in raw[i:])


def substitute(orig: str, typed: str) -> str | None:
    """'^old^new', the csh-esque syntax: orig with old changed to new, within an input line's length; None if typed has
    no second '^' or orig has no old."""
    second = typed.find("^", 1)
    if second == -1:
        return None
    old = typed[1:second]
    at = orig.find(old)
    if at == -1:
        return None
    room = MAX_INPUT_LENGTH - 1
    changed = orig[:at]
    changed += typed[second + 1 :][: room - len(changed)]
    if at + len(old) < len(orig):
        changed += orig[at + len(old) :][: room - len(changed)]
    return changed


def _take_line(t: GameSession, line: str, cut: bool) -> bool:
    """What a typed line does before it is queued: '!' repeats the last command, '!text' the latest that starts with
    text, '^old^new' the last with old changed to new, and '--' cancels what is queued. False if the session is to be
    closed."""
    if cut and send_now(t.transport, f"Line too long.  Truncated to:\r\n{line}\r\n") is None:
        return False
    if t.snoop_by is not None:
        t.snoop_by.send("% {}\r\n", line)
    queue = True
    if line == "!":
        line = t.history.last
    elif line.startswith("!"):
        found = t.history.recall(skip_spaces(line[1:]))
        if found is not None:
            line = found
            t.send("{}\r\n", line)
    elif line.startswith("^"):
        changed = substitute(t.history.last, line)
        if changed is None:
            t.send("Invalid substitution.\r\n")
            queue = False
        else:
            line = t.history.last = changed
    else:
        t.history.record(line)
    if line == "--":  # (Jamdog, 9th May 2007)
        t.send("All queued commands cancelled.\r\n")
        t.commands.clear()  # only the commands: what's to be sent stays
        queue = False
    if not queue:
        return True
    # commands run at most one a pulse; a client sending far faster is flooding
    if t.commands.typed >= MAX_QUEUED_INPUT:
        send_now(t.transport, "\r\nToo many commands waiting to run; disconnecting.\r\n")
        text = "Input flood from [{}]: more than {:d} commands queued; disconnecting."
        mudlog(t.world, LogLevel.COMPLETE, AdminLevel.GOD, True, text, t.host, MAX_QUEUED_INPUT)
        return False
    t.commands.put(line, False)
    return True


def take_lines(t: GameSession) -> ReadResult:
    """Queues each whole line in t's raw input (what is left over holds no newline: it waits for the next): LINES, or
    LOST if the session is to be closed (it flooded, or telling it a line was cut failed)."""
    raw = t.raw_input
    begin = 0
    end = _find_newline(raw, begin)
    while end is not None:
        line, cut = clean_line(raw[begin:end])
        if not _take_line(t, line, cut):
            return ReadResult.LOST
        begin = end  # past this line's newlines: \r\n, \n\r, or blank lines, which are skipped
        while begin < len(raw) and raw[begin] in NEWLINES:
            begin += 1
        end = _find_newline(raw, begin)
    t.raw_input = raw[begin:]  # the rest waits for its newline
    return ReadResult.LINES


def read_input(t: GameSession) -> ReadResult:
    """Reads what t's client has sent, and queues each whole line in it. What follows the last newline waits for the
    next."""
    got = receive(t)
    if got is not ReadResult.LINES:
        return got
    return take_lines(t)

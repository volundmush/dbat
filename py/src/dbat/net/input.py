"""Reading what a session's client sends, and queueing the lines typed (PYTHON_PORT.md §8.17), as
libs/dbat/src/net/input.cpp. What comes is kept a character for each byte (as Latin-1 reads it), so the C++'s byte
limits hold; a typed line keeps only printable ASCII."""

from __future__ import annotations

from enum import Enum, auto

from dbat.consts import MAX_INPUT_LENGTH, MAX_QUEUED_INPUT, MAX_RAW_INPUT_LENGTH, AdminLevel, LogLevel
from dbat.net.output import write_to_descriptor
from dbat.net.platform import io_status
from dbat.util.args import skip_spaces
from dbat.util.log import mud_log, mudlog
lazy from dbat.net.session import GameSession

__all__ = ["ReadResult", "read_input", "substitute"]

NEWLINES = "\r\n"


class ReadResult(Enum):
    LINES = auto()  # whole lines came, and were queued
    WAITING = auto()  # nothing whole yet
    LOST = auto()  # the session is to be closed: its client is gone, or it flooded


def _find_newline(raw: str, start: int) -> int | None:
    """Where the next newline in raw is, from start on; none if there is none before a NUL byte (quirk: the C string
    the input was ended there)."""
    for i in range(start, len(raw)):
        if raw[i] == "\0":
            return None
        if raw[i] in NEWLINES:
            return i
    return None


def _read_available(t: GameSession) -> int | ReadResult:
    """Reads what has come for t onto its raw input, until there's a newline: where the first is, or WAITING, or LOST.
    Returns after the first read with nothing in it, so a client that sends no newline never holds the game up."""
    # quirk: what is kept of an unfinished line ends at a NUL byte in it, as the C string it was
    nul = t.raw_input.find("\0")
    if nul != -1:
        t.raw_input = t.raw_input[:nul]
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
        found = _find_newline(t.raw_input, start)  # only what just came is searched
        if found is not None:
            return found


def clean_line(raw: str) -> tuple[str, bool]:
    """The line in raw: backspace and DEL rub out, only printable ASCII is kept, and each $ is doubled, all within
    MAX_INPUT_LENGTH - 1; and whether it was cut ("Line too long")."""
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
    # quirk: only a $ doubled into the last of the room counts as too long; any other long line is just cut
    return "".join(text), room == 0 and i < len(raw)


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
    if cut and write_to_descriptor(t.transport, f"Line too long.  Truncated to:\r\n{line}\r\n") < 0:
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
        write_to_descriptor(t.transport, "\r\nToo many commands waiting to run; disconnecting.\r\n")
        text = "Input flood from [{}]: more than {:d} commands queued; disconnecting."
        mudlog(t.world, LogLevel.COMPLETE, AdminLevel.GOD, True, text, t.host, MAX_QUEUED_INPUT)
        return False
    t.commands.put(line, False)
    return True


def read_input(t: GameSession) -> ReadResult:
    """Reads what t's client has sent, and queues each whole line in it. What follows the last newline waits for the
    next."""
    found = _read_available(t)
    if isinstance(found, ReadResult):
        return found
    raw = t.raw_input
    begin = 0
    end: int | None = found
    while end is not None:
        line, cut = clean_line(raw[begin:end])
        if not _take_line(t, line, cut):
            return ReadResult.LOST
        begin = end  # past this line's newlines: \r\n, \n\r, or blank lines, which are skipped
        while begin < len(raw) and raw[begin] in NEWLINES:
            begin += 1
        end = _find_newline(raw, begin)
    # the rest waits for its newline (quirk: up to any NUL byte in it)
    nul = raw.find("\0", begin)
    t.raw_input = raw[begin:] if nul == -1 else raw[begin:nul]
    return ReadResult.LINES

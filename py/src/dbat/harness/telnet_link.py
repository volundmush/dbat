"""A telnet client's link, from when the game had a telnet port of its own (PYTHON_PORT.md §8.23, §8.26): the references
are what it sends. The game's text has its colour codes made ANSI, or taken out, as it is queued; the prompt is put
after it as it is sent; and the bytes that come are cut into lines. It is over a Transport, which may take only part of
what it's given: the rest goes first next time.

Buffer sizes count characters (PYTHON_PORT.md §0, "Characters, not bytes"); a socket takes the text as UTF-8, and what
it took is counted back in characters. What comes is kept a character for each byte (as Latin-1 reads it), so the C++'s
byte limits hold."""

from __future__ import annotations

from dataclasses import dataclass, field

from dbat.consts import LARGE_BUFSIZE, MAX_RAW_INPUT_LENGTH, MAX_SOCK_BUF, SMALL_BUFSIZE, ConnectionState, PrefFlag
from dbat.entities.flags import has_flag
from dbat.harness.transport import NO_TRANSPORT, IoStatus, Transport, report_error
from dbat.net.colour import CLEAR_SCREEN, Colourized, colourize
from dbat.net.input import clean_line, take_line
from dbat.net.link import FlushResult, LeaveReason, ReadResult, colours_of, copy_to_snooper
from dbat.net.prompt import make_prompt
from dbat.util.encoding import encode
from dbat.util.log import mud_log
lazy from dbat.net.session import GameSession
lazy from dbat.structs import GameWorld

__all__ = ["OVERFLOW", "OutputBuffer", "TelnetLink", "send_now"]

NEWLINES = "\r\n"


OVERFLOW = "**OVERFLOW**\r\n"


@dataclass(slots=True, eq=False)
class OutputBuffer:
    """What a session is yet to be sent. It holds SMALL_BUFSIZE - 1 characters until a text doesn't fit, then
    LARGE_BUFSIZE - 1 (large); when that's full, it is in the overflow state and takes nothing more. The world counts
    the switches to a large buffer, the overflows, and the most large buffers in use at once (who's stats).

    text is as the client gets it; said is what the game said since the last flush, its colour codes left in, for a
    snooper's copy."""

    text: str = ""
    said: list[str] = field(default_factory=lambda: [])
    large: bool = False

    def room(self) -> int:
        """How many more characters it holds."""
        return (LARGE_BUFSIZE if self.large else SMALL_BUFSIZE) - 1 - len(self.text)

    def write(self, g: GameWorld, text: str, wanted: int) -> bool:
        """Adds text, which would have been wanted characters long had all of it been kept (its colour codes worked
        out); True if what didn't fit was cut off."""
        if wanted >= LARGE_BUFSIZE:  # too long for any buffer: it ends with the overflow notice
            text = text[: min(len(text), LARGE_BUFSIZE - 1 - len(OVERFLOW))] + OVERFLOW
        cut = len(text) + len(self.text) + 1 > LARGE_BUFSIZE
        if cut:  # as much as a large buffer has room for, which leaves it in the overflow state
            text = text[: LARGE_BUFSIZE - len(self.text) - 1]
            g.buf_overflows += 1
        # a text that only just fits goes in a large buffer instead (unless this is one: then it fills it)
        if not (self.room() > len(text) or (self.large and self.room() == len(text))):
            g.buf_switches += 1
            self.large = True
            # each connection keeps the large buffer it got from the C++'s pool, so this counts those in use
            g.buf_large_in_use += 1
            g.buf_largecount = max(g.buf_largecount, g.buf_large_in_use)
        self.text += text
        return cut

    def reset(self, g: GameWorld) -> None:
        """Back to an empty small buffer (a large one goes back to the pool)."""
        if self.large:
            g.buf_large_in_use -= 1
        self.large = False
        self.text = ""
        self.said.clear()


def _find_newline(raw: str, start: int) -> int | None:
    """Where the next newline in raw is, from start on, if there is one."""
    for i in range(start, len(raw)):
        if raw[i] in NEWLINES:
            return i
    return None


def _colourized(t: GameSession, text: str, maxlen: int) -> Colourized:
    """text as t's client is to have it: in colour if its character wants that, with the colours they chose."""
    wanted, choices = colours_of(t)
    return colourize(t.world, text, wanted, choices, maxlen)


def _chars_in(text: str, sent: int) -> int:
    """How many of text's characters the first sent bytes of its UTF-8 are (a character cut short counts as sent)."""
    total = 0
    for n, c in enumerate(text):
        if total >= sent:
            return n
        total += len(encode(c))
    return len(text)


def send_now(transport: Transport, text: str) -> int | None:
    """Sends text straight to the transport, past the output, until all of it is sent or the transport is full: how
    many characters it took, or None if the client is gone (the session is to be closed)."""
    data = encode(text)
    total = 0
    while total < len(data):
        sent = transport.send(data[total:])
        if sent.status == IoStatus.would_block:  # the system's buffer is full
            break
        if sent.status != IoStatus.done:
            report_error("SYSERR: Write to socket")
            return None
        total += sent.bytes
    return _chars_in(text, total)


@dataclass(slots=True, eq=False)
class TelnetLink:
    transport: Transport = field(default=NO_TRANSPORT)
    output: OutputBuffer = field(default_factory=lambda: OutputBuffer())
    raw_input: str = ""  # what has come of a line not yet ended

    @property
    def handle(self) -> int | None:
        return self.transport.handle

    @property
    def pending(self) -> bool:
        return bool(self.output.text)

    # ---- what's said ----

    def send(self, t: GameSession, text: str) -> int:
        if self.output.room() == 0:
            return 0
        self.output.said.append(text)
        # as much as a whole output buffer holds, so one long text, help or a list, is never cut short here
        kept = text[: LARGE_BUFSIZE - 1]
        if t.character is None:
            return self._queue(t, kept, len(text))
        coloured = _colourized(t, kept, LARGE_BUFSIZE)
        return self._queue(t, coloured.text, coloured.wanted)

    def _queue(self, t: GameSession, text: str, wanted: int) -> int:
        """Queues text as it is to be sent: the room left."""
        if self.output.write(t.world, text, wanted) and t.character is not None:
            t.character.overf = True
        return self.output.room()

    def clear_screen(self, t: GameSession) -> None:
        """(A snooper's screen stays as it is.)"""
        if self.output.room() != 0:
            self._queue(t, CLEAR_SCREEN, len(CLEAR_SCREEN))

    def send_now(self, t: GameSession, text: str) -> bool:
        return send_now(self.transport, _colourized(t, text, LARGE_BUFSIZE).text) is not None

    def _packet(self, t: GameSession) -> str:
        """What's queued, the overflow notice if it overflowed, a blank line for a player who isn't in compact mode,
        and the prompt; after a \\r\\n, sent only if it interrupts the last prompt. (GARBAGE_SPACE in MAX_SOCK_BUF
        leaves room for what goes around the output.) The output had its colours worked out as it was queued, and only
        the prompt's are here: an "@" left in the output is one that was said."""
        packet = "\r\n" + self.output.text
        if self.output.room() == 0:
            packet += OVERFLOW
        ch = t.character
        playing = t.state == ConnectionState.PLAYING
        if playing and ch is not None and not ch.is_npc() and not has_flag(ch, PrefFlag.COMPACT):
            packet += "\r\n"
        prompt = make_prompt(t)
        return packet + (_colourized(t, prompt, MAX_SOCK_BUF - len(packet)).text if playing else prompt)

    def flush(self, t: GameSession) -> FlushResult:
        """As much as the transport takes is sent; what it doesn't take goes first next time. A snooper is sent a copy
        of what the game said, in their own colours."""
        packet = self._packet(t)
        unprompted = packet[2:]
        if t.has_prompt:  # it interrupts the last prompt
            t.has_prompt = False
            sent = send_now(self.transport, packet)
            if sent is not None:  # the "\r\n" isn't output (all or part of it sent, none of the output was)
                sent = max(0, sent - 2)
        else:
            sent = send_now(self.transport, unprompted)
        if sent is None:
            t.close()
            return FlushResult.LOST
        if sent == 0:
            return FlushResult.FULL

        output = self.output
        if output.said:
            copy_to_snooper(t, "".join(output.said))
            output.said.clear()  # (what's still to be sent has been copied)
        if sent >= len(output.text):  # all the output was sent
            output.reset(t.world)
            # what's left of the overflow notice or prompt goes first next time (it fits: the prompt is never near the
            # small buffer's size)
            if sent < len(unprompted):
                output.text = unprompted[sent:]
        else:
            output.text = output.text[sent:]
        return FlushResult.SENT

    def send_rest(self, t: GameSession) -> None:
        if self.output.text:
            send_now(self.transport, self.output.text)

    # ---- what's typed ----

    def _receive(self) -> ReadResult:
        """Reads what has come onto the raw input, until a newline comes: LINES (one has), WAITING, or LOST. Returns
        after the first read with nothing in it, so a client that sends no newline never holds the game up."""
        while True:
            room = MAX_RAW_INPUT_LENGTH - 1 - len(self.raw_input)
            if room == 0:
                mud_log("WARNING: process_input: about to close connection: input overflow")
                return ReadResult.LOST
            start = len(self.raw_input)
            got = self.transport.receive(room)
            if got.status == IoStatus.would_block:
                return ReadResult.WAITING
            if got.status != IoStatus.done:
                return ReadResult.LOST
            self.raw_input += got.data.decode("latin-1")
            if _find_newline(self.raw_input, start) is not None:  # only what just came is searched
                return ReadResult.LINES

    def _take_lines(self, t: GameSession) -> ReadResult:
        """Queues each whole line in the raw input (what is left over holds no newline: it waits for the next): LINES,
        or LOST if the session is to be closed (it flooded, or telling it a line was cut failed)."""
        raw = self.raw_input
        while (end := _find_newline(raw, 0)) is not None:
            line, cut = clean_line(raw[:end])
            if not take_line(t, line, cut):
                return ReadResult.LOST
            raw = raw[end:].lstrip(NEWLINES)  # \r\n, \n\r, or blank lines, which are skipped
        self.raw_input = raw  # the rest waits for its newline
        return ReadResult.LINES

    def read(self, t: GameSession) -> ReadResult:
        got = self._receive()
        return self._take_lines(t) if got is ReadResult.LINES else got

    # ---- its end ----

    def refuse(self, why: str) -> None:
        if why:
            send_now(self.transport, why)
        self.transport.close()

    def close(self, t: GameSession, reason: LeaveReason) -> None:
        self.transport.close()
        self.transport = NO_TRANSPORT
        self.output.reset(t.world)

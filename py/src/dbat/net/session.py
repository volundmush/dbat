"""A game session (PYTHON_PORT.md §8.17): one player's connection to the game, whatever carries it (its transport),
with what it's doing (its state), what it has typed and not yet run, what it is yet to be sent, and the account and
character it is logged in as. (It was the C++'s descriptor_data.)"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

from dbat.consts import HISTORY_SIZE, LARGE_BUFSIZE, MAX_INPUT_LENGTH, SMALL_BUFSIZE, ConnectionState
from dbat.net.accounts import Account
from dbat.net.transport import NO_TRANSPORT, Transport
lazy from dbat.entities import Character
lazy from dbat.net.input import ReadResult
lazy from dbat.net.output import FlushResult
lazy from dbat.net.platform import Readiness
lazy from dbat.olc.obj_edit import EquipmentOrder
lazy from dbat.olc.text_editor import TextEditor
lazy from dbat.structs import GameWorld

__all__ = ["OVERFLOW", "ChargenDraft", "CommandQueue", "GameSession", "History", "OutputBuffer", "QueuedLine"]


@dataclass(slots=True, eq=False)
class ChargenDraft:
    """What character creation has chosen so far that isn't on the character yet (dbat/chargen_draft.hpp)."""

    size: int = -1
    answers: list[int] = field(default_factory=lambda: [0] * 9)
    age: int = -1
    alignment: int = 0
    forget: bool = False


@dataclass(slots=True, eq=False)
class QueuedLine:
    """A line waiting to be run: typed, or put there by an alias."""

    text: str = ""
    aliased: bool = False


@dataclass(slots=True, eq=False)
class CommandQueue:
    """The lines a session has typed (or its aliases have queued) and not yet run, one a pulse; typed counts those
    typed, for the flood check."""

    lines: deque[QueuedLine] = field(default_factory=lambda: deque[QueuedLine]())
    typed: int = 0

    def put(self, text: str, aliased: bool) -> None:
        self.lines.append(QueuedLine(text, aliased))
        if not aliased:
            self.typed += 1

    def get(self) -> QueuedLine | None:
        """The next line, or None; no longer than an input line."""
        if not self.lines:
            return None
        line = self.lines.popleft()
        if not line.aliased:
            self.typed -= 1
        if len(line.text) > MAX_INPUT_LENGTH - 1:  # lines are queued at most this long
            line.text = line.text[: MAX_INPUT_LENGTH - 1]
        return line

    def push_front(self, other: CommandQueue) -> None:
        """Puts other's lines before this one's, in their order (a complex alias's expansion)."""
        self.lines.extendleft(reversed(other.lines))
        self.typed += other.typed

    def clear(self) -> None:
        """Throws away what's waiting (the "--" command, and closing)."""
        self.lines.clear()
        self.typed = 0


@dataclass(slots=True, eq=False)
class History:
    """What was typed: the last line ("!" repeats it), and the last HISTORY_SIZE in a ring, pos the next to replace
    ("!text" looks back through them)."""

    last: str = ""
    lines: list[str] = field(default_factory=lambda: [""] * HISTORY_SIZE)
    pos: int = 0

    def record(self, line: str) -> None:
        """A line typed: the last, and in the ring in place of the oldest."""
        self.last = line
        self.lines[self.pos] = line
        self.pos = (self.pos + 1) % HISTORY_SIZE

    def recall(self, prefix: str) -> str | None:
        """The latest line in the ring that prefix abbreviates (it becomes the last), or None, looking back from the
        newest to the oldest."""
        from dbat.util.stringutils import is_abbrev

        for back in range(1, HISTORY_SIZE + 1):
            line = self.lines[(self.pos - back) % HISTORY_SIZE]
            if line and is_abbrev(prefix, line):
                self.last = line
                return line
        return None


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


@dataclass(slots=True, eq=False)
class GameSession:
    """A player's session, with its world (the first field, with no default, as an entity has), so a session's
    functions take no GameWorld beside it."""

    world: GameWorld = field(repr=False)
    transport: Transport = field(default=NO_TRANSPORT)
    host: str = ""
    bad_passwords: int = 0  # wrong passwords typed at the account's prompt
    idle_ticks: int = 0  # ticks idle in a menu or at a password, for the time-outs
    state: ConnectionState = ConnectionState.PLAYING  # what it is doing: playing, a menu, an editor...
    number: int = 0  # from 1 to 999, for who and the logs
    login_time: int = 0
    text_editor: TextEditor | None = None  # while a text is being written
    draft: str = ""  # the letter being written
    has_prompt: bool = False
    ready: Readiness | None = None  # what the server's poll found of the transport
    raw_input: str = ""  # what has come of a line not yet ended
    history: History = field(default_factory=lambda: History())
    output: OutputBuffer = field(default_factory=lambda: OutputBuffer())
    commands: CommandQueue = field(default_factory=lambda: CommandQueue())
    character: Character | None = None
    original: Character | None = None  # an immortal's own body, while switched into another
    snooping: GameSession | None = None
    snoop_by: GameSession | None = None
    olc: object | None = None  # the olc.editor.Editor in use
    account: Account = field(default_factory=lambda: Account())
    loading: str = ""  # the character being loaded from the account menu's slot
    new_slot: int = 0  # the account slot (1-5) a new character is being made in, or 0
    chargen: ChargenDraft = field(default_factory=lambda: ChargenDraft())
    news_title: str = ""  # tedit's heading for the news entry being written
    order: EquipmentOrder | None = None  # an order at the equipment menus (CON_POBJ)
    title: str = ""

    def send(self, text: str) -> int:
        """Queues the text to be sent, its colour codes worked out for the character: the room left in the output
        (nothing is queued once it overflowed)."""
        from dbat.net.output import colour_for

        if self.output.room() == 0:
            return 0
        self.output.said.append(text)
        text, wanted = colour_for(self, text)
        return self._queue(text, wanted)

    def _queue(self, text: str, wanted: int) -> int:
        """Queues text as it is to be sent: the room left in the output."""
        if self.output.write(self.world, text, wanted) and self.character is not None:
            self.character.overf = True
        return self.output.room()

    def clear_screen(self) -> None:
        """Clears the client's screen, in turn with what's queued. (A snooper's stays as it is.)"""
        from dbat.net.colour import CLEAR_SCREEN

        if self.output.room() != 0:
            self._queue(CLEAR_SCREEN, len(CLEAR_SCREEN))

    def send_now(self, text: str) -> bool:
        """Sends text past what's queued, its colour codes worked out: False if the client is gone."""
        from dbat.net.output import send_coloured_now

        return send_coloured_now(self, text)

    def flush(self) -> FlushResult:
        """Sends what's queued, with the prompt; closes the session if its client is gone (net/output.py)."""
        from dbat.net.output import flush_output

        return flush_output(self)

    def read(self) -> ReadResult:
        """Reads what the client has sent, and queues each whole line typed (net/input.py)."""
        from dbat.net.input import read_input

        return read_input(self)

    def take_lines(self) -> ReadResult:
        """Queues each whole line typed in what has come in (raw_input), for a driver whose own reader put it there."""
        from dbat.net.input import take_lines

        return take_lines(self)

    def enter(self, state: ConnectionState) -> None:
        """Into a state, and its menu's prompt shown, if it has one."""
        from dbat.net.menus import find_menu

        self.state = state
        found = find_menu(state)
        if found is not None and found.prompt is not None:
            found.prompt(self)

    def close(self) -> None:
        """Closes the session: its transport, its queues, and its character's link (net/connection.py)."""
        from dbat.net.connection import close_session

        close_session(self)

    def parse(self, line: str) -> None:
        """Runs a line typed while not playing, by the menu of the state it's in (net/login.py)."""
        from dbat.net.login import parse_line

        parse_line(self, line)

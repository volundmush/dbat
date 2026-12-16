"""A game session (PYTHON_PORT.md §8.17): one player's connection to the game, whatever carries it (its link, §8.23),
with what it's doing (its state), what it has typed and not yet run, and the account and character it is logged in as.
(It was the C++'s descriptor_data.)"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field

from dbat.consts import HISTORY_SIZE, MAX_INPUT_LENGTH, ConnectionState
from dbat.net.accounts import Account
from dbat.net.link import FlushResult, LeaveReason, Link, ReadResult
from dbat.net.telnet_link import TelnetLink
lazy from dbat.entities import Character
lazy from dbat.net.resume import Resumable
lazy from dbat.olc.obj_edit import EquipmentOrder
lazy from dbat.olc.text_editor import TextEditor
lazy from dbat.structs import GameWorld

__all__ = ["ChargenDraft", "CommandQueue", "GameSession", "History", "QueuedLine"]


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


@dataclass(slots=True, eq=False)
class GameSession:
    """A player's session, with its world (the first field, with no default, as an entity has), so a session's
    functions take no GameWorld beside it."""

    world: GameWorld = field(repr=False)
    link: Link = field(default_factory=lambda: TelnetLink())  # (one with no socket, in the harness)
    host: str = ""
    bad_passwords: int = 0  # wrong passwords typed at the account's prompt
    idle_ticks: int = 0  # ticks idle in a menu or at a password, for the time-outs
    state: ConnectionState = ConnectionState.PLAYING  # what it is doing: playing, a menu, an editor...
    number: int = 0  # from 1 to 999, for who and the logs
    login_time: int = 0
    text_editor: TextEditor | None = None  # while a text is being written
    draft: str = ""  # the letter being written
    has_prompt: bool = False
    history: History = field(default_factory=lambda: History())
    busy: bool = False  # waiting for work of its own (wait_for()): it runs nothing it has typed until that's done
    new_account: bool = False  # the account it is at the menus for hasn't been made yet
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
    resumable: Resumable | None = None  # what takes it up again if its connection is lost (net/resume.py)

    def send(self, text: str) -> int:
        """Queues the game's text to be sent, with its colour codes: the room left in the output (nothing is queued
        once it overflowed)."""
        return self.link.send(self, text)

    def clear_screen(self) -> None:
        """Clears the client's screen, in turn with what's queued."""
        self.link.clear_screen(self)

    def send_now(self, text: str) -> bool:
        """Sends text past what's queued: False if the client is gone."""
        return self.link.send_now(self, text)

    def flush(self) -> FlushResult:
        """Sends what's queued, with the prompt; closes the session if its client is gone."""
        return self.link.flush(self)

    def read(self) -> ReadResult:
        """Reads what the client has sent, and queues each whole line typed."""
        return self.link.read(self)

    def enter(self, state: ConnectionState) -> None:
        """Into a state, and its menu's prompt shown, if it has one."""
        from dbat.net.menus import find_menu

        self.state = state
        found = find_menu(state)
        if found is not None and found.prompt is not None:
            found.prompt(self)

    def wait_for[T](self, work: Callable[[], T], done: Callable[[T], None]) -> None:
        """Has work, which is slow, done off the tick, and then done with its result, unless by then the session is
        closed or leaving. Until then it runs no more lines. If work fails, the session is closed."""
        state = self.state

        def still_here() -> bool:
            self.busy = False
            return self.world.descriptors.find(self.number) is self and self.state == state

        def finished(result: T) -> None:
            if still_here():
                done(result)

        def failed() -> None:
            if still_here():
                self.send("Something went wrong. Please try again later.\r\n")
                self.state = ConnectionState.CLOSE

        self.busy = True
        self.world.jobs.run(work, finished, failed)

    def save_account(self) -> None:
        """Keeps what the game has changed of its account."""
        self.world.accounts.save(self.account)

    def close(self, reason: LeaveReason = "quit") -> None:
        """Closes the session: its link, its queues, and its character's place (net/connection.py)."""
        from dbat.net.connection import close_session

        close_session(self, reason)

    def parse(self, line: str) -> None:
        """Runs a line typed while not playing, by the menu of the state it's in (net/login.py)."""
        from dbat.net.login import parse_line

        parse_line(self, line)

"""The link of a client that speaks dbat.v1 (net/protocol.py, PYTHON_PORT.md §8.23): the game's text goes with its
colour codes in it, for the client to show as it likes, and what the prompt, the colour preference and the next line
are is said in messages of their own, when they change.

It has no socket. What serves it (S4's WebSocket) hands it each message as it comes (receive(), hang_up()), and sends
what the outbox has (drain(), when on_outbox says so). The game's side is the pass's, as telnet's is: read() and
flush().

The client opens with hello. Nothing is sent before that, so the greeting waits for the welcome. A hello with a play
ticket (net/tickets.py) has no greeting: it is in the game, or at its account's menu, or refused."""

from __future__ import annotations

from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum, auto

from dbat.consts import LARGE_BUFSIZE, MAX_QUEUED_INPUT, AdminLevel, ConnectionState, LogLevel, PrefFlag
from dbat.entities.flags import has_flag
from dbat.net.colour import resolve_choices
from dbat.net.input import clean_line, take_line, typing_password
from dbat.net.link import FlushResult, LeaveReason, ReadResult, colours_of, copy_to_snooper
from dbat.net.prompt import make_prompt
from dbat.net.protocol import (
    Bye,
    ByeData,
    Clear,
    ClientInfo,
    ClientInfoData,
    Command,
    Display,
    DisplayData,
    Error,
    ErrorCode,
    ErrorData,
    Hello,
    HelloData,
    Input,
    InputData,
    Prompt,
    ProtocolError,
    ServerMessage,
    Text,
    Welcome,
    WelcomeData,
    decode_client,
)
from dbat.util.asserts import nn
from dbat.util.log import mudlog
lazy from dbat.net.account_service import Refused
lazy from dbat.net.login import enter_by_ticket
lazy from dbat.net.session import GameSession

__all__ = ["MAX_INBOX", "MAX_OUTBOX", "MessageLink"]

OVERFLOW = "**OVERFLOW**\n"
MAX_INBOX = 2 * MAX_QUEUED_INPUT  # the messages a client may send between two passes: more is a flood
MAX_OUTBOX = 1024  # the messages a client may leave untaken: more, and it's too slow to keep

_LEAVING = (ConnectionState.CLOSE, ConnectionState.DISCONNECT)


class _Mark(Enum):
    """What's queued among the text, to go in its turn"""

    CLEAR = auto()
    COLOUR = auto()  # text from here on is in colour
    PLAIN = auto()  # ... or isn't


def _input_for(t: GameSession) -> InputData:
    """What the next line t types is for."""
    if t.text_editor is not None:
        return InputData(mode="editor")
    if t.state == ConnectionState.PLAYING:
        return InputData(mode="command")
    return InputData(mode="menu", secret=typing_password(t))


def _compact(t: GameSession) -> bool:
    """Whether t's prompt goes right after the text: for all but a player in the game who isn't in compact mode (as
    net/telnet_link.py has it)."""
    ch = t.character
    playing = t.state == ConnectionState.PLAYING and ch is not None and not ch.is_npc()
    return not playing or has_flag(nn(ch), PrefFlag.COMPACT)


@dataclass(slots=True, eq=False)
class MessageLink:
    # what its hello and client.info said of the client
    client: str = ""
    version: str = ""
    width: int | None = None
    height: int | None = None
    ttype: str = ""
    mtts: int | None = None
    every_prompt: bool = False  # it wants the prompt after each flush, changed or not
    opened: bool = False  # it has said hello, and been welcomed
    on_outbox: Callable[[], None] | None = None  # told when there is something to drain
    closed: bool = False  # its bye is in the outbox: nothing comes after
    _last_id: int = 0  # the number of the last message put in the outbox
    _outbox: deque[ServerMessage] = field(default_factory=lambda: deque[ServerMessage]())
    _inbox: deque[str | bytes] = field(default_factory=lambda: deque[str | bytes]())
    _hung_up: bool = False
    _leaving: LeaveReason | None = None  # why it's to be closed, if it's for what the client did
    _queued: list[str | _Mark] = field(default_factory=lambda: [])  # since the last flush
    _size: int = 0  # the characters queued
    # what the client was last told
    _colour: bool | None = None
    _compact: bool = True
    _input: InputData | None = None
    _prompt: str = ""

    @property
    def handle(self) -> int | None:
        return None

    @property
    def pending(self) -> bool:
        """(Or too much waiting for the client, which a flush closes it for.)"""
        return (self.opened and bool(self._queued)) or len(self._outbox) >= MAX_OUTBOX

    # ---- for what serves it ----

    def receive(self, data: str | bytes) -> None:
        """A message has come: it waits for the pass."""
        if len(self._inbox) >= MAX_INBOX:
            self._leaving = "flood"
        elif not self.closed:
            self._inbox.append(data)

    def hang_up(self) -> None:
        """The client is gone: the session closes once what it sent is read."""
        self._hung_up = True

    def drain(self) -> list[ServerMessage]:
        """Takes the messages to be sent, in order."""
        taken = list(self._outbox)
        self._outbox.clear()
        return taken

    # ---- what's said ----

    def _put(self, message: ServerMessage) -> None:
        self._outbox.append(message)
        if self.on_outbox is not None:
            self.on_outbox()

    def _next_id(self) -> int:
        self._last_id += 1
        return self._last_id

    def _room(self) -> int:
        return LARGE_BUFSIZE - 1 - self._size

    def _see_colour(self, t: GameSession) -> None:
        """Queues whether text is to be in colour, if that has changed (a session between characters keeps it)."""
        if t.character is None:
            return
        wanted = colours_of(t)[0]
        if wanted is not self._colour:
            self._colour = wanted
            self._queued.append(_Mark.COLOUR if wanted else _Mark.PLAIN)

    def send(self, t: GameSession, text: str) -> int:
        """(The limit is telnet's, on the text with its codes.)"""
        room = self._room()
        if room == 0:
            return 0
        self._see_colour(t)
        text = resolve_choices(text, colours_of(t)[1])
        if len(text) > room:
            t.world.buf_overflows += 1
            if t.character is not None:
                t.character.overf = True
            text = text[:room]
            if (len(text) - len(text.rstrip("@"))) % 2:  # a code cut in half (the buffer stays full)
                text = text[:-1] + " "
        if text:
            self._queued.append(text)
            self._size += len(text)
        return self._room()

    def clear_screen(self, t: GameSession) -> None:
        if self._room() != 0:
            self._queued.append(_Mark.CLEAR)

    def send_now(self, t: GameSession, text: str) -> bool:
        if self.closed or self._hung_up:
            return False
        self._put(Text(id=self._next_id(), text=resolve_choices(text, colours_of(t)[1])))
        return True

    def _put_queued(self) -> str:
        """Puts what's queued in the outbox, neighbouring texts as one message: all the text there was."""
        if self._room() == 0:
            self._queued.append(OVERFLOW)
        said: list[str] = []
        run: list[str] = []

        def end_run() -> None:
            if run:
                self._put(Text(id=self._next_id(), text="".join(run)))
                said.extend(run)
                run.clear()

        for item in self._queued:
            if isinstance(item, str):
                run.append(item)
                continue
            end_run()
            if item is _Mark.CLEAR:
                self._put(Clear(id=self._next_id()))
            else:
                self._put(Display(id=self._next_id(), d=DisplayData(colour=item is _Mark.COLOUR)))
        end_run()
        self._queued.clear()
        self._size = 0
        return "".join(said)

    def flush(self, t: GameSession) -> FlushResult:
        """What's queued, then what has changed of how it's shown, what the next line is for and the prompt (which a
        client may want each time)."""
        if self._hung_up:
            t.close()
            return FlushResult.LOST
        if len(self._outbox) >= MAX_OUTBOX:
            text = f"Closing [{t.host}]: {len(self._outbox)} messages waiting for its client."
            mudlog(t.world, LogLevel.COMPLETE, AdminLevel.GOD, True, text)
            t.close("slow")
            return FlushResult.LOST
        if not self.opened:
            return FlushResult.FULL
        t.has_prompt = False
        self._see_colour(t)
        said = self._put_queued()
        if t.state not in _LEAVING:
            compact = _compact(t)
            if compact is not self._compact:
                self._compact = compact
                self._put(Display(id=self._next_id(), d=DisplayData(colour=bool(self._colour), compact=compact)))
            wanted = _input_for(t)
            if wanted != self._input:
                self._input = wanted
                self._put(Input(id=self._next_id(), d=wanted))
            prompt = resolve_choices(make_prompt(t), colours_of(t)[1])
            if prompt != self._prompt or self.every_prompt:
                self._prompt = prompt
                self._put(Prompt(id=self._next_id(), text=prompt))
        if said:
            copy_to_snooper(t, said)
        return FlushResult.SENT

    def send_rest(self, t: GameSession) -> None:
        if self.opened:
            self._put_queued()

    # ---- what comes ----

    def _refuse_message(self, code: ErrorCode, why: str, re: int | None) -> None:
        self._put(Error(id=self._next_id(), re=re, d=ErrorData(code=code), text=why.replace("@", "@@")))

    def _hello(self, t: GameSession, hello: Hello) -> bool:
        """(False if its ticket is refused: it has had its bye.)"""
        if self.opened:
            self._refuse_message("invalid", "hello is only the first message", hello.id)
        elif hello.d.resume is not None:
            self._refuse_message("unsupported", "Sessions can't be resumed yet: say hello without it", hello.id)
        else:
            if hello.d.ticket is not None and not self._use_ticket(t, hello.d.ticket):
                return False
            self.client, self.version = hello.d.client or "", hello.d.version or ""
            self.every_prompt = bool(hello.d.every_prompt)
            self._about(hello.d)
            self.opened = True
            self._put(Welcome(id=self._next_id(), re=hello.id, d=WelcomeData(session=t.number)))
        return True

    def _about(self, d: HelloData | ClientInfoData) -> None:
        self.width, self.height = d.width or self.width, d.height or self.height
        self.ttype = d.ttype or self.ttype
        self.mtts = d.mtts if d.mtts is not None else self.mtts

    def _use_ticket(self, t: GameSession, ticket: str) -> bool:
        self._queued.clear()  # the greeting
        self._size = 0
        self._colour = None
        try:
            enter_by_ticket(t, ticket)
        except Refused as e:
            text = f"Play ticket from [{t.host}] refused: {e.text}"
            mudlog(t.world, LogLevel.COMPLETE, AdminLevel.GOD, True, text)
            self.refuse(e.text)
            return False
        return True

    def _take(self, t: GameSession, data: str | bytes) -> bool:
        """Does what a message asks: False if the session is to be closed."""
        try:
            message = decode_client(data)
        except ProtocolError as e:
            self._refuse_message(e.code, str(e), e.re)
            return True
        if isinstance(message, Hello):
            return self._hello(t, message)
        elif not self.opened:
            self._refuse_message("invalid", "hello comes first", message.id)
        elif isinstance(message, ClientInfo):
            self._about(message.d)
        else:
            return self._command(t, message)
        return True

    def _command(self, t: GameSession, command: Command) -> bool:
        line, cut = clean_line(command.d.line)
        if take_line(t, line, cut):
            return True
        self._leaving = "flood"
        return False

    def read(self, t: GameSession) -> ReadResult:
        if self._leaving is not None:
            text = f"Input flood from [{t.host}]: more than {MAX_INBOX} messages at once; disconnecting."
            mudlog(t.world, LogLevel.COMPLETE, AdminLevel.GOD, True, text)
            return ReadResult.LOST
        got = ReadResult.WAITING
        while self._inbox:
            if not self._take(t, self._inbox.popleft()):
                return ReadResult.LOST
            got = ReadResult.LINES
        return ReadResult.LOST if self._hung_up else got

    # ---- its end ----

    def _bye(self, reason: LeaveReason, text: str | None) -> None:
        self._put(Bye(id=self._next_id(), d=ByeData(reason=reason), text=text))
        self.closed = True
        self._inbox.clear()
        self._queued.clear()
        self._size = 0

    def refuse(self, why: str) -> None:
        self._bye("refused", why or None)

    def close(self, t: GameSession, reason: LeaveReason) -> None:
        if not self.closed:
            self._bye(self._leaving or reason, None)

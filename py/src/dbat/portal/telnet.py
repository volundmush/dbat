"""The Portal's telnet side (PORT_HISTORY.md §8.26): its listener, and a Terminal for each client, which shows it
dbat.v1's messages and gives the lines it types.

The protocol itself is telnetlib3's. Of its options the Portal takes only those it has a use for, and refuses the rest:

- NAWS and TTYPE (with MTTS), the window's size and the terminal's type, which are passed on to the game;
- ECHO, the server's promise to show what's typed, which it makes only to hide a password;
- EOR, which marks a prompt's end; a client that negotiates but hasn't that has GA;
- BINARY, which changes nothing here: text is UTF-8, and a line may end any way;
- MCCP2 and MCCP3, which compress what the client is sent and what it sends. Not over TLS, where compressing can give
  away what is encrypted: telnetlib3 refuses them there.

SGA is refused: with ECHO it would have a client send each character as it's typed. So the client edits its own line,
always. Nothing waits for an answer, as a client may be a plain socket, which gives none."""

from __future__ import annotations

import asyncio
import re
import socket
import ssl
from collections import deque
from collections.abc import Awaitable, Callable
from typing import Any, Final, cast, override

from telnetlib3.server import TelnetServer
from telnetlib3.stream_reader import TelnetReader
from telnetlib3.stream_writer import TelnetWriter
from telnetlib3.telopt import BINARY, DO, ECHO, EOR, IAC, MCCP2_COMPRESS, MCCP3_COMPRESS, NAWS, TM, TTYPE, WILL, WONT

from dbat.consts import MAX_CONNECTIONS_PER_IP, MAX_RAW_INPUT_LENGTH
from dbat.net import protocol as p
from dbat.portal.screen import Screen
from dbat.util.log import mud_log

__all__ = ["MAX_UNREAD", "Listener", "Terminal"]

MAX_UNREAD: Final = 1 << 20  # the bytes a client may leave waiting for it: more, and it's let go
CLOSE_WAIT: Final = 5.0  # the seconds a client has to take the last of what it was sent
TLS_WAIT: Final = 10.0  # ... and to finish TLS's handshake
_READ: Final = 4096
_MAX_WAITING: Final = 1 << 22  # the bytes of a client's that may wait to be read: only unpacking makes so many
_TTYPES: Final = 3  # the answers MTTS has to TTYPE: the client's name, the terminal's type, and what it can do

_EVERY: Final = frozenset(bytes([n]) for n in range(256))
_LINE_END = re.compile(rb"\r\n|\n\r|\r\0|\r|\n")
_HALVES = {b"\r": b"\n\0", b"\n": b"\r"}  # a line end that may be the first half of one, and what the other may be


class _Writer(TelnetWriter):
    """The telnet commands: what isn't wanted is refused, and ECHO is as the Portal last said."""

    slc_simulated = False  # (control characters are the client's own affair)

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.always_wont = set(_EVERY - {ECHO, EOR, BINARY, TM, MCCP2_COMPRESS, MCCP3_COMPRESS})
        self.always_dont = set(_EVERY - {NAWS, TTYPE, BINARY})
        self.hiding = False  # what's typed isn't to be shown
        self._offered = False

    @override
    def handle_do(self, opt: bytes) -> bool:
        if opt != ECHO:
            return super().handle_do(opt)
        if not self._offered:
            self.iac(WONT, ECHO)
        return self.hiding  # (if not, it answers an offer since taken back)

    @override
    def handle_subnegotiation(self, buf: deque[bytes]) -> None:
        """(telnetlib3 would read any option's, agreed to or not: MCCP3's has it unpack all that follows.)"""
        if (
            (buf[0] == NAWS and len(buf) == 5)
            or (buf[0] == TTYPE and len(buf) > 1)
            or (buf[0] == MCCP3_COMPRESS and self.local_option.enabled(MCCP3_COMPRESS))
        ):
            super().handle_subnegotiation(buf)

    def hide(self, hiding: bool) -> None:
        """(Sent as it is: iac() holds an offer back while the last is unanswered, or was answered late.)"""
        if hiding is not self.hiding:
            self.hiding = hiding
            if hiding:
                self._offered = True
            else:
                self.local_option[ECHO] = False
            self.send_iac(IAC + (WILL if hiding else WONT) + ECHO)

    @property
    def hidden(self) -> bool:
        """Whether the client has agreed to leave showing what's typed to the Portal"""
        return self.hiding and self.local_option.enabled(ECHO)


class _Reader(TelnetReader):
    @property
    def waiting(self) -> int:
        """The bytes that have come and aren't read yet"""
        return len(self._buffer)


class _Transport:
    """A connection's transport, whose write() can be replaced, as telnetlib3 does to compress: uvloop's own can't."""

    def __init__(self, transport: asyncio.BaseTransport) -> None:
        self._real = transport

    def __getattr__(self, name: str) -> Any:
        return getattr(self._real, name)


class _Protocol(TelnetServer):
    """One connection. Its Terminal is what the rest of the Portal knows."""

    def __init__(self, listener: Listener, secure: bool) -> None:
        # (timeout: none of telnetlib3's. The login has its own, and so has the game.)
        super().__init__(
            encoding=False, limit=_READ, timeout=0, compression=True, reader_factory=_Reader, writer_factory=_Writer
        )
        self.listener = listener
        self.secure = secure
        self.terminal: Terminal | None = None

    @override
    def connection_made(self, transport: asyncio.BaseTransport) -> None:
        open_ = cast("asyncio.Transport", _Transport(transport))
        super().connection_made(open_)
        sock: socket.socket | None = transport.get_extra_info("socket")
        if sock is not None:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
        assert isinstance(self.reader, TelnetReader) and isinstance(self.writer, _Writer)
        self.terminal = Terminal(open_, self.reader, self.writer, self.secure)

    @override
    def begin_negotiation(self) -> None:
        super().begin_negotiation()  # (which asks for TTYPE)
        assert isinstance(self.writer, _Writer)
        self.writer.iac(DO, NAWS)
        self.writer.iac(WILL, EOR)
        if not self.secure:
            self.writer.iac(WILL, MCCP2_COMPRESS)
            self.writer.iac(WILL, MCCP3_COMPRESS)

    @override
    def _process_received(self, data: bytes) -> None:
        """(A few bytes can unpack into very many.)"""
        super()._process_received(data)
        assert isinstance(self.reader, _Reader)
        if self.reader.waiting > _MAX_WAITING and self.terminal is not None:
            self.terminal.drop(f"{self.reader.waiting} bytes of its waiting to be read")

    @override
    def check_negotiation(self, final: bool = False) -> bool:
        """(The session begins at once, and answers are taken as they come.)"""
        return True

    @override
    def begin_shell(self, future: asyncio.Future[None]) -> None:
        if not future.cancelled() and self.terminal is not None:
            self.listener.arrive(self.terminal)


class Terminal:
    """A telnet client."""

    def __init__(self, transport: asyncio.Transport, reader: TelnetReader, writer: _Writer, secure: bool) -> None:
        self.screen = Screen()
        peer = transport.get_extra_info("peername")
        self.host: str = str(peer[0]) if peer else ""
        self.secure = secure  # over TLS
        self.width: int | None = None
        self.height: int | None = None
        self.ttype: str | None = None
        self.mtts: int | None = None
        self.on_change: Callable[[], None] | None = None  # told when one of those four changes
        self._reader = reader
        self._transport = transport
        self._writer = writer
        self._ttypes: list[str] = []
        self._typed = bytearray()  # what has come of lines not yet given
        self._half = b""  # the line end it was last cut at, if its other half may be still to come
        writer.set_ext_callback(NAWS, self._sized)
        writer.set_ext_callback(TTYPE, self._typed_as)

    # ---- what it says of itself ----

    def _changed(self) -> None:
        if self.on_change is not None:
            self.on_change()

    def _sized(self, rows: int, cols: int) -> None:
        """(A 0 is one that isn't known.)"""
        size = tuple(n if 1 <= n <= p.MAX_SIZE else None for n in (cols, rows))
        if size != (self.width, self.height):
            self.width, self.height = size
            self._changed()

    def _typed_as(self, ttype: str) -> None:
        """An answer to TTYPE. Each may be another, and MTTS's third is its bits; one given again is the last."""
        ttype = "".join(c for c in ttype if c.isprintable())[: p.MAX_TTYPE]
        if len(self._ttypes) >= _TTYPES:
            return
        new = bool(ttype) and ttype not in self._ttypes
        self._ttypes.append(ttype)
        if new and len(self._ttypes) < _TTYPES:
            self._writer.request_ttype()
        name, _, bits = ttype.partition(" ")
        if name.upper() == "MTTS" and bits.isascii() and bits.isdigit():
            self.mtts = int(bits) & 0xFFFF
            if len(self._ttypes) == _TTYPES:  # the first was the client's name
                self.ttype = self._ttypes[1]
        elif self.ttype is None and ttype:
            self.ttype = ttype
        else:
            return
        self._changed()

    # ---- what it's shown ----

    @property
    def gone(self) -> bool:
        return self._writer.is_closing()

    def _write(self, text: str) -> None:
        if not text or self.gone:
            return
        self._writer.write(text.replace("\n", "\r\n").encode("utf-8", "replace"))
        waiting = self._transport.get_write_buffer_size()
        if waiting > MAX_UNREAD:
            self.drop(f"{waiting} bytes waiting for it")

    def _end_prompt(self) -> None:
        """Marks the prompt's end, for a client known to speak telnet"""
        if not self.gone and not self._writer.send_eor() and self._negotiates():
            self._writer.send_ga()

    def _negotiates(self) -> bool:
        return any((*self._writer.remote_option.values(), *self._writer.local_option.values()))

    def show(self, message: p.ServerMessage) -> None:
        """A message from the game: what it puts on the screen, and whether the next line is to be hidden."""
        if isinstance(message, p.Input):
            self.hide_typing(message.d.secret)
        self._write(self.screen.show(message))
        if isinstance(message, p.Prompt):
            self._end_prompt()

    def say(self, text: str) -> None:
        """The Portal's own words, which may have colour codes."""
        self._write(self.screen.say(text))

    def ask(self, prompt: str, *, secret: bool = False) -> None:
        self.hide_typing(secret)
        self._write(self.screen.ask(prompt))
        self._end_prompt()

    def hide_typing(self, hidden: bool) -> None:
        """Whether the client is to leave what's typed unseen."""
        if not self.gone:
            self._writer.hide(hidden)

    # ---- what it types ----

    def _cut(self) -> bytes | None:
        """The next whole line of what has come, its end taken off"""
        if self._half and self._typed:
            if self._typed[0] in _HALVES[self._half]:
                del self._typed[:1]
            self._half = b""
        found = _LINE_END.search(self._typed)
        if found is None:
            return None
        line = bytes(self._typed[: found.start()])
        end = bytes(found[0])
        if found.end() == len(self._typed) and end in _HALVES:
            self._half = end
        del self._typed[: found.end()]
        return line

    async def read_line(self) -> str | None:
        """The next line typed; None once the client is gone. (Waiting for one may be cancelled: nothing is lost.)"""
        while (line := self._cut()) is None:
            if len(self._typed) >= MAX_RAW_INPUT_LENGTH:
                self.drop("a line too long")
                return None
            try:
                data = await self._reader.read(_READ)
            except OSError:
                return None
            if not data:
                return None
            self._typed += data
        self.screen.entered()
        if self._writer.hidden:  # it has shown nothing, not even the line's end
            self._write("\n")
        return line.decode("utf-8", "replace")

    # ---- its end ----

    def drop(self, why: str) -> None:
        mud_log(f"Portal: closing [{self.host}]: {why}")
        self._transport.abort()
        self._writer.close()

    def close(self) -> None:
        """Closes, once it has taken what it was sent (or had the time to)."""
        if not self.gone:
            asyncio.get_running_loop().call_later(CLOSE_WAIT, self._transport.abort)
            self._writer.close()


class Listener:
    """The ports the clients come to. Each that is let in is served by serve, in a task of its own, and closed when
    that is done."""

    def __init__(self, serve: Callable[[Terminal], Awaitable[None]], max_clients: int) -> None:
        self.serve = serve
        self.max_clients = max_clients
        self._servers: list[asyncio.Server] = []
        self._clients: dict[asyncio.Task[None], Terminal] = {}

    async def listen(self, port: int, ip: str = "", tls: ssl.SSLContext | None = None) -> int:
        """Opens a port (any free one, for 0), for TLS if tls is given: its number. OSError if it can't."""
        server = await asyncio.get_running_loop().create_server(
            lambda: _Protocol(self, tls is not None),
            ip or None,
            port,
            ssl=tls,
            ssl_handshake_timeout=TLS_WAIT if tls is not None else None,
        )
        self._servers.append(server)
        return int(server.sockets[0].getsockname()[1])

    @property
    def clients(self) -> list[Terminal]:
        return list(self._clients.values())

    def _refusal(self, terminal: Terminal) -> str | None:
        """Why terminal isn't let in, if it isn't (in the game's words: net/connection.py's admit())"""
        if len(self._clients) >= self.max_clients:
            return "Sorry, Dragonball Advent Truth is full right now... please try again later!\n"
        if sum(1 for other in self._clients.values() if other.host == terminal.host) >= MAX_CONNECTIONS_PER_IP:
            mud_log(f"Portal: connection from [{terminal.host}] refused: too many from it")
            return "Too many connections from your address. Please close some and try again.\n"
        return None

    def arrive(self, terminal: Terminal) -> None:
        refusal = self._refusal(terminal)
        if refusal is not None:
            terminal.say(refusal)
            terminal.close()
            return
        task = asyncio.get_running_loop().create_task(self._look_after(terminal))
        self._clients[task] = terminal
        task.add_done_callback(self._clients.pop)

    async def _look_after(self, terminal: Terminal) -> None:
        try:
            await self.serve(terminal)
        except Exception as e:  # one client's trouble isn't the others'
            mud_log(f"SYSERR: Portal: serving [{terminal.host}]: {type(e).__name__}: {e}")
        finally:
            terminal.close()

    async def close(self) -> None:
        """Stops listening, and ends every client's session."""
        for server in self._servers:
            server.close()
        tasks = list(self._clients)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

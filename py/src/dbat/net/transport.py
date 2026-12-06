"""How a game session's bytes come and go (PYTHON_PORT.md §8.17): the seam between the session (its state, menus,
buffers and prompt) and what carries it. A socket carries it now; Step 2's portal and WebSocket connections (§6) will
be transports of their own beside it.

A transport sends and receives bytes, says how it went (platform.io_result), and is closed; its handle is what the
server polls and a copyover hands across, or None when there's no socket (the test harness's sessions)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from dbat.net import platform
from dbat.net.platform import io_result, io_status

__all__ = ["NO_TRANSPORT", "NoTransport", "SocketTransport", "Transport"]


class Transport(Protocol):
    @property
    def handle(self) -> int | None:
        """The socket's descriptor, for poll() and copyover; None if there's no socket."""
        ...

    def send(self, data: bytes) -> io_result:
        """Sends what it can of data: done (with how many bytes), would_block, or failed."""
        ...

    def receive(self, most: int) -> io_result:
        """Reads up to most bytes: done (with the data), would_block, closed (the other end hung up), or failed."""
        ...

    def close(self) -> None: ...


@dataclass(slots=True, eq=False)
class SocketTransport:
    """A connected socket, by its descriptor."""

    fd: int

    @property
    def handle(self) -> int | None:
        return self.fd

    def send(self, data: bytes) -> io_result:
        return platform.send_some(self.fd, data)

    def receive(self, most: int) -> io_result:
        return platform.receive_some(self.fd, most)

    def close(self) -> None:
        platform.close(self.fd)


class NoTransport:
    """No socket: a session the test harness made, or one whose socket is closed. Nothing can be sent or received."""

    __slots__ = ()

    @property
    def handle(self) -> int | None:
        return None

    def send(self, data: bytes) -> io_result:
        return io_result(io_status.failed)

    def receive(self, most: int) -> io_result:
        return io_result(io_status.failed)

    def close(self) -> None:
        pass


NO_TRANSPORT = NoTransport()

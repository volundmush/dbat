"""What carries a TelnetLink's bytes (harness/telnet_link.py): a socket, by its descriptor, or nothing. A transport
sends and receives bytes, says how it went (IoResult), and is closed."""

from __future__ import annotations

import contextlib
import os
import sys
from dataclasses import dataclass
from enum import Enum
from typing import Protocol

from dbat.util.log import mud_log

__all__ = ["NO_TRANSPORT", "IoResult", "IoStatus", "NoTransport", "SocketTransport", "Transport", "report_error"]


class IoStatus(Enum):
    done = 0
    would_block = 1
    closed = 2
    failed = 3


@dataclass(frozen=True, slots=True)
class IoResult:
    status: IoStatus
    data: bytes = b""  # what was read
    bytes: int = 0  # how many were sent


_last_errno = 0


def report_error(what: str) -> None:
    """perror(): what, and the last error's text."""
    err = _last_errno
    print(f"{what}: {os.strerror(err)}", file=sys.stderr)


_last_errno = 0


def send_some(h: int, data: bytes) -> IoResult:
    global _last_errno
    while True:
        try:
            result = os.write(h, data)
            break
        except InterruptedError:
            continue
        except BlockingIOError:
            return IoResult(IoStatus.would_block)
        except OSError as e:
            _last_errno = e.errno or 0
            return IoResult(IoStatus.failed)
    if result > 0:
        return IoResult(IoStatus.done, bytes=result)
    # This should never happen!
    mud_log("SYSERR: Huh??  write() returned 0???  Please report this!")
    return IoResult(IoStatus.failed)


def receive_some(h: int, size: int) -> IoResult:
    global _last_errno
    try:
        data = os.read(h, size)
    except InterruptedError, BlockingIOError:
        return IoResult(IoStatus.would_block)
    except ConnectionResetError:
        return IoResult(IoStatus.failed)
    except OSError as e:
        # We don't know what happened, cut them off. This qualifies for a SYSERR because we have no idea what happened
        # at this point.
        _last_errno = e.errno or 0
        print(f"SYSERR: perform_socket_read: about to lose connection: {e.strerror}", file=sys.stderr)
        return IoResult(IoStatus.failed)
    if not data:
        mud_log("WARNING: EOF on socket read (connection broken by peer)")
        return IoResult(IoStatus.closed)
    return IoResult(IoStatus.done, data=data)


class Transport(Protocol):
    @property
    def handle(self) -> int | None:
        """The socket's descriptor; None if there's no socket."""
        ...

    def send(self, data: bytes) -> IoResult:
        """Sends what it can of data: done (with how many bytes), would_block, or failed."""
        ...

    def receive(self, most: int) -> IoResult:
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

    def send(self, data: bytes) -> IoResult:
        return send_some(self.fd, data)

    def receive(self, most: int) -> IoResult:
        return receive_some(self.fd, most)

    def close(self) -> None:
        with contextlib.suppress(OSError):
            os.close(self.fd)


class NoTransport:
    """No socket: a session the test harness made, or one whose socket is closed. Nothing can be sent or received."""

    __slots__ = ()

    @property
    def handle(self) -> int | None:
        return None

    def send(self, data: bytes) -> IoResult:
        return IoResult(IoStatus.failed)

    def receive(self, most: int) -> IoResult:
        return IoResult(IoStatus.failed)

    def close(self) -> None:
        pass


NO_TRANSPORT = NoTransport()

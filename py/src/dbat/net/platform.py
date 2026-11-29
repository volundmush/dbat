"""The networking's system calls, as libs/dbat/src/net/platform_posix.cpp (dbat/net/platform.hpp): listening,
accepting, sending and receiving on raw descriptors, polling them, and the process's limits. A socket is its file
descriptor, an int, as the C++'s net::native_handle is; no_handle (-1) is none."""

from __future__ import annotations

import contextlib
import errno
import os
import resource
import select
import socket as _socket
import sys
from dataclasses import dataclass, field
from enum import Enum

from dbat.consts import MAX_SOCK_BUF
from dbat.util.log import mud_log

__all__ = [
    "accept_from",
    "accepted",
    "close",
    "io_result",
    "io_status",
    "listen_on",
    "no_handle",
    "poll_set",
    "raise_descriptor_limit",
    "readiness",
    "receive_some",
    "report_error",
    "send_some",
]

no_handle = -1


class io_status(Enum):
    done = 0
    would_block = 1
    closed = 2
    failed = 3


@dataclass(frozen=True, slots=True)
class io_result:
    status: io_status
    data: bytes = b""  # what was read
    bytes: int = 0  # how many were sent


@dataclass(frozen=True, slots=True)
class accepted:
    sock: int
    host: str


@dataclass(slots=True)
class readiness:
    readable: bool = False
    writable: bool = False
    hung_up: bool = False
    failed: bool = False


def report_error(what: str) -> None:
    """perror(): what, and the last error's text."""
    err = _last_errno
    print(f"{what}: {os.strerror(err)}", file=sys.stderr)


_last_errno = 0


def close(handle: int) -> None:
    if handle != no_handle:
        with contextlib.suppress(OSError):
            os.close(handle)


def _set_sendbuf(s: _socket.socket) -> bool:
    """Gives the socket the game's send buffer size."""
    try:
        s.setsockopt(_socket.SOL_SOCKET, _socket.SO_SNDBUF, MAX_SOCK_BUF)
    except OSError as e:
        print(f"SYSERR: setsockopt SNDBUF: {e.strerror}", file=sys.stderr)
        return False
    return True


def _bind_address(ip: str) -> str:
    """The address to listen on: ip, or every interface if it is empty or no address at all (which is logged)."""
    addr = "0.0.0.0"
    if ip:
        try:
            addr = _socket.inet_ntoa(_socket.inet_aton(ip))
        except OSError:
            mud_log("SYSERR: DFLT_IP of {} appears to be an invalid IP address", ip)
    if addr == "0.0.0.0":
        mud_log("Binding to all IP interfaces on this host.")
    else:
        mud_log("Binding only to IP address {}", addr)
    return addr


def listen_on(ip: str, port: int) -> int:
    try:
        s = _socket.socket(_socket.AF_INET, _socket.SOCK_STREAM)
    except OSError as e:
        print(f"SYSERR: Error creating socket: {e.strerror}", file=sys.stderr)
        sys.exit(1)
    try:
        s.setsockopt(_socket.SOL_SOCKET, _socket.SO_REUSEADDR, 1)
    except OSError as e:
        print(f"SYSERR: setsockopt REUSEADDR: {e.strerror}", file=sys.stderr)
        sys.exit(1)
    _set_sendbuf(s)
    try:
        s.setsockopt(_socket.SOL_SOCKET, _socket.SO_LINGER, b"\0" * 8)
    except OSError as e:
        print(f"SYSERR: setsockopt SO_LINGER: {e.strerror}", file=sys.stderr)  # Not fatal I suppose.
    try:
        s.bind((_bind_address(ip), port))
    except OSError as e:
        print(f"SYSERR: bind: {e.strerror}", file=sys.stderr)
        s.close()
        sys.exit(1)
    s.setblocking(False)
    try:
        s.listen(_socket.SOMAXCONN)
    except OSError as e:
        print(f"SYSERR: listen: {e.strerror}", file=sys.stderr)
        s.close()
        sys.exit(1)
    return s.detach()


def accept_from(listener: int) -> accepted | None:
    lsock = _socket.socket(fileno=listener)
    try:
        conn, peer = lsock.accept()
    except OSError as e:
        print(f"SYSERR: accept: {e.strerror}", file=sys.stderr)
        return None
    finally:
        lsock.detach()  # the listener stays open
    # keep it from blocking
    conn.setblocking(False)
    if not _set_sendbuf(conn):
        conn.close()
        return None
    # notice connections that silently went away (NAT timeouts, crashed clients)
    try:
        conn.setsockopt(_socket.SOL_SOCKET, _socket.SO_KEEPALIVE, 1)
    except OSError as e:
        print(f"SYSERR: setsockopt SO_KEEPALIVE: {e.strerror}", file=sys.stderr)
    # The site is the numeric address. No reverse DNS: the lookup blocks the whole game, and the name it returns is
    # chosen by whoever controls the address, so it is no basis for bans.
    host = str(peer[0]) if isinstance(peer, tuple) and peer else "unknown"  # pyright: ignore[reportUnknownArgumentType]
    return accepted(conn.detach(), host)


def send_some(h: int, data: bytes) -> io_result:
    global _last_errno
    while True:
        try:
            result = os.write(h, data)
            break
        except InterruptedError:
            continue
        except BlockingIOError:
            return io_result(io_status.would_block)
        except OSError as e:
            _last_errno = e.errno or 0
            return io_result(io_status.failed)
    if result > 0:
        return io_result(io_status.done, bytes=result)
    # This should never happen!
    mud_log("SYSERR: Huh??  write() returned 0???  Please report this!")
    return io_result(io_status.failed)


def receive_some(h: int, size: int) -> io_result:
    global _last_errno
    try:
        data = os.read(h, size)
    except InterruptedError, BlockingIOError:
        return io_result(io_status.would_block)
    except ConnectionResetError:
        return io_result(io_status.failed)
    except OSError as e:
        # We don't know what happened, cut them off. This qualifies for a SYSERR because we have no idea what happened
        # at this point.
        _last_errno = e.errno or 0
        print(f"SYSERR: perform_socket_read: about to lose connection: {e.strerror}", file=sys.stderr)
        return io_result(io_status.failed)
    if not data:
        mud_log("WARNING: EOF on socket read (connection broken by peer)")
        return io_result(io_status.closed)
    return io_result(io_status.done, data=data)


@dataclass(slots=True)
class poll_set:
    """Descriptors to poll, in the order added, each with what it wants (reading, and writing if asked)."""

    entries: list[tuple[int, int]] = field(default_factory=list[tuple[int, int]])
    revents: list[int] = field(default_factory=list[int])

    def clear(self) -> None:
        self.entries.clear()
        self.revents.clear()

    def add(self, h: int, want_write: bool) -> None:
        self.entries.append((h, select.POLLIN | (select.POLLOUT if want_write else 0)))
        self.revents.append(0)

    def wait(self, timeout_ms: int) -> str:
        """ "ready", "interrupted" or "failed", as the C++'s outcome."""
        global _last_errno
        p = select.poll()
        for h, events in self.entries:
            if h >= 0:
                p.register(h, events)
        try:
            got = p.poll(timeout_ms)
        except InterruptedError:
            return "interrupted"
        except OSError as e:
            _last_errno = e.errno or errno.EINVAL
            return "failed"
        by_handle = dict(got)
        self.revents = [by_handle.get(h, select.POLLNVAL if h < 0 else 0) for h, _ in self.entries]
        return "ready"

    def at(self, i: int) -> readiness:
        r = self.revents[i]
        return readiness(
            readable=bool(r & select.POLLIN),
            writable=bool(r & select.POLLOUT),
            hung_up=bool(r & select.POLLHUP),
            failed=bool(r & (select.POLLERR | select.POLLNVAL)),
        )

    def size(self) -> int:
        return len(self.entries)


def raise_descriptor_limit() -> int | None:
    """The most files the process may have open, raised as far as it goes; None for no limit."""
    try:
        _soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    except OSError as e:
        print(f"SYSERR: calling getrlimit: {e.strerror}", file=sys.stderr)
        sys.exit(1)
    # set the current to the maximum
    try:
        resource.setrlimit(resource.RLIMIT_NOFILE, (hard, hard))
    except (OSError, ValueError) as e:
        print(f"SYSERR: calling setrlimit: {e}", file=sys.stderr)
        sys.exit(1)
    if hard == resource.RLIM_INFINITY:
        return None
    return hard

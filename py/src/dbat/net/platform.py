"""The networking's system calls, as libs/dbat/src/net/platform_posix.cpp (dbat/net/platform.hpp): listening,
accepting, sending and receiving on raw descriptors, polling them, and the process's limits. A socket is its file
descriptor, an int, as the C++'s net::native_handle is; no_handle (-1) is none."""

from __future__ import annotations

import contextlib
import errno
import os
import resource
import select
import signal
import socket as _socket
import stat
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum

from dbat.consts import MAX_SOCK_BUF
from dbat.util.log import mud_log

__all__ = [
    "Accepted",
    "IoResult",
    "IoStatus",
    "PollSet",
    "Readiness",
    "SignalFlags",
    "accept_from",
    "close",
    "debugger_attached",
    "drain_wakeup",
    "executable_path",
    "install_signals",
    "is_socket",
    "listen_on",
    "no_handle",
    "open_sockets",
    "raise_descriptor_limit",
    "receive_some",
    "replace_process",
    "report_error",
    "send_some",
    "start_deadlock_timer",
    "stop_deadlock_timer",
    "wakeup_handle",
]

no_handle = -1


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


@dataclass(frozen=True, slots=True)
class Accepted:
    sock: int
    host: str


@dataclass(slots=True)
class Readiness:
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
            mud_log(f"SYSERR: DFLT_IP of {ip} appears to be an invalid IP address")
    if addr == "0.0.0.0":
        mud_log("Binding to all IP interfaces on this host.")
    else:
        mud_log(f"Binding only to IP address {addr}")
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


def accept_from(listener: int) -> Accepted | None:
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
    return Accepted(conn.detach(), host)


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


@dataclass(slots=True)
class PollSet:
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

    def at(self, i: int) -> Readiness:
        r = self.revents[i]
        return Readiness(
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


# ---- the process: signals, the deadlock timer, and replacing it (a copyover) ----


@dataclass(slots=True)
class SignalFlags:
    """What the signal handlers were told, for the game loop to act on between passes"""

    shutdown: int = 0  # the signal: SIGHUP, SIGINT or SIGTERM
    reread_wizlist: bool = False  # SIGUSR1
    emergency_unban: bool = False  # SIGUSR2


def install_signals(to: SignalFlags) -> None:
    """The signals the game handles: each only sets a flag."""

    def reread_wizlists(sig: int, frame: object) -> None:
        to.reread_wizlist = True

    def unrestrict_game(sig: int, frame: object) -> None:
        to.emergency_unban = True

    def hupsig(sig: int, frame: object) -> None:
        to.shutdown = sig

    def reap(sig: int, frame: object) -> None:
        """clean up our zombie kids to avoid defunct processes"""
        with contextlib.suppress(ChildProcessError):
            while os.waitpid(-1, os.WNOHANG)[0] > 0:
                pass

    signal.signal(signal.SIGUSR1, reread_wizlists)  # user signal 1: reread wizlists. Used by autowiz system.
    signal.signal(signal.SIGUSR2, unrestrict_game)  # user signal 2: unrestrict game, for emergencies.
    signal.signal(signal.SIGHUP, hupsig)
    signal.signal(signal.SIGCHLD, reap)
    signal.signal(signal.SIGINT, hupsig)
    signal.signal(signal.SIGTERM, hupsig)
    signal.signal(signal.SIGPIPE, signal.SIG_IGN)
    signal.signal(signal.SIGALRM, signal.SIG_IGN)

    # Python retries a poll() a signal interrupts, so a signal also writes to this pipe, which the game loop's coma
    # polls to wake up as the C++'s poll() woke with EINTR
    global _wakeup_read
    if _wakeup_read == no_handle:
        r, w = os.pipe()
        os.set_blocking(r, False)
        os.set_blocking(w, False)
        signal.set_wakeup_fd(w, warn_on_full_buffer=False)
        _wakeup_read = r


_wakeup_read = no_handle


def wakeup_handle() -> int:
    """The end of the signal pipe to poll: readable once a signal has come since it was last drained."""
    return _wakeup_read


def drain_wakeup() -> None:
    if _wakeup_read == no_handle:
        return
    with contextlib.suppress(BlockingIOError, InterruptedError):
        while os.read(_wakeup_read, 512):
            pass


def start_deadlock_timer(seconds: int, expiry: Callable[[], None]) -> None:
    """expiry every so many seconds of the process's own time"""
    signal.signal(signal.SIGVTALRM, lambda sig, frame: expiry())
    signal.setitimer(signal.ITIMER_VIRTUAL, seconds, seconds)


def debugger_attached() -> bool:
    """Whether a debugger (debugpy, as VS Code runs it) is watching the process."""
    return sys.monitoring.get_tool(sys.monitoring.DEBUGGER_ID) is not None or sys.gettrace() is not None


def stop_deadlock_timer() -> None:
    signal.signal(signal.SIGVTALRM, signal.SIG_IGN)
    signal.setitimer(signal.ITIMER_VIRTUAL, 0, 0)


def executable_path() -> str | None:
    """The interpreter running the game, which a copyover runs again; None if it can't be run."""
    exe = sys.executable
    return exe if exe and os.access(exe, os.X_OK) else None


def is_socket(h: int) -> bool:
    try:
        return stat.S_ISSOCK(os.fstat(h).st_mode)
    except OSError:
        return False


def open_sockets() -> list[int]:
    """The process's open sockets past stderr, in order."""
    try:
        fds = sorted(int(n) for n in os.listdir("/proc/self/fd"))
    except OSError:
        fds = list(range(3, 1024))
    return [fd for fd in fds if fd > 2 and is_socket(fd)]


def replace_process(exe: str, args: list[str], keep: list[int]) -> None:
    """exec: the descriptors in keep are inherited (Python makes its own close on exec), anything buffered is
    written first. Returns only if it fails."""
    for fd in keep:
        with contextlib.suppress(OSError):
            os.set_inheritable(fd, True)
    sys.stdout.flush()
    sys.stderr.flush()
    with contextlib.suppress(OSError):
        os.execv(exe, args)

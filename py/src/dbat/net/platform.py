"""The process's system calls, as libs/dbat/src/net/platform_posix.cpp (dbat/net/platform.hpp) has them: its limits,
signals, deadlock timer and replacement (a copyover)."""

from __future__ import annotations

import contextlib
import os
import resource
import signal
import stat
import sys
from collections.abc import Callable
from dataclasses import dataclass

__all__ = [
    "SignalFlags",
    "close_inherited_sockets",
    "debugger_attached",
    "executable_path",
    "install_signals",
    "raise_descriptor_limit",
    "replace_process",
    "start_deadlock_timer",
    "stop_deadlock_timer",
]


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


def close_inherited_sockets() -> int:
    """The sockets that came with the process, handed across by the copyover of a server from before telnet was the
    Portal's: how many there were. (Python makes its own close on exec, so one that isn't is another's.)"""
    closed = 0
    for fd in (int(n) for n in os.listdir("/proc/self/fd")):
        with contextlib.suppress(OSError):
            if fd > 2 and os.get_inheritable(fd) and stat.S_ISSOCK(os.fstat(fd).st_mode):
                os.close(fd)
                closed += 1
    return closed


def replace_process(exe: str, args: list[str]) -> None:
    """exec: anything buffered is written first. Returns only if it fails."""
    sys.stdout.flush()
    sys.stderr.flush()
    with contextlib.suppress(OSError):
        os.execv(exe, args)

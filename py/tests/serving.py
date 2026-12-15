"""A real driver serving the fixture world on a real port, for tests whose clients come over the network: the driver
runs on the test's thread, the clients on another, and a SIGTERM ends it. The fixture is conftest.py's served."""

from __future__ import annotations

import os
import signal
import socket
import sys
import threading
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass

from dbat.consts import AdminLevel
from dbat.harness import th
from dbat.harness.live import ACCOUNT
from dbat.loop.game_loop import GameLoop
from dbat.net import platform
from dbat.net.async_driver import AsyncDriver
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.structs import GameWorld
from dbat.util.log import set_logfile

__all__ = ["Served", "TelnetClient", "serve"]

_SIGNALS = (signal.SIGHUP, signal.SIGINT, signal.SIGTERM, signal.SIGUSR1, signal.SIGUSR2, signal.SIGCHLD,
            signal.SIGPIPE, signal.SIGALRM)  # fmt: skip


@dataclass(slots=True)
class Served:
    g: GameWorld
    driver: AsyncDriver
    port: int

    def log(self) -> str:
        with open("test.log", encoding="utf-8", errors="replace") as f:
            return f.read()

    def run(self, client: Callable[[], None]) -> None:
        """The driver until client (on its own thread) is done; then a SIGTERM, whatever happened."""
        problems: list[BaseException] = []

        def talk() -> None:
            try:
                client()
            except BaseException as e:  # reported on the test's thread
                problems.append(e)
            finally:
                os.kill(os.getpid(), signal.SIGTERM)

        thread = threading.Thread(target=talk, daemon=True)
        thread.start()
        try:
            self.driver.run()
        finally:
            thread.join(10)
        if problems:
            raise problems[0]


def serve() -> Iterator[Served]:
    """(conftest.py's fixture, served)"""
    handlers = {sig: signal.getsignal(sig) for sig in _SIGNALS}
    wakeup = signal.set_wakeup_fd(-1)
    signal.set_wakeup_fd(wakeup)
    g = th.th_boot_at(1_800_000_000)
    # an account with a character, saved, as the live check makes them; then the game booted again without them
    th.th_player_as(g, "Builder", AdminLevel.IMPLEMENTOR, Race.HUMAN, Sensei.ROSHI)
    os.makedirs("user/P-T", exist_ok=True)
    with open("user/P-T/probe.usr", "w", encoding="utf-8", newline="") as f:
        f.write(ACCOUNT)
    th.th_stop(g)
    g = th.th_start_again(1_800_000_000)
    g.listener = platform.listen_on("127.0.0.1", 0)
    with socket.socket(fileno=os.dup(g.listener)) as s:
        port = s.getsockname()[1]
    heard = platform.SignalFlags()
    platform.install_signals(heard)
    yield Served(g, AsyncDriver(GameLoop(g), heard), port)
    for d in list(g.each_connection()):
        d.close()
    platform.close(g.listener)
    th.th_shutdown(g)
    set_logfile(sys.stderr)  # the log th wrote to is closed
    for sig, handler in handlers.items():
        signal.signal(sig, handler)
    signal.set_wakeup_fd(wakeup)


class TelnetClient:
    def __init__(self, port: int) -> None:
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=5)
        self.sock.settimeout(0.1)

    def read(self, wait: float = 1.0, until: str = "") -> str:
        """What comes in for wait seconds, or until until has come."""
        end = time.monotonic() + wait
        got = b""
        while time.monotonic() < end:
            try:
                chunk = self.sock.recv(65536)
            except TimeoutError:
                continue
            if not chunk:
                break
            got += chunk
            if until and until in got.decode("latin-1"):
                break
        return got.decode("latin-1")

    def say(self, line: str, wait: float = 1.0, until: str = "") -> str:
        self.sock.sendall(line.encode() + b"\r\n")
        return self.read(wait, until)

    def log_in(self) -> None:
        assert "Enter Username" in self.read(3, "Enter Username")
        for line in ("Probe", "Pa55word1", "1", "", "1"):
            self.say(line, 0.6)

    def close(self) -> None:
        self.sock.close()

"""The asyncio driver (net/async_driver.py, PYTHON_PORT.md §9.2 S1) serving the fixture world on a real port: each test
runs the driver on this thread, and a client thread talks to it over TCP, then ends the run with a real SIGTERM."""

from __future__ import annotations

import os
import signal
import socket
import sys
import threading
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass

import pytest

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
        self.driver.run()
        thread.join(10)
        if problems:
            raise problems[0]


@pytest.fixture
def served() -> Iterator[Served]:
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


class _Client:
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


def test_a_player_logs_in_and_plays(served: Served) -> None:
    said: list[str] = []

    def client() -> None:
        c = _Client(served.port)
        c.log_in()
        said.append(c.say("say over asyncio", 2, "over asyncio"))
        c.close()

    served.run(client)
    assert "You say, 'over asyncio'" in said[0]
    log = served.log()
    assert "New connection.  Waking up." in log
    assert "Received signal 15" in log


def test_a_hang_up_closes_the_session_and_its_watch(served: Served) -> None:
    kept: list[_Client] = []

    def client() -> None:
        stays, goes = _Client(served.port), _Client(served.port)
        kept.append(stays)  # still connected when the run ends
        stays.read(2, "Enter Username")
        goes.read(2, "Enter Username")
        goes.close()
        time.sleep(0.5)  # a few passes

    served.run(client)
    open_handles = {d.transport.handle for d in served.g.each_connection()}
    kept[0].close()
    assert len(open_handles) == 1
    assert served.driver._watched == open_handles  # pyright: ignore[reportPrivateUsage]


def test_a_paste_is_read_a_batch_a_pass(served: Served) -> None:
    said: list[str] = []

    def client() -> None:
        c = _Client(served.port)
        c.log_in()
        c.sock.sendall(b"".join(f"say line {n}\r\n".encode() for n in range(40)))  # one write, far under the flood cap
        said.append(c.read(8, "line 39'"))
        c.close()

    served.run(client)
    for n in range(40):
        assert f"You say, 'line {n}'" in said[0], n


def test_signals_are_heard(served: Served) -> None:
    def client() -> None:
        c = _Client(served.port)
        c.read(2, "Enter Username")
        os.kill(os.getpid(), signal.SIGUSR1)
        time.sleep(0.5)
        c.close()

    served.run(client)
    assert "Signal received - rereading wizlists." in served.log()


def test_asleep_with_no_one_connected_a_signal_wakes_it(served: Served) -> None:
    served.run(lambda: time.sleep(0.5))
    log = served.log()
    assert "No connections.  Going to sleep." in log
    assert "Waking up to process signal." in log
    assert "Received signal 15" in log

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
from dbat.net import protocol as p
from dbat.net.async_driver import AsyncDriver
from dbat.net.message_link import MAX_OUTBOX, MessageLink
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
    open_handles = {d.link.handle for d in served.g.each_connection()}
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


class _MessageClient:
    """A dbat.v1 client on the client's thread, handing its messages to the event loop's as an endpoint would"""

    def __init__(self, served: Served) -> None:
        self.link = MessageLink()
        self.told = threading.Event()
        self.link.on_outbox = self.told.set
        self.driver = served.driver
        self.had: list[p.ServerMessage] = []
        self._soon(self.driver.arrive, self.link, "10.0.0.7")

    def _soon(self, f: Callable[..., None], *args: object) -> None:
        for _ in range(100):  # (the driver may not have started)
            events = self.driver._events  # pyright: ignore[reportPrivateUsage]
            if events is not None:
                events.call_soon_threadsafe(f, *args)
                return
            time.sleep(0.05)
        raise AssertionError("the driver isn't running")

    def put(self, message: p.ClientMessage) -> None:
        self._soon(self.link.receive, p.encode(message))

    def hang_up(self) -> None:
        self._soon(self.link.hang_up)

    def read(self, until: str, wait: float = 3.0) -> str:
        """The text that comes, until until has (or a bye)"""
        end = time.monotonic() + wait
        got = ""
        while until not in got and time.monotonic() < end and not (self.had and isinstance(self.had[-1], p.Bye)):
            self.told.wait(0.1)
            self.told.clear()
            new = self.link.drain()
            self.had += new
            got += "".join(m.text for m in new if isinstance(m, p.Text))
        return got

    def say(self, line: str, until: str) -> str:
        self.put(p.Command(d=p.CommandData(line=line)))
        return self.read(until)


def test_a_message_client_plays_beside_telnet(served: Served) -> None:
    heard: list[str] = []

    def client() -> None:
        c = _MessageClient(served)  # wakes the driver, asleep
        c.put(p.Hello())
        assert "Enter Username" in c.read("Enter Username")
        for line, until in (("Probe", "Password"), ("Pa55word1", "@n"), ("1", "@n"), ("", "@n"), ("1", "@n")):
            c.say(line, until)
            time.sleep(0.3)
        telnet = _Client(served.port)
        assert "Enter Username" in telnet.read(3, "Enter Username")
        heard.append(c.say("say over messages", "over messages"))
        heard.append(c.say("users", "10.0.0.7"))
        c.hang_up()
        time.sleep(0.5)
        telnet.close()

    served.run(client)
    assert "over messages" in heard[0]
    assert "10.0.0.7" in heard[1]
    assert not any(isinstance(d.link, MessageLink) for d in served.g.each_connection())
    assert "Closing link to: Builder." in served.log()


def test_a_message_client_that_takes_nothing_is_closed(served: Served) -> None:
    """Even one that never says hello, and is only answered with errors"""
    clients: list[_MessageClient] = []

    def client() -> None:
        c = _MessageClient(served)
        clients.append(c)
        for _ in range(12):
            for _ in range(100):
                c._soon(c.link.receive, "{")  # pyright: ignore[reportPrivateUsage]
            time.sleep(0.2)

    served.run(client)
    waiting = clients[0].link.drain()
    assert len(waiting) < MAX_OUTBOX + 200
    last = waiting[-1]
    assert isinstance(last, p.Bye) and last.d.reason == "slow"

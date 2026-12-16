"""Passwords (net/passwords.py), the work they need off the tick (loop/jobs.py, GameSession.wait_for), and their being
seen by no one."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Iterator

import pytest
from serving import Served, TelnetClient

from dbat.consts import ConnectionState
from dbat.harness import th
from dbat.harness.file_accounts import FileAccounts
from dbat.harness.live import ACCOUNT
from dbat.loop.game_loop import GameLoop
from dbat.loop.jobs import ThreadJobs
from dbat.net.passwords import Argon2Passwords
from dbat.net.session import GameSession
from dbat.structs import GameWorld


class LaterJobs:
    """Work done when the test says"""

    def __init__(self) -> None:
        self.waiting: list[Callable[[], None]] = []

    def run[T](self, work: Callable[[], T], done: Callable[[T], None], failed: Callable[[], None]) -> None:
        self.waiting.append(lambda: done(work()))

    def finish(self) -> None:
        while self.waiting:
            self.waiting.pop(0)()


@pytest.fixture(scope="module")
def booted() -> Iterator[GameWorld]:
    g = th.th_boot_at(1_800_000_000)
    with open("user/P-T/probe.usr", "w", encoding="utf-8", newline="") as f:
        f.write(ACCOUNT)
    yield g
    th.th_shutdown(g)


@pytest.fixture
def g(booted: GameWorld) -> Iterator[GameWorld]:
    jobs = booted.jobs
    yield booted
    booted.jobs = jobs
    for d in list(booted.each_connection()):
        d.close()
    for name in ("Newone",):
        booted.accounts.delete(name)


def _connect(g: GameWorld) -> tuple[GameSession, Callable[[str], str]]:
    d, peer = th.th_connect(g)
    assert d is not None

    def say(line: str) -> str:
        before = len(th.th_sent(d).text)
        assert th.th_send(d, peer, line.encode() + b"\r\n")
        return th.th_sent(d).text[before:]

    return d, say


def test_argon2() -> None:
    p = Argon2Passwords()
    kept = p.kept("Secret$1")
    assert kept.startswith("$argon2id$") and "Secret" not in kept
    assert p.match(kept, "Secret$1", False)
    assert not p.match(kept, "secret$1", False)
    old = p.kept_for_any_case("Secret$1")
    assert p.match(old, "SECRET$1", True) and p.match(old, "Secret$1", True)
    assert not p.match(old, "Secret$2", True)


def test_a_session_waits_for_its_password(g: GameWorld) -> None:
    g.jobs = jobs = LaterJobs()
    d, say = _connect(g)
    say("Probe")
    say("Pa55word1")
    assert d.state is ConnectionState.PASSWORD and d.busy
    say("q")  # typed ahead: it waits for the menu
    assert d.commands.typed == 1
    jobs.finish()
    assert not d.busy and d.state is ConnectionState.UMENU
    GameLoop(g).run_commands()
    assert d.state is ConnectionState.CLOSE


def test_a_session_gone_meanwhile_is_left_alone(g: GameWorld) -> None:
    g.jobs = jobs = LaterJobs()
    closed, say = _connect(g)
    say("Probe")
    say("Pa55word1")
    leaving, say = _connect(g)
    say("Probe")
    say("Pa55word1")
    closed.close()
    leaving.state = ConnectionState.CLOSE
    jobs.finish()
    assert closed.state is ConnectionState.PASSWORD
    assert leaving.state is ConnectionState.CLOSE


def test_an_account_changed_while_its_password_was_asked(g: GameWorld) -> None:
    d, say = _connect(g)
    say("Probe")
    a = g.accounts.find("Probe")
    assert a is not None
    a.rpp += 5
    g.accounts.save(a)
    say("Pa55word1")
    assert d.account.rpp == a.rpp


def test_a_name_taken_while_being_made_gives_no_one_the_account(g: GameWorld) -> None:
    first, say1 = _connect(g)
    second, say2 = _connect(g)
    for say in (say1, say2):
        for line in ("Newone", "y", "new@example.com"):
            say(line)
    say1("First1")
    assert first.state is ConnectionState.UMENU
    assert "just been taken" in say2("Second1")
    assert second.state is ConnectionState.GET_USER
    found = g.accounts.find("Newone")
    assert found is not None and found.password == "First1"


def test_passwords_are_not_seen_or_kept(g: GameWorld) -> None:
    snooper, _ = _connect(g)
    d, say = _connect(g)
    d.snoop_by, snooper.snooping = snooper, d
    say("Probe")
    say("!not a shortcut")
    assert d.bad_passwords == 1
    say("Pa55word1")
    assert d.state is ConnectionState.UMENU
    seen = th.th_sent(snooper).text
    assert "Probe" in seen and seen.count("(a password)") == 2
    assert "Pa55word1" not in seen and "shortcut" not in seen
    assert d.history.last == "" and not any(d.history.lines)


def test_thread_jobs() -> None:
    woken = threading.Event()
    jobs = ThreadJobs(woken.set)
    did: list[object] = []
    here = threading.get_ident()

    def broken() -> int:
        raise ValueError("broken")

    jobs.run(threading.get_ident, did.append, lambda: did.append("failed"))
    assert woken.wait(5)
    assert did == []  # only in a pass
    jobs.finish()
    assert len(did) == 1 and did[0] != here
    woken.clear()
    jobs.run(broken, did.append, lambda: did.append("failed"))
    assert woken.wait(5)
    jobs.finish()
    assert did[1:] == ["failed"]
    jobs.close()


class _HashedFiles(FileAccounts):
    passwords = Argon2Passwords()  # pyright: ignore[reportAssignmentType, reportIncompatibleVariableOverride]


def test_hashed_over_the_driver(served: Served) -> None:
    served.g.accounts = _HashedFiles()
    said: list[str] = []

    def client() -> None:
        c = TelnetClient(served.port)
        c.read(3, "Enter Username")
        for line, until in (("Newone", "Yes or no"), ("y", "Example"), ("n@example.com", "Password"),
                            ("Mixed$Case", "Make your choice"), ("q", "Thanks")):  # fmt: skip
            said.append(c.say(line, 3, until))
        c.close()
        c = TelnetClient(served.port)
        c.read(3, "Enter Username")
        c.say("newone", 3, "Password")
        said.append(c.say("mixed$case", 3, "wrong"))
        said.append(c.say("Mixed$Case", 3, "Make your choice"))
        c.close()
        time.sleep(0.3)

    served.run(client)
    assert "fully saved" in said[3] and "Make your choice" in said[3]
    assert "Password is wrong" in said[5]
    assert "Make your choice" in said[6]
    found = served.g.accounts.find("Newone")
    assert found is not None and found.password.startswith("$argon2id$")

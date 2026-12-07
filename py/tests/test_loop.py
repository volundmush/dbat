"""The main loop's parts that no driver reaches (PYTHON_PORT.md §8.18): the pulse clock's arithmetic and its two
guards, and the signals a pass acts on. Python's own checks; the loop's passes themselves are the drivers'."""

from __future__ import annotations

import pytest

from dbat.entities.game_world import game_world_create
from dbat.loop import clock, game_loop
from dbat.loop.clock import PULSE_TIME, PulseClock
from dbat.net import platform


def test_next_pulse_on_time() -> None:
    c = PulseClock(100.0)
    delay, missed = c.next(100.0 + PULSE_TIME / 4)
    assert missed == 0
    assert delay == pytest.approx(PULSE_TIME * 3 / 4)


def test_next_pulse_after_a_long_pass() -> None:
    c = PulseClock(100.0)
    delay, missed = c.next(100.0 + PULSE_TIME * 3.5)
    assert missed == 3
    assert delay == pytest.approx(PULSE_TIME / 2)  # what's left of the fourth carries over


def test_time_going_backwards_owes_nothing() -> None:
    c = PulseClock(100.0)
    _, missed = c.next(90.0)
    assert missed == 0


def test_restart() -> None:
    c = PulseClock(0.0)
    c.restart(500.0)
    assert c.next(500.0)[1] == 0


@pytest.mark.parametrize(
    ("missed", "owed", "said"),
    [
        (0, 1, []),
        (4, 5, []),
        (-3, 1, ["SYSERR: **BAD** MISSED_PULSES NONPOSITIVE ({:d}), TIME GOING BACKWARDS!!"]),
        (1000, 300, ["SYSERR: Missed {:d} seconds worth of pulses."]),
    ],
)
def test_owed(monkeypatch: pytest.MonkeyPatch, missed: int, owed: int, said: list[str]) -> None:
    logged: list[str] = []
    monkeypatch.setattr(clock, "mud_log", lambda text, *args: logged.append(text))
    assert PulseClock.owed(missed) == owed
    assert logged == said


def test_signals(monkeypatch: pytest.MonkeyPatch) -> None:
    g = game_world_create()
    done: list[str] = []
    monkeypatch.setattr(game_loop, "mudlog", lambda g, level, adm, file, text, *args: done.append(text))
    monkeypatch.setattr(game_loop, "reboot_wizlists", lambda g: done.append("wizlists"))
    monkeypatch.setattr(game_loop, "free_ban_list", lambda g: done.append("bans freed"))
    g.circle_restrict = 101
    g.invalid_list.append("bad")
    loop = game_loop.GameLoop(g)
    heard = platform.signal_flags()
    loop.handle_signals(heard)
    assert done == []
    heard.reread_wizlist = heard.emergency_unban = True
    loop.handle_signals(heard)
    assert done == [
        "Signal received - rereading wizlists.",
        "wizlists",
        "Received SIGUSR2 - completely unrestricting game (emergent)",
        "bans freed",
    ]
    assert (heard.reread_wizlist, heard.emergency_unban, g.circle_restrict, g.invalid_list) == (False, False, 0, [])


def test_passes() -> None:
    loop = game_loop.GameLoop(game_world_create())
    loop.finish_pass()
    loop.finish_pass()
    assert loop.passes == 2

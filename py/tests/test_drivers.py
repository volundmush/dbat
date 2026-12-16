"""The case drivers (dbat.harness.commands, techniques, combat, login, olc, files, bot) against Python's own reference,
py/tests/reference/DRIVER: no case may differ, be missing from the reference, or be in it and not run.

After a change that is meant to change what the game does, record the new reference and review it before committing:

    uv run python -m dbat.harness.DRIVER --record
    git diff py/tests/reference

commands, techniques, combat and bot take minutes each (every shard runs at once, in a process of its own), so they are
marked slow: `uv run pytest -m slow` runs them, `uv run pytest -m ""` runs everything.
"""

from __future__ import annotations

import pytest

from dbat.harness.cases import REFERENCE
from dbat.harness.techniques import run_parallel

QUICK = ["login", "olc", "files"]
SLOW = ["commands", "techniques", "combat", "bot"]


@pytest.mark.parametrize("driver", [*QUICK, *(pytest.param(d, marks=pytest.mark.slow) for d in SLOW)])
def test_no_case_differs(driver: str) -> None:
    tally = run_parallel(REFERENCE / driver, f"dbat.harness.{driver}", None)
    assert tally.ok(pending_allowed=False), "\n".join(tally.summary())


def test_the_login_journeys_over_messages_too() -> None:
    """harness/both.py: each journey that isn't about telnet's bytes, over telnet and dbat.v1 at once, against the same
    reference"""
    tally = run_parallel(REFERENCE / "login", "dbat.harness.both", None)
    assert tally.ok(pending_allowed=False), "\n".join(tally.summary())
    assert tally.same > 200

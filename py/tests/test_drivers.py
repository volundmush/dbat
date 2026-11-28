"""The port's twins of test_commands and test_techniques (dbat.harness.commands, dbat.harness.techniques) against
the C++'s transcripts: no case may differ; a case that reaches unported code is pending.

Runs when DBAT_DRIVERS names a directory made by tools/drivers_ref.sh (its commands/ and techniques/ parts):

    tools/drivers_ref.sh $TMP/drivers
    DBAT_DRIVERS=$TMP/drivers uv run pytest tests/test_drivers.py

Each takes minutes: every shard runs at once, in a process of its own.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from dbat.harness.techniques import run_parallel

DIR = os.environ.get("DBAT_DRIVERS")


@pytest.mark.skipif(not DIR, reason="DBAT_DRIVERS names no transcripts (see tools/drivers_ref.sh)")
@pytest.mark.parametrize("driver", ["commands", "techniques"])
def test_no_case_differs(driver: str) -> None:
    assert DIR is not None
    parts = Path(DIR) / driver
    if not any(parts.glob("shard*.txt")):
        pytest.skip(f"no {parts}/shard*.txt")
    tally = run_parallel(str(parts), f"dbat.harness.{driver}", None)
    assert tally.ok(), "\n".join(tally.summary())

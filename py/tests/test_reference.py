"""Loading and saving (dbat.harness.reference): the fixture world booted and every file saved back, at each stop,
against Python's own reference (py/tests/reference/statedump). The real data's stops run too when DBAT_REAL_DATA names
a copy of the real data, against references kept beside it, never committed:

    DBAT_REAL_DATA=$TMP/data uv run python -m dbat.harness.reference --real --record   # once, to make them
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from dbat.harness.reference import STOPS, check, reference_path

CASES = [(stop, False) for stop in STOPS] + [(stop, True) for stop in STOPS]


@pytest.mark.parametrize(("stop", "real"), CASES, ids=[f"{'real-' if r else ''}{s}" for s, r in CASES])
def test_matches_the_reference(stop: str, real: bool, tmp_path: Path) -> None:
    if real and not os.environ.get("DBAT_REAL_DATA"):
        pytest.skip("DBAT_REAL_DATA names no copy of the real data")
    if not reference_path(stop, real).exists():
        pytest.skip(f"no {reference_path(stop, real)}: record it with python -m dbat.harness.reference --record")
    report, ok = check(stop, real, tmp_path / "data")
    assert ok, "\n".join(report)

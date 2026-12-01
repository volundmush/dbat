"""The scripts driver (dbat.harness.scripts) against Python's own reference: every trigger of the fixture world, and
of the synthetic set, run on its own (py/tests/reference/scripts). The real data's triggers run too when DBAT_REAL_DATA
names a copy of the real data, against a reference kept beside it (DIR.reference), never committed:

    DBAT_REAL_DATA=$TMP/data uv run python -m dbat.harness.scripts real --record   # once, to make it
    DBAT_REAL_DATA=$TMP/data uv run pytest tests/test_scripts.py
"""

from __future__ import annotations

import os

import pytest

from dbat.harness.scripts import reference_for, run

SETS = ["fixture", "synthetic", "real"]


@pytest.mark.parametrize("name", SETS)
def test_no_case_differs(name: str) -> None:
    if name == "real" and not os.environ.get("DBAT_REAL_DATA"):
        pytest.skip("DBAT_REAL_DATA names no copy of the real data")
    transcript, world, synthetic = reference_for(name)
    if not transcript.exists():
        pytest.skip(f"no {transcript}: record it with python -m dbat.harness.scripts {name} --record")
    report, ok = run(transcript, world, synthetic, None, own_reference=True)
    assert ok, "\n".join(report)

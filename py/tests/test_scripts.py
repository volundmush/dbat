"""The port's test_scripts driver against the C++'s transcripts (dbat.harness.scripts): no case may differ; a case that
reaches unported code is pending.

Runs when DBAT_SCRIPTS names a directory holding any of the transcripts below. The real ones are the C++ driver's
own; the stubbed ones (scripts run as if empty) are made by tools/scripts_ref.sh:

    build/bin/dbat_test_scripts --transcript $TMP/scripts/fixture.txt
    build/bin/dbat_test_scripts --transcript $TMP/scripts/synthetic.txt --synthetic
    build/bin/dbat_test_scripts --transcript $TMP/scripts/real.txt --world data
    tools/scripts_ref.sh $TMP/scripts/fixture-stub.txt
    tools/scripts_ref.sh $TMP/scripts/synthetic-stub.txt --synthetic
    tools/scripts_ref.sh $TMP/scripts/real-stub.txt --world data
    DBAT_SCRIPTS=$TMP/scripts uv run pytest tests/test_scripts.py
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from dbat.harness.scripts import run

DIR = os.environ.get("DBAT_SCRIPTS")
ROOT = Path(__file__).resolve().parents[2]
DATA = str(ROOT / "data")  # copied before the boot, never used in place
CASES = [
    ("fixture.txt", None, False, False),
    ("synthetic.txt", None, True, False),
    ("real.txt", DATA, False, False),
    ("fixture-stub.txt", None, False, True),
    ("synthetic-stub.txt", None, True, True),
    ("real-stub.txt", DATA, False, True),
]


@pytest.mark.skipif(not DIR, reason="DBAT_SCRIPTS names no transcripts (see tools/scripts_ref.sh)")
@pytest.mark.parametrize(("name", "world", "synthetic", "stubbed"), CASES, ids=[c[0] for c in CASES])
def test_no_case_differs(name: str, world: str | None, synthetic: bool, stubbed: bool) -> None:
    assert DIR is not None
    path = Path(DIR) / name
    if not path.exists():
        pytest.skip(f"no {path}")
    report, ok = run(str(path), world, synthetic, None, stubbed=stubbed)
    assert ok, "\n".join(report)

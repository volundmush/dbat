"""The port's test_scripts driver against the C++'s transcripts (dbat.harness.scripts), with scripts stubbed until the
engine is ported (P4a): no case may differ; a case that reaches unported code is pending.

Runs when DBAT_SCRIPTS names a directory holding any of fixture-stub.txt, synthetic-stub.txt and real-stub.txt, made
by tools/scripts_ref.sh:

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
CASES = [
    ("fixture-stub.txt", None, False),
    ("synthetic-stub.txt", None, True),
    ("real-stub.txt", str(ROOT / "data"), False),
]


@pytest.mark.skipif(not DIR, reason="DBAT_SCRIPTS names no transcripts (see tools/scripts_ref.sh)")
@pytest.mark.parametrize(("name", "world", "synthetic"), CASES, ids=[c[0] for c in CASES])
def test_no_case_differs(name: str, world: str | None, synthetic: bool) -> None:
    assert DIR is not None
    path = Path(DIR) / name
    if not path.exists():
        pytest.skip(f"no {path}")
    report, ok = run(str(path), world, synthetic, None, stubbed=True)
    assert ok, "\n".join(report)

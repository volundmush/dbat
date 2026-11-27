"""The port's loading and saving against the C++'s (dbat.harness.reference), on a reference tools/py_ref.sh made.

Runs when DBAT_REF names one or more (separated by ":"), as:

    tools/py_ref.sh libs/dbat/tests/fixtures/world $TMP/ref-fixture               # stopped at the first reset (P2)
    tools/py_ref.sh --boot libs/dbat/tests/fixtures/world $TMP/ref-boot           # after the whole boot (P3)
    tools/py_ref.sh --boot --resets 2 libs/dbat/tests/fixtures/world $TMP/ref-r2  # and two more rounds of resets
    DBAT_REF=$TMP/ref-fixture:$TMP/ref-boot:$TMP/ref-r2 uv run pytest tests/test_reference.py

(Make one reference at a time: each runs a server, and they would all listen on the same port.)
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from dbat.harness.reference import run

REFS = [Path(p) for p in os.environ.get("DBAT_REF", "").split(":") if p]


@pytest.mark.skipif(not REFS, reason="DBAT_REF names no reference (see tools/py_ref.sh)")
@pytest.mark.parametrize("ref", REFS, ids=lambda p: p.name)
def test_matches_the_cplusplus(ref: Path, tmp_path: Path) -> None:
    report, ok = run(ref, tmp_path / "data")
    assert ok, "\n".join(report)

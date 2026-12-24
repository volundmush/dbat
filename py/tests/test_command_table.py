"""The command classes against commands.jsonl, the C++'s command table: every row a name that keeps its sort_as,
position, level and admin level. (What each prefix picks is test_commands.py's.)"""

from __future__ import annotations

import pytest

from dbat.commands.table import commands_table
from golden import Case, cases, fixture

PYTHON_ONLY = {"areaedit", "arealist", "authorize", "property", "structure", "vehicle"}  # the places plan's
REMOVED = {"hcontrol", "house", "hsedit"}  # the migration's: the house system went
CASES = [c for c in cases("commands") if c.r[3] and c.r[0] not in REMOVED]  # with a function: not RESERVED or the end
ENTRIES = {e.name: e for e in commands_table().entries}


def test_same_names() -> None:
    assert set(map(fixture, ENTRIES.keys() - PYTHON_ONLY)) == {c.r[0] for c in CASES}


@pytest.mark.parametrize("case", CASES, ids=lambda c: c.where)
def test_entry(case: Case) -> None:
    name, sort_as, position, _, level, admin, _ = case.r
    e = ENTRIES[name]
    assert [fixture(e.name), fixture(e.sort_as), e.min_position.id, e.min_level, e.min_admin] == [
        name, sort_as, position, level, admin]  # fmt: skip

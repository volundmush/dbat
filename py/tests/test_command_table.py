"""dbat.commands.command.CMD_INFO against commands.jsonl: the table converted from the C++, entry by entry."""

from __future__ import annotations

import pytest

from dbat.commands.command import CMD_INFO
from golden import Case, cases, fixture

CASES = list(cases("commands"))


def test_same_length() -> None:
    assert len(CMD_INFO) == len(CASES)


@pytest.mark.parametrize("case", CASES, ids=lambda c: c.where)
def test_entry(case: Case) -> None:
    c = CMD_INFO[int(case.a[0])]
    got = [
        fixture(c.command),
        fixture(c.sort_as),
        c.minimum_position,
        c.command_pointer is not None,
        c.minimum_level,
        c.minimum_admlevel,
        c.subcmd,
    ]
    assert got == case.r

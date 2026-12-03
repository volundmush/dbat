"""dbat.net.colour against colour.jsonl: colourize() parsing or stripping, with and without choices, cut to each
maxlen, from seed 7 (for @x)."""

from __future__ import annotations

import pytest
from conftest import World

from dbat.net.colour import colourize
from dbat.util.rng import circle_srandom
from golden import Case, cases, fixture, is_ascii, params, text


@pytest.mark.parametrize("case", params(cases("colour"), lambda c: not is_ascii(c.a[0])))
def test_colourize(case: Case) -> None:
    txt, parse, choices, maxlen = case.a
    g = World()
    circle_srandom(g, 7)
    got = colourize(g, text(txt), parse, {i: text(c) for i, c in enumerate(choices)}, maxlen)
    assert fixture(got.text) == case.r
    assert got.wanted == case.extra["wanted"]
    assert g.rng_seed == case.extra["seed"]

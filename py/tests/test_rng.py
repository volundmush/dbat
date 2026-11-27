"""dbat.util.rng against rng.jsonl: the C++'s sequences, and each call with the seed it left."""

from __future__ import annotations

from collections.abc import Callable

import pytest
from conftest import World

from dbat.util.rng import axion_dice, circle_random, circle_srandom, dice, large_rand, rand_number, roll_aff_duration
from golden import Case, cases

CALLS: dict[str, Callable[..., int]] = {
    "rand_number": rand_number,
    "large_rand": large_rand,
    "dice": dice,
    "axion_dice": axion_dice,
    "roll_aff_duration": roll_aff_duration,
}


@pytest.mark.parametrize("case", list(cases("rng", "circle_random")), ids=lambda c: c.where)
def test_circle_random(case: Case) -> None:
    seed, count = case.a
    g = World()
    circle_srandom(g, seed)
    assert [circle_random(g) for _ in range(count)] == case.r


def test_calls_in_a_row() -> None:
    """The calls after circle_random follow on from seed 42, each from where the one before left the seed."""
    g = World()
    circle_srandom(g, 42)
    calls = [c for c in cases("rng") if c.f != "circle_random"]
    assert calls
    for case in calls:
        assert CALLS[case.f](g, *case.a) == case.r, case.where
        assert g.rng_seed == case.extra["seed"], case.where

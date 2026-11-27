"""The game's random numbers, as libs/dbat/src/util/random.cpp: CircleMUD's Park-Miller "minimal standard" generator,
seeded and stepped exactly as the C++ does, so a seeded run picks the same numbers (PYTHON_PORT.md §0).

The C++ keeps the seed in an unsigned long and does the step in unsigned and int arithmetic. A seed of 0 sticks at 0,
and one past int's range is folded through int on its first step. Both are copied as they are.
"""

from __future__ import annotations

from typing import Protocol

from dbat.util.cint import cdiv, int32, int64, uint32, uint64

__all__ = [
    "HasRng",
    "axion_dice",
    "circle_random",
    "circle_srandom",
    "dice",
    "large_rand",
    "rand_number",
    "roll_aff_duration",
]

PM_MODULUS = 2147483647  # m = 2^31 - 1
PM_QUOTIENT = 127773  # q = m / a
PM_MULTIPLIER = 16807  # a
PM_REMAINDER = 2836  # r = m % a


class HasRng(Protocol):
    """What holds the generator's state: the GameWorld."""

    rng_seed: int


def circle_srandom(g: HasRng, initial_seed: int) -> None:
    g.rng_seed = uint64(initial_seed)


def circle_random(g: HasRng) -> int:
    """The next number, from 1 to 2^31 - 2 for a sane seed."""
    hi = int32(g.rng_seed // PM_QUOTIENT)
    lo = int32(g.rng_seed % PM_QUOTIENT)
    # PM_MULTIPLIER and PM_REMAINDER are unsigned int, so this is unsigned arithmetic, stored into an int
    test = int32(uint32(PM_MULTIPLIER * uint32(lo)) - uint32(PM_REMAINDER * uint32(hi)))
    g.rng_seed = test if test > 0 else uint64(test + PM_MODULUS)
    return g.rng_seed


def large_rand(g: HasRng, from_: int, to: int) -> int:
    """A number from `from_` to `to` (either way round), as an int64. The arithmetic is unsigned, so a range wider
    than int64 wraps (as the C++'s does)."""
    if from_ > to:
        from_, to = to, from_
    span = uint64(int64(to - from_ + 1))
    return int64(circle_random(g) % span + uint64(from_))


def rand_number(g: HasRng, from_: int, to: int) -> int:
    """A number from `from_` to `to` (either way round), as an int."""
    if from_ > to:
        from_, to = to, from_
    return int32(large_rand(g, from_, to))


def axion_dice(g: HasRng, adjust: int) -> int:
    """Two 60-sided dice plus adjust, at least 2."""
    die1 = rand_number(g, 1, 60)
    die2 = rand_number(g, 1, 60)
    return max(int32(die1 + die2 + adjust), 2)


def dice(g: HasRng, num: int, size: int) -> int:
    """num dice of size sides, added up; 0 if either is 0 or less."""
    if size <= 0 or num <= 0:
        return 0
    total = 0
    for _ in range(num):
        total = int32(total + rand_number(g, 1, size))
    return total


def roll_aff_duration(g: HasRng, num: int, add: int) -> int:
    """add plus a number from num / 20 to num / 10."""
    return int32(add + rand_number(g, cdiv(num, 20), cdiv(num, 10)))

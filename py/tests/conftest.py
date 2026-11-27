"""Shared test helpers."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class World:
    """Just enough of a GameWorld for the foundations: the RNG's seed."""

    rng_seed: int = 0

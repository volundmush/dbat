"""Shared test helpers."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass

import pytest
lazy from serving import Served, serve


@dataclass
class World:
    """Just enough of a GameWorld for the foundations: the RNG's seed."""

    rng_seed: int = 0


@pytest.fixture
def served() -> Iterator[Served]:
    """The fixture world, served on a real port by the asyncio driver (serving.py)"""
    yield from serve()

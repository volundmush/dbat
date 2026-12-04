"""The arithmetic of damage. Each keeps the game's own order of operations in floating point, and truncates: the
rounding is part of how it plays."""

from __future__ import annotations

from collections.abc import Iterable

__all__ = ["add_percent", "add_share", "tier"]


def add_share(amount: int, share: float) -> int:
    """amount and that share of it more, or less for a negative share."""
    return int(amount + amount * share)


def add_percent(amount: int, percent: int) -> int:
    """amount and that many hundredths of it more, or less (which rounds otherwise than add_share())."""
    return int(amount + (amount * 0.01) * percent)


def tier[T](level: int, tiers: Iterable[tuple[int, T]]) -> T | None:
    """What the first of tiers, (at least, what), that level reaches gives; None below them all."""
    return next((what for least, what in tiers if level >= least), None)

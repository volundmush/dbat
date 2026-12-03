"""The arithmetic of damage. Each keeps the game's own order of operations in floating point, and truncates: the
rounding is part of how it plays."""

from __future__ import annotations

__all__ = ["add_percent", "add_share"]


def add_share(amount: int, share: float) -> int:
    """amount and that share of it more, or less for a negative share."""
    return int(amount + amount * share)


def add_percent(amount: int, percent: int) -> int:
    """amount and that many hundredths of it more, or less (which rounds otherwise than add_share())."""
    return int(amount + (amount * 0.01) * percent)

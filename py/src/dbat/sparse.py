"""Dicts that hold only what is there (PORT_HISTORY.md §8.12): a key's absence means its empty value (nothing worn, no
bonus, 0).

Their order is never relied on: whatever shows goes through the keys' family (`for slot in WearSlot`), looking each up
as it's reached, so that a walk sees what changes during it."""

from __future__ import annotations

__all__ = ["set_or_drop"]


def set_or_drop[K, V](d: dict[K, V], key: K, value: V | None, empty: V | None = None) -> None:
    """key's value in d made value; the empty one is its absence (as None always is)."""
    if value is None or value == empty:
        d.pop(key, None)
    else:
        d[key] = value

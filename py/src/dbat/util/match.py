"""Matching typed text against a collection of choices (PORT_HISTORY.md §8.6)."""

from __future__ import annotations

from collections.abc import Callable, Iterable

__all__ = ["partial_match"]


def partial_match[T](text: str, options: Iterable[T], key: Callable[[T], str] = str, exact: bool = False) -> T | None:
    """The option text names, ignoring case: one whose key is exactly text wins; otherwise (unless exact) the first
    whose key starts with text, the options taken in their keys' alphabetical order so a tie always goes the same
    way. The option itself, or None (for an empty text too)."""
    if not text:
        return None
    wanted = text.casefold()
    ordered = sorted(options, key=lambda o: key(o).casefold())
    for o in ordered:
        if key(o).casefold() == wanted:
            return o
    if exact:
        return None
    return next((o for o in ordered if key(o).casefold().startswith(wanted)), None)

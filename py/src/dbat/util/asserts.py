"""Small assertions the ported code leans on."""

from __future__ import annotations

__all__ = ["nn"]


def nn[T](v: T | None) -> T:
    """v, which the C++ uses as a pointer it has already checked: asserted not to be None."""
    assert v is not None
    return v

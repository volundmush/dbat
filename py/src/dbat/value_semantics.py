"""What C++'s value semantics did, for the dataclasses (PYTHON_PORT.md §0, "Value semantics")."""

from __future__ import annotations

import copy
import dataclasses
from typing import Any

__all__ = ["assign", "reset"]


def reset(x: Any) -> None:
    """x given every field's initial value in place, as `*x = T{}` does: what points at x still does."""
    for f in dataclasses.fields(x):
        if f.default is not dataclasses.MISSING:
            setattr(x, f.name, f.default)
        elif f.default_factory is not dataclasses.MISSING:
            setattr(x, f.name, f.default_factory())


def assign(
    dst: Any, src: Any, *, pointers: frozenset[str] = frozenset(), pointer_arrays: frozenset[str] = frozenset()
) -> None:
    """`*dst = *src`: every field of src copied into dst by value (its lists, flags and structs are dst's own), but
    the fields named in pointers (pointers to other entities) shared, and those in pointer_arrays (arrays of them)
    copied as arrays of the same entities. What points at dst still does."""
    for f in dataclasses.fields(src):
        v = getattr(src, f.name)
        if f.name in pointers:
            setattr(dst, f.name, v)
        elif f.name in pointer_arrays:
            setattr(dst, f.name, list(v))
        else:
            setattr(dst, f.name, copy.deepcopy(v))

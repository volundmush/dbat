"""What C++'s value semantics did, for the dataclasses (PORT_HISTORY.md §0, "Value semantics")."""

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
    dst: Any,
    src: Any,
    *,
    pointers: frozenset[str] = frozenset(),
    pointer_arrays: frozenset[str] = frozenset(),
    only: type | None = None,
) -> None:
    """`*dst = *src`: every field of src copied into dst by value (its lists, flags and structs are dst's own), but
    the fields named in pointers (pointers to other entities) shared, and those in pointer_arrays (lists or dicts of
    them) copied as containers of the same entities. What points at dst still does. With only (a base class of both),
    just that class's fields: a prototype's template part, say."""
    for f in dataclasses.fields(only if only is not None else src):
        v = getattr(src, f.name)
        if f.name in pointers or f.name == "world":  # an entity's world: a copy belongs to the same one
            setattr(dst, f.name, v)
        elif f.name in pointer_arrays:
            setattr(dst, f.name, v.copy())
        else:
            setattr(dst, f.name, copy.deepcopy(v))

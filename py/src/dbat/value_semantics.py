"""What C++'s value semantics did, for the dataclasses (PYTHON_PORT.md §0, "Value semantics")."""

from __future__ import annotations

import dataclasses
from typing import Any

__all__ = ["reset"]


def reset(x: Any) -> None:
    """x given every field's initial value in place, as `*x = T{}` does: what points at x still does."""
    for f in dataclasses.fields(x):
        if f.default is not dataclasses.MISSING:
            setattr(x, f.name, f.default)
        elif f.default_factory is not dataclasses.MISSING:
            setattr(x, f.name, f.default_factory())

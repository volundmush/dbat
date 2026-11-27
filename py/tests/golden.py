"""Reading the golden fixtures that libs/dbat/tests/golden.cpp writes (regenerate them with tools/golden.sh).

Each fixture file is JSON Lines: one case per line, {"f": function, "a": [arguments], "r": result, ...extra}.

Strings in the fixtures are byte strings: byte b is written as code point b, so a string read here holds one
character per byte. Use `as_bytes()` to get the bytes back when comparing with code that works on bytes.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

GOLDEN = Path(__file__).parent / "golden"

AREAS = ("rng", "cint", "strings", "args", "format", "colour")


@dataclass(frozen=True, slots=True)
class Case:
    """One fixture case: what was called, with what, and what the C++ gave."""

    area: str
    line: int
    f: str
    a: list[Any]
    r: Any
    extra: dict[str, Any] = field(default_factory=dict[str, Any])

    @property
    def where(self) -> str:
        return f"{self.area}.jsonl:{self.line}"


def cases(area: str, f: str | None = None) -> Iterator[Case]:
    """The cases in one area's file, or only those calling `f`."""
    path = GOLDEN / f"{area}.jsonl"
    with path.open(encoding="ascii") as fh:  # the C++ escapes every byte outside printable ASCII
        for n, text in enumerate(fh, start=1):
            raw: dict[str, Any] = json.loads(text)
            case = Case(
                area=area,
                line=n,
                f=raw.pop("f"),
                a=raw.pop("a"),
                r=raw.pop("r"),
                extra=raw,
            )
            if f is None or case.f == f:
                yield case


def as_bytes(s: str) -> bytes:
    """A fixture string as the bytes the C++ had."""
    return s.encode("latin-1")

"""Reading the golden fixtures that libs/dbat/tests/golden.cpp writes (regenerate them with tools/golden.sh).

Each fixture file is JSON Lines: one case per line, {"f": function, "a": [arguments], "r": result, ...extra}.

Strings in the fixtures are byte strings: byte b is written as code point b, so a string read here holds one
character per byte. The port works on str, decoded from UTF-8, so `text()` turns a fixture string into what the port
is given (each byte that isn't valid UTF-8 kept as one surrogate escape, so it counts as one character, as std::format
counts it) and `fixture()` turns the port's str back for comparing.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

GOLDEN = Path(__file__).parent / "golden"

AREAS = ("rng", "cint", "strings", "args", "format", "colour", "flags", "io", "dg", "commands")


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


def _parse_int(digits: str) -> int | float:
    """A JSON integer: "-0" is only ever a double (the C++ never prints an integer that way), so keep its sign."""
    return -0.0 if digits == "-0" else int(digits)


def cases(area: str, f: str | None = None) -> Iterator[Case]:
    """The cases in one area's file, or only those calling `f`."""
    path = GOLDEN / f"{area}.jsonl"
    with path.open(encoding="ascii") as fh:  # the C++ escapes every byte outside printable ASCII
        for n, text in enumerate(fh, start=1):
            raw: dict[str, Any] = json.loads(text, parse_int=_parse_int)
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


# PORT_HISTORY.md §0, "Bytes or characters?" (decided: characters): the port counts characters, where a few C++
# functions count bytes. A case that tells the two apart is a known difference, expected to fail (strictly, so a
# change that makes it pass is noticed).
BYTES_NOT_CHARACTERS = pytest.mark.xfail(
    strict=True, reason="the C++ counts bytes here, the port characters (PORT_HISTORY.md §0)"
)


def params(found: Iterable[Case], counts_bytes: Callable[[Case], bool] = lambda _: False) -> list[Any]:
    """Cases as pytest parameters, each named for its line, marked BYTES_NOT_CHARACTERS where counts_bytes says."""
    return [pytest.param(c, id=c.where, marks=[BYTES_NOT_CHARACTERS] if counts_bytes(c) else []) for c in found]


def is_ascii(s: str) -> bool:
    """Whether a fixture string is all ASCII."""
    return as_bytes(s).isascii()


def text(s: str) -> str:
    """A fixture string as the str the port works on."""
    return as_bytes(s).decode("utf-8", "surrogateescape")


def fixture(s: str) -> str:
    """The port's str as a fixture string, to compare with what the C++ gave."""
    return s.encode("utf-8", "surrogateescape").decode("latin-1")

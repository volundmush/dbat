"""Python's own formatting against format.jsonl, every std::format spec the C++ uses on each type: the port's f-strings
rely on the two agreeing for ints, strings and doubles with a presentation type. Where they don't (a bool, a double
without a presentation type, a char as a number, an int as a char), the port doesn't format that way: it writes the
text it wants ("true", statedump.shortest()) instead. And dbat.util.formatting's printf_digits()."""

from __future__ import annotations

from typing import Any

import pytest

from dbat.harness.statedump import shortest
from dbat.util.formatting import printf_digits
from golden import Case, cases, fixture, text


def _python_agrees(kind: str, spec: str) -> bool:
    """Whether the port lets Python format this kind with this spec."""
    match kind:
        case "int" | "int64" | "unsigned":
            return not spec.endswith("c")
        case "string":
            return True
        case "char":  # as text, never as a number
            return spec[-1:] not in tuple("cdxXbBo")
        case "double":
            return spec[-1:] in tuple("fFeE")
        case _:  # bool
            return False


def _value(kind: str, v: Any) -> object:
    match kind:
        case "int" | "int64" | "unsigned":
            return int(v)
        case "double":
            return float(v)
        case _:
            return text(v)


def _single_field(fmt: str) -> str | None:
    """The spec of a format that is one field and nothing else."""
    if fmt == "{}":
        return ""
    if fmt.startswith("{:") and fmt.endswith("}") and fmt.count("{") == 1:
        return fmt[2:-1]
    return None


FORMAT_CASES = [c for c in cases("format", "format") if c.r is not None and _single_field(c.a[0]) is not None]


@pytest.mark.parametrize(
    "case", [c for c in FORMAT_CASES if _python_agrees(c.a[1], _single_field(c.a[0]) or "")], ids=lambda c: c.where
)
def test_python_formats_as_cpp(case: Case) -> None:
    fmt, kind, v = case.a
    assert fixture(format(_value(kind, v), _single_field(fmt) or "")) == case.r


@pytest.mark.parametrize(
    "case", [c for c in FORMAT_CASES if c.a[0] == "{}" and c.a[1] == "double"], ids=lambda c: c.where
)
def test_shortest_double(case: Case) -> None:
    assert shortest(float(case.a[2])) == case.r


@pytest.mark.parametrize("case", list(cases("format", "printf_digits")), ids=lambda c: c.where)
def test_printf_digits(case: Case) -> None:
    assert printf_digits(*case.a) == case.r

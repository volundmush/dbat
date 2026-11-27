"""dbat.util.formatting against format.jsonl: every std::format spec the C++ uses, on each type, and the printf_*
helpers."""

from __future__ import annotations

from typing import Any

import pytest

from dbat.util.formatting import (
    Char,
    FormatError,
    Formattable,
    as_char,
    as_unsigned,
    format_value,
    printf_digits,
    printf_precision,
    printf_width,
    str_format,
)
from golden import Case, cases, fixture, text


def value(kind: str, v: Any) -> Formattable:
    """A fixture value as the port passes it."""
    match kind:
        case "int" | "int64" | "unsigned":
            return int(v)
        case "double":
            return float(v)
        case "string":
            return text(v)
        case "char":
            return Char(ord(v))
        case "bool":
            return bool(v)
        case _:
            raise AssertionError(kind)


@pytest.mark.parametrize("case", list(cases("format", "format")), ids=lambda c: c.where)
def test_format(case: Case) -> None:
    fmt, kind, v = case.a
    if case.r is None:
        with pytest.raises(FormatError):
            str_format(fmt, value(kind, v))
    else:
        assert fixture(str_format(fmt, value(kind, v))) == case.r


@pytest.mark.parametrize("case", [c for c in cases("format") if c.f != "format"], ids=lambda c: c.where)
def test_printf(case: Case) -> None:
    match case.f:
        case "printf_width_string":
            s, width, left = case.a
            assert fixture(printf_width(text(s), width, left)) == case.r
        case "printf_width_int":
            assert printf_width(*case.a) == case.r
        case "printf_precision":
            s, precision = case.a
            assert fixture(printf_precision(text(s), precision)) == case.r
        case "printf_digits":
            assert printf_digits(*case.a) == case.r
        case "as_char":
            assert fixture(str(as_char(*case.a))) == case.r
        case "as_unsigned":
            assert as_unsigned(*case.a) == case.r
        case _:
            pytest.fail(f"no test for {case.f}")


def test_whole_strings() -> None:
    assert str_format("{{x}} {:>3d}|{:<4}|{}", 7, "ab", 1.5) == "{x}   7|ab  |1.5"
    assert str_format("{}", Char(0xE9)) == "\udce9"
    assert format_value("d", Char(0xE9)) == "-23"
    with pytest.raises(FormatError):
        str_format("{} {}", 1)
    with pytest.raises(FormatError):
        str_format("{0}", 1)

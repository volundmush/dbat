"""dbat.util.stringutils (and c_atol) against strings.jsonl."""

from __future__ import annotations

import os
import time
from collections.abc import Callable, Iterator
from typing import Any

import pytest

from dbat.util import stringutils as su
from dbat.util.cscan import c_atol, c_atoll
from golden import Case, as_bytes, cases, fixture, is_ascii, params, text

CALLS: dict[str, Callable[..., Any]] = {
    "trim": su.trim,
    "CAP": su.CAP,
    "prune_crlf": su.prune_crlf,
    "count_color_chars": su.count_color_chars,
    "upper_first": su.upper_first,
    "to_lower": su.to_lower,
    "parse_int": su.parse_int,
    "is_number": su.is_number,
    "c_atol": c_atol,
    "c_atoll": c_atoll,
    "fname": su.fname,
    "delete_doubledollar": su.delete_doubledollar,
    "add_commas": su.add_commas,
    "is_abbrev": su.is_abbrev,
    "str_eq_nocase": su.str_eq_nocase,
    "str_less_nocase": su.str_less_nocase,
    "compare_nocase": su.compare_nocase,
    "compare_nocase_n": su.compare_nocase_n,
    "levenshtein_distance": su.levenshtein_distance,
    "search_block": su.search_block,
    "search_replace": su.search_replace,
    "asctime_text": su.asctime_text,
}


def port(v: Any) -> Any:
    """A fixture argument as the port takes it."""
    if isinstance(v, str):
        return text(v)
    if isinstance(v, list):
        return [port(x) for x in v]  # pyright: ignore[reportUnknownVariableType]
    return v


@pytest.fixture(autouse=True)
def utc() -> Iterator[None]:
    """The printer wrote the times in UTC."""
    before = os.environ.get("TZ")
    os.environ["TZ"] = "UTC"
    time.tzset()
    yield
    if before is None:
        del os.environ["TZ"]
    else:
        os.environ["TZ"] = before
    time.tzset()


def counts_bytes(case: Case) -> bool:
    """compare_nocase_n()'s n counts bytes: it tells them apart when n bytes and n characters differ."""
    if case.f != "compare_nocase_n" or all(is_ascii(a) for a in case.a[:2]):
        return False
    n = case.a[2]
    return any(as_bytes(a)[:n] != as_bytes(fixture(text(a)[:n])) for a in case.a[:2])


@pytest.mark.parametrize("case", params(cases("strings"), counts_bytes))
def test_strings(case: Case) -> None:
    got = CALLS[case.f](*map(port, case.a))
    assert (fixture(got) if isinstance(got, str) else got) == case.r

"""dbat.util.cint against cint.jsonl: C's integer division, narrowing and float conversions."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from dbat.util.cint import cdiv, cmod, int8, int32, int64, uint32, uint64
from golden import Case, cases


def add_u32(a: int, b: int) -> int:
    return uint32(a + b)


def sub_u32(a: int, b: int) -> int:
    return uint32(a - b)


def mul_u32(a: int, b: int) -> int:
    return uint32(a * b)


def double_to_int(v: float) -> int:
    return int32(int(v))


def double_to_int64(v: float) -> int:
    return int64(int(v))


def int64_via_double(v: int) -> int:
    return int(float(v))


def int64_times_double_to_int64(a: int, m: float) -> int:
    return int64(int(float(a) * m))


CALLS: dict[str, Callable[..., int]] = {
    "div_int": cdiv,
    "mod_int": cmod,
    "div_int64": cdiv,
    "mod_int64": cmod,
    "int64_to_int": int32,
    "int_to_unsigned": uint32,
    "int64_to_uint64": uint64,
    "int_to_char": int8,
    "add_u32": add_u32,
    "sub_u32": sub_u32,
    "mul_u32": mul_u32,
    "double_to_int": double_to_int,
    "double_to_int64": double_to_int64,
    "int64_via_double": int64_via_double,
    "int64_times_double_to_int64": int64_times_double_to_int64,
}


@pytest.mark.parametrize("case", list(cases("cint")), ids=lambda c: c.where)
def test_cint(case: Case) -> None:
    assert CALLS[case.f](*case.a) == case.r

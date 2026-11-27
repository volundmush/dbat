"""dbat.util.args against args.jsonl: each take_*() applied until the input runs out, and the word lists."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from dbat.util.args import is_fill_word, is_reserved_word, skip_spaces, take_arg, take_quoted, take_word
from golden import Case, cases, fixture, text

TAKERS: dict[str, Callable[[str], tuple[str, str]]] = {
    "take_arg": take_arg,
    "take_word": take_word,
    "take_quoted": take_quoted,
}


@pytest.mark.parametrize("case", [c for c in cases("args") if c.f in TAKERS], ids=lambda c: c.where)
def test_takers(case: Case) -> None:
    rest = text(case.a[0])
    words: list[str] = []
    rests: list[str] = []
    for _ in range(10):
        word, rest = TAKERS[case.f](rest)
        words.append(fixture(word))
        rests.append(fixture(rest))
        if not rest:
            break
    assert words == case.r
    assert rests == case.extra["rest"]


@pytest.mark.parametrize("case", [c for c in cases("args") if c.f not in TAKERS], ids=lambda c: c.where)
def test_words(case: Case) -> None:
    arg = text(case.a[0])
    match case.f:
        case "skip_spaces":
            assert fixture(skip_spaces(arg)) == case.r
        case "is_fill_word":
            assert is_fill_word(arg) == case.r
        case "is_reserved_word":
            assert is_reserved_word(arg) == case.r
        case _:
            pytest.fail(f"no test for {case.f}")

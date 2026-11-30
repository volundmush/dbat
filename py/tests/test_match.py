"""dbat.util.match.partial_match."""

from __future__ import annotations

from dataclasses import dataclass

from dbat.util.match import partial_match

NAMES = ["Saiyan", "Human", "Halfbreed", "Hoshijin", "Sai"]


def test_exact_beats_a_prefix() -> None:
    assert partial_match("sai", NAMES) == "Sai"  # "Sai" exactly, though "Saiyan" starts with it too


def test_a_prefix_and_ties_go_alphabetically() -> None:
    assert partial_match("saiy", NAMES) == "Saiyan"
    assert partial_match("h", NAMES) == "Halfbreed"  # Halfbreed, Hoshijin, Human: the first in order
    assert partial_match("ho", NAMES) == "Hoshijin"


def test_case_is_ignored() -> None:
    assert partial_match("HUMAN", NAMES) == "Human"
    assert partial_match("hU", NAMES) == "Human"


def test_exact_only() -> None:
    assert partial_match("hum", NAMES, exact=True) is None
    assert partial_match("human", NAMES, exact=True) == "Human"


def test_nothing_matches() -> None:
    assert partial_match("", NAMES) is None
    assert partial_match("zz", NAMES) is None
    assert partial_match("x", []) is None


@dataclass(frozen=True)
class _thing:
    name: str
    code: str


def test_a_key_and_the_object_itself() -> None:
    things = [_thing("Roshi", "ro"), _thing("Piccolo", "pi")]
    found = partial_match("pi", things, key=lambda t: t.code)
    assert found is things[1]
    assert partial_match("ros", things, key=lambda t: t.name) is things[0]

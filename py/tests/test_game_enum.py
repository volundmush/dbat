"""The game's enumerations (PYTHON_PORT.md §8.11), against enums.json, the C++'s constants as they were at E0."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dbat.consts import AdminLevel, Direction, Position, SearchResult, Sex, Size
from dbat.game_enum import GameEnum, OrderedEnum, member_or
from dbat.util.stringutils import search_block

FROZEN = json.loads((Path(__file__).parent / "reference" / "enums.json").read_text())
FAMILIES: list[type[GameEnum]] = [Direction, SearchResult, Position, Sex, Size]


class _Rank(OrderedEnum):
    LOW = 0, "Low"
    HIGH = 5, "High"


@pytest.mark.parametrize("family", FAMILIES, ids=lambda f: f.__name__)
def test_each_member_has_its_old_number_and_label(family: type[GameEnum]) -> None:
    was = FROZEN[family.__name__]
    assert {m.name: m.id for m in family} == was["members"]
    if was["labels"] is not None:
        assert [family.label_of(i) for i in range(len(was["labels"]))] == was["labels"]
    for m in family:
        assert family.by_id(m.id) is m
    assert family.by_id(99999) is None
    assert family.label_of(99999) == "\n"


def test_a_member_is_not_a_number_or_a_truth() -> None:
    with pytest.raises(TypeError):
        bool(Direction.NORTH)
    with pytest.raises(TypeError):
        _ = f"{Direction.NORTH}"


def test_an_order_is_within_the_family() -> None:
    assert _Rank.LOW < _Rank.HIGH and _Rank.HIGH >= _Rank.HIGH and not _Rank.HIGH <= _Rank.LOW
    with pytest.raises(TypeError):
        _ = _Rank.LOW < 3  # type: ignore[operator]


def test_directions_reverse() -> None:
    assert [d.reverse().id for d in Direction] == [2, 3, 0, 1, 5, 4, 8, 9, 6, 7, 11, 10]


def test_finding_a_direction() -> None:
    """Every prefix of every name and abbreviation finds what search_block() did, full names first or last."""
    names = [d.label for d in Direction]
    abbrs = [d.abbr for d in Direction]
    words = {w[:n] for w in names + abbrs for n in range(len(w) + 1)} | {"!", "x", "north!", "NORTH", "NE"}
    for word in words:
        full, short = search_block(word, names, False), search_block(word, abbrs, False)
        found = Direction.find(word)
        assert (found.id if found is not None else -1) == (full if full >= 0 else short), word
        assert (found.id if found is not None else -1) == (short if short >= 0 else full), word  # tunnel's order
        only = Direction.find(word, abbreviations=False)
        assert (only.id if only is not None else -1) == full, word


def test_admin_levels_are_numbers_too() -> None:
    was = FROZEN["AdminLevel"]
    assert {m.name: m.id for m in AdminLevel} == was["members"]
    assert [m.label for m in AdminLevel] == was["labels"]
    assert AdminLevel.by_id(3) is AdminLevel.GOD and AdminLevel.by_id(99) is None
    assert AdminLevel.GOD >= 3 and f"{AdminLevel.GOD:d} {AdminLevel.GOD}" == "3 3"


def test_pronouns() -> None:
    assert [(s.he, s.him, s.his) for s in Sex] == [("it", "it", "its"), ("he", "him", "his"), ("she", "her", "her")]


def test_a_files_number_without_a_member_is_the_fallback() -> None:
    assert member_or(Size, 3, Size.MEDIUM, "x") is Size.SMALL
    assert member_or(Size, 77, Size.MEDIUM, "x") is Size.MEDIUM
    assert member_or(AdminLevel, -1, AdminLevel.MORTAL, "x") is AdminLevel.MORTAL

"""The game's enumerations (PORT_HISTORY.md §8.11), against enums.json, the C++'s constants as they were at E0."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dbat.consts import (
    AdminLevel,
    Apply,
    AssemblyType,
    AttackType,
    AuctionState,
    AuraColor,
    Ban,
    BodyPart,
    BonusTrait,
    BootMode,
    CastType,
    Condition,
    ConnectionState,
    ContextHelp,
    CreationMethod,
    DeathType,
    Direction,
    DistinguishingFeature,
    ExitDisplay,
    EyeColor,
    FightPreference,
    FishState,
    HairColor,
    HairLength,
    HairStyle,
    History,
    HouseMode,
    ItemType,
    Liquid,
    LogLevel,
    Material,
    ObjectDisplay,
    Position,
    Rent,
    SaveKind,
    ScriptType,
    SearchResult,
    Sector,
    Sex,
    ShopList,
    ShopMessage,
    ShopOperator,
    Size,
    SkinColor,
    Sky,
    Song,
    StringAdd,
    Sun,
    TradeVerdict,
    WeaponType,
    WearSlot,
    WieldEase,
)
from dbat.game_enum import GameEnum, OrderedEnum, member_or
from dbat.util.stringutils import search_block

FROZEN = json.loads((Path(__file__).parent / "reference" / "enums.json").read_text())
FAMILIES: list[type[GameEnum]] = [
    Direction,
    SearchResult,
    Position,
    Sex,
    Size,
    Sector,
    ItemType,
    WearSlot,
    Apply,
    Material,
    Liquid,
    WeaponType,
    AssemblyType,
    WieldEase,
    AttackType,
    AuraColor,
    BonusTrait,
    Condition,
    DeathType,
    DistinguishingFeature,
    EyeColor,
    FightPreference,
    FishState,
    HairColor,
    HairLength,
    HairStyle,
    SkinColor,
    Song,
    ConnectionState,
    LogLevel,
    History,
    Rent,
    Ban,
    SaveKind,
    ExitDisplay,
    CastType,
    BootMode,
    AuctionState,
    Sky,
    Sun,
    HouseMode,
    CreationMethod,
    ContextHelp,
    ShopMessage,
    ShopList,
    TradeVerdict,
    ShopOperator,
    StringAdd,
    ObjectDisplay,
    ScriptType,
]
_OLD_LABEL: dict[str, str] = {"WearSlot": "shown"}  # what the C++'s table was, where it isn't the label
# Members the C++ never had: family, their names (the places plan)
_PYTHON_ONLY: dict[str, set[str]] = {"ConnectionState": {"AREAEDIT"}}
# Labels fixed on purpose since (the quirks plan): family, member, its old label
_FIXED_LABELS: dict[tuple[str, str], str] = {
    ("ConnectionState", "HAIR_STYLE"): "Hair Color",  # W159
    ("ConnectionState", "HAIR_COLOR"): "Hair Style",
}


class _Rank(OrderedEnum):
    LOW = 0, "Low"
    HIGH = 5, "High"


@pytest.mark.parametrize("family", FAMILIES, ids=lambda f: f.__name__)
def test_each_member_has_its_old_number_and_label(family: type[GameEnum]) -> None:
    was = FROZEN[family.__name__]
    new = {"UNDEFINED": 0} if family is ItemType else {}  # the one without a C++ name
    added = _PYTHON_ONLY.get(family.__name__, set())
    assert {m.name: m.id for m in family if m.name not in added} == was["members"] | new
    if was["labels"] is not None:
        none = ["\n"] if family is Song else []  # its table had one of these at each end
        labels = [
            _FIXED_LABELS.get((family.__name__, m.name), getattr(m, _OLD_LABEL.get(family.__name__, "label")))
            for m in family
            if m.name not in added
        ]
        assert none + labels + none == was["labels"]
    for m in family:
        assert family.by_id(m.id) is m
    assert family.by_id(99999) is None
    assert family.label_of(99999) == "UNDEFINED"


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


def test_liquids() -> None:
    """drinknames, color_liquid and drink_aff, as they were."""
    words = "water beer wine ale ale whisky lemonade firebreather local juice milk tea coffee blood salt water"
    assert " ".join(q.word for q in Liquid) == words
    colors = "clear|brown|clear|brown|dark|golden|red|green|brown|light green|white|brown|black|red|clear|crystal clear"
    assert "|".join(q.color for q in Liquid) == colors
    effects = "005 311 311 302 402 600 004 600 003 004 013 003 003 002 001 008"
    assert " ".join(f"{q.drunk}{q.hunger}{q.thirst}" for q in Liquid) == effects


def test_wear_slots_are_the_body_parts() -> None:
    assert [(s.id, s.label) for s in WearSlot] == [(p.bit, BodyPart.labels()[p.bit]) for p in BodyPart]


def test_weapon_attack_types() -> None:
    """The words of attack_hit_text, by a weapon's value."""
    words = "hit sting whip slash bite bludgeon crush pound claw maul thrash pierce blast punch stab"
    assert " ".join(a.label for a in AttackType.of_weapons()) == words
    assert [a.number() for a in AttackType.of_weapons()] == list(range(15))
    assert AttackType.by_number(3) is AttackType.SLASH and AttackType.by_number(50) is None


def test_hair_like_features() -> None:
    assert [h.feature for h in HairLength] == ["stubby", "short", "medium", "long", "really long"]


def test_bad_traits() -> None:
    assert [t.id for t in BonusTrait if t.is_negative()] == list(range(26, 52))

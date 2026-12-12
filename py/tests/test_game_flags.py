"""dbat.flags: every family's round trips through the files' forms and the names-based one, unknown bits dropped (K27),
and families kept apart."""

from __future__ import annotations

import pytest

import dbat.consts
from dbat.flags import FLAG_BITS, GameFlag

FAMILIES = sorted(
    (v for v in vars(dbat.consts).values() if isinstance(v, type) and issubclass(v, GameFlag) and v is not GameFlag),
    key=lambda f: f.__name__,
)


def test_every_family_is_here() -> None:
    assert len(FAMILIES) == 27


@pytest.mark.parametrize("family", FAMILIES, ids=lambda f: f.__name__)
def test_round_trips(family: type[GameFlag]) -> None:
    every = family.combine(family)
    for value in (family(0), every, every & ~next(iter(family)), family(every.value | (1 << (FLAG_BITS - 1)))):
        assert family.from_words(value.words()) == value
        assert family.from_letters(value.letters(), "test") == value
        assert family.from_names(value.names()) == family(value.value & every.value)  # unnamed bits have no name
    labels = list(family.labels())
    readable = labels.index("") if "" in labels else len(labels)  # by_label() reads up to an empty label (a quirk)
    for m in family:
        assert family.from_bit(m.bit) == m
        if m.label and m.bit < readable:
            found = family.by_label(m.label)  # the first with that label: some tables repeat one (left, right)
            assert found is not None and found.label == m.label


def test_unknown_bits_do_not_exist() -> None:
    from dbat.consts import RoomFlag

    v = RoomFlag.from_words([1, 0, 0, 1 << 31])  # bit 127: no room flag has it (K27)
    assert v == RoomFlag.DARK and v.words() == (1, 0, 0, 0)
    assert not v.with_bit(127).has_bit(127) and v.toggled_bit(127) == v
    assert v.with_word(3, 0xFFFFFFFF) == v and RoomFlag.unnamed([1, 0, 0, 1 << 31]) == 1 << 127


def test_names_are_the_members_lowercased() -> None:
    from dbat.consts import RoomFlag

    assert (RoomFlag.DARK | RoomFlag.INDOORS).names() == {"dark", "indoors"}
    assert RoomFlag.from_names(["dark", "indoors"]) == RoomFlag.DARK | RoomFlag.INDOORS
    assert RoomFlag.INDOORS.label == "LIGHT" and RoomFlag.DEATH.doc == "Death trap"


def test_families_dont_mix() -> None:
    from dbat.consts import AffFlag, RoomFlag

    with pytest.raises(TypeError):
        _ = AffFlag.BLIND in (RoomFlag.DARK | RoomFlag.DEATH)  # pyright: ignore[reportOperatorIssue]


def test_entity_flags() -> None:
    from dbat.consts import AffFlag, ExtraFlag, PlayerFlag, RoomFlag
    from dbat.entities import Character, Object, Room
    from dbat.entities.character import PlayerSpecials
    from dbat.entities.flags import has_flag, set_flag, toggle_flag
    from dbat.entities.game_world import game_world_create

    g = game_world_create()
    ch, obj = Character(g), Object(g)
    set_flag(ch, AffFlag.BLIND)
    set_flag(obj, AffFlag.BLIND)  # the same family, an object's own field
    assert has_flag(ch, AffFlag.BLIND) and AffFlag.BLIND in ch.affected_by and AffFlag.BLIND in obj.bitvector
    set_flag(ch, AffFlag.BLIND, False)
    assert not has_flag(ch, AffFlag.BLIND) and has_flag(obj, AffFlag.BLIND)
    assert toggle_flag(obj, ExtraFlag.GLOW) and not toggle_flag(obj, ExtraFlag.GLOW)

    set_flag(ch, PlayerFlag.KILLER)  # no player data (an NPC): nowhere to write
    assert not has_flag(ch, PlayerFlag.KILLER)
    ch.player_specials = PlayerSpecials()
    set_flag(ch, PlayerFlag.KILLER)
    assert has_flag(ch, PlayerFlag.KILLER)

    assert not has_flag(None, RoomFlag.DARK)  # no room: no flags, and setting does nothing
    set_flag(None, RoomFlag.DARK)
    room = Room(g)
    set_flag(room, RoomFlag.DARK)
    assert has_flag(room, RoomFlag.DARK)
    with pytest.raises(TypeError):
        has_flag(room, AffFlag.BLIND)  # a room has no affects


def test_a_file_logs_its_unnamed_bits_once_per_family() -> None:
    import io
    import sys

    from dbat.consts import AffFlag, RoomFlag
    from dbat.legacy.text import TextReader
    from dbat.util.log import set_logfile

    log = io.StringIO()
    set_logfile(log)
    try:
        reader = TextReader("lib/world/wld/30.wld", "")
        assert reader.flags(RoomFlag, [1, 0, 0, 1 << 31], "room #3001") == RoomFlag.DARK
        assert reader.flags(RoomFlag, [0, 0, 0, 1 << 30], "room #3002") == RoomFlag(0)
        assert reader.flags(AffFlag, [0, 0, 0, 1 << 30], "room #3002") == AffFlag(0)
        assert reader.flags(AffFlag, [2], "room #3003") == AffFlag.from_bit(1)
    finally:
        set_logfile(sys.stderr)
    lines = log.getvalue().splitlines()
    assert len(lines) == 2
    unnamed = f"{1 << 127:#x}"
    assert lines[0].endswith(f"30.wld: room #3001 has RoomFlag bits the game doesn't name ({unnamed}), dropped")
    assert "room #3002 has AffFlag bits" in lines[1]

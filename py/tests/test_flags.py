"""dbat.flags, dbat.NameTable and the flag families against flags.jsonl (written by the C++: a family is named
there by its C++ name, room_flag, which is RoomFlag here)."""

from __future__ import annotations

import pytest

import dbat.consts
from dbat.consts import (
    AdminLevel,
    Apply,
    AssemblyType,
    AuraColor,
    ConnectionState,
    CreationMethod,
    Direction,
    EyeColor,
    HairColor,
    HairLength,
    HairStyle,
    History,
    ItemType,
    Liquid,
    Material,
    Position,
    Sector,
    Sex,
    Size,
    SkinColor,
    Song,
    WeaponType,
    WearSlot,
    WieldEase,
)
from dbat.flags import GameFlag
from dbat.name_table import NameTable, type_name
from golden import Case, cases, fixture, text


def family(name: str) -> type[GameFlag]:
    found = getattr(dbat.consts, "".join(p.capitalize() for p in name.split("_")))
    assert isinstance(found, type) and issubclass(found, GameFlag)
    return found


FLAG_TABLES = {"room_bits": "RoomFlag", "equipment_types": "BodyPart"}  # the C++'s tables, now a family's labels()
ADDED = {
    "RoomFlag": ("SAVE",),
    "ZoneFlag": ("SPACE_MAP",),
}  # flags the Python added at the end of a family: the C++ had none


ENUM_TABLES = {
    "dirs": Direction.labels(),
    "abbr_dirs": NameTable([d.abbr for d in Direction]),
    "position_types": Position.labels(),
    "genders": Sex.labels(),
    "size_names": Size.labels(),
    "sector_types": Sector.labels(),
    "item_types": ItemType.labels(),
    "wear_where": NameTable([w.shown for w in WearSlot]),
    "apply_types": Apply.labels(),
    "material_names": Material.labels(),
    "drinks": Liquid.labels(),
    "drinknames": NameTable([q.word for q in Liquid]),
    "color_liquid": NameTable([q.color for q in Liquid]),
    "weapon_type": WeaponType.labels(),
    "AssemblyTypes": AssemblyType.labels(),
    "wield_names": WieldEase.labels(),
    "eye_types": EyeColor.labels(),
    "hairl_types": HairLength.labels(),
    "FHA_types": NameTable([h.feature for h in HairLength]),
    "hairc_types": HairColor.labels(),
    "hairs_types": HairStyle.labels(),
    "skin_types": SkinColor.labels(),
    "aura_types": AuraColor.labels(),
    "song_types": NameTable(["\n", *(s.label for s in Song), "\n"]),
    "connected_types": ConnectionState.labels(),
    "history_types": History.labels(),
    "creation_methods": CreationMethod.labels(),
    "admin_level_names": NameTable([a.label for a in AdminLevel]),
}  # the C++'s tables, now a GameEnum family's data


def table(name: str) -> NameTable:
    if name in ENUM_TABLES:
        return ENUM_TABLES[name]
    if name in FLAG_TABLES:
        return family_named(FLAG_TABLES[name]).labels()
    found = getattr(dbat.consts, name)
    assert isinstance(found, NameTable)
    return found


def family_named(name: str) -> type[GameFlag]:
    found = getattr(dbat.consts, name)
    assert isinstance(found, type) and issubclass(found, GameFlag)
    return found


def bit(f: GameFlag | None) -> int | None:
    return None if f is None else f.bit


def expected_at(case: Case, names: NameTable, i: int) -> object:
    """What the C++ gave, but "UNDEFINED" past either end of the table (W160, the quirks plan): the C++ read its "\\n"
    end marker, or memory past it, and type_name() a negative type as the first name."""
    return case.r if 0 <= i < len(names) else fixture("UNDEFINED")


def added(name: str) -> tuple[str, ...]:
    """The flags the Python added to a family, by the family's C++ name (room_flag) or its table's (room_bits)."""
    return ADDED.get(FLAG_TABLES.get(name, "".join(p.capitalize() for p in name.split("_"))), ())


def without_added(name: str, v: GameFlag) -> GameFlag:
    for label in added(name):
        found = v.by_label(label)
        assert found is not None
        v &= ~found
    return v


def an_added_bit(case: Case) -> bool:
    """A case asking about a bit past the C++'s end that the Python's added flags now hold."""
    if not added(case.a[0]) or case.f not in ("flag_from_index", "name_table", "type_name"):
        return False
    fam = family_named(FLAG_TABLES[case.a[0]]) if case.a[0] in FLAG_TABLES else family(case.a[0])
    return any(bit(fam.by_label(label)) == case.a[1] for label in added(case.a[0]))


@pytest.mark.parametrize("case", list(cases("flags")), ids=lambda c: c.where)
def test_flags(case: Case) -> None:
    if an_added_bit(case):
        return  # the flag's own: test_save_rooms.py
    match case.f:
        case "flag_count":
            assert family(case.a[0]).count() == case.r + len(added(case.a[0]))
        case "flag_name":
            names = family(case.a[0]).labels()
            assert fixture(names[case.a[1]]) == expected_at(case, names, case.a[1])
        case "flag_names":
            v = without_added(case.a[0], family(case.a[0]).from_words(case.a[1]))
            assert fixture(v.label_list() or "None ") == case.r
        case "flag_mask_names":
            v = family(case.a[0]).from_words(case.a[1])  # "None " only with no bit at all (one may have no label)
            assert fixture(v.mask_label_list() if v.word(0) else "None ") == case.r
        case "flags":  # every one of the family's flags that's set (a gap is none, K27)
            fam = family(case.a[0])
            v = without_added(case.a[0], fam.from_words(case.a[1]))
            assert [i for i in range(fam.count()) if v.has_bit(i)] == case.r
        case "flag_by_name":
            assert bit(family(case.a[0]).by_label(text(case.a[1]))) == case.r
        case "flag_from_index":
            assert bit(family(case.a[0]).from_bit(case.a[1])) == case.r
        case "name_table":
            names = table(case.a[0])
            assert fixture(names[case.a[1]]) == expected_at(case, names, case.a[1])
        case "type_name":
            names = table(case.a[0])
            assert fixture(type_name(names, case.a[1])) == expected_at(case, names, case.a[1])
        case _:
            pytest.fail(f"no test for {case.f}")


def test_a_value_is_one_familys() -> None:
    from dbat.consts import ExitFlag, RoomFlag

    s = RoomFlag.DARK | RoomFlag.INDOORS
    assert RoomFlag.INDOORS in s and RoomFlag.DEATH not in s
    with pytest.raises(TypeError):
        _ = ExitFlag.ISDOOR in s  # pyright: ignore[reportOperatorIssue]
    s |= RoomFlag.DEATH
    s &= ~RoomFlag.DARK
    assert list(s) == [RoomFlag.DEATH, RoomFlag.INDOORS]
    t = s & ~RoomFlag.DEATH  # values are immutable: s keeps DEATH
    assert RoomFlag.DEATH in s and RoomFlag.DEATH not in t
    assert RoomFlag.from_words(s.words()) == s


def test_a_gap_bit_does_not_exist() -> None:
    from dbat.consts import MobTrig

    assert MobTrig.from_bit(18) is None  # MobTrig has no 18 (K27)
    assert not MobTrig.from_words([1 << 18]).has_bit(18)
    assert MobTrig.unnamed([1 << 18 | 1]) == 1 << 18
    assert MobTrig.by_label("UNUSED") is None  # the gap's label in the labels by number names nothing


def test_vnums() -> None:
    from dbat.vnum import mob_vnum, raw_or_none, room_vnum, vnum_or_none, vnum_range

    assert room_vnum(3001) == room_vnum(3001)
    assert room_vnum(3001) != mob_vnum(3001)
    assert room_vnum(1) < room_vnum(2)
    with pytest.raises(TypeError):
        _ = room_vnum(1) < mob_vnum(2)  # pyright: ignore
    assert vnum_or_none(room_vnum, -1) is None
    assert raw_or_none(vnum_or_none(room_vnum, 5)) == 5
    assert vnum_range(10, 20).holds(room_vnum(15))
    assert f"[{room_vnum(42):5}]" == "[   42]"

"""dbat.flags, dbat.name_table and the flag families against flags.jsonl (written by the C++: a family is named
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
from dbat.name_table import name_table, type_name
from golden import Case, cases, fixture, text


def family(name: str) -> type[GameFlag]:
    found = getattr(dbat.consts, "".join(p.capitalize() for p in name.split("_")))
    assert isinstance(found, type) and issubclass(found, GameFlag)
    return found


FLAG_TABLES = {"room_bits": "RoomFlag", "equipment_types": "BodyPart"}  # the C++'s tables, now a family's labels()


ENUM_TABLES = {
    "dirs": Direction.labels(),
    "abbr_dirs": name_table([d.abbr for d in Direction]),
    "position_types": Position.labels(),
    "genders": Sex.labels(),
    "size_names": Size.labels(),
    "sector_types": Sector.labels(),
    "item_types": ItemType.labels(),
    "wear_where": name_table([w.shown for w in WearSlot]),
    "apply_types": Apply.labels(),
    "material_names": Material.labels(),
    "drinks": Liquid.labels(),
    "drinknames": name_table([q.word for q in Liquid]),
    "color_liquid": name_table([q.color for q in Liquid]),
    "weapon_type": WeaponType.labels(),
    "AssemblyTypes": AssemblyType.labels(),
    "wield_names": WieldEase.labels(),
    "eye_types": EyeColor.labels(),
    "hairl_types": HairLength.labels(),
    "FHA_types": name_table([h.feature for h in HairLength]),
    "hairc_types": HairColor.labels(),
    "hairs_types": HairStyle.labels(),
    "skin_types": SkinColor.labels(),
    "aura_types": AuraColor.labels(),
    "song_types": name_table(["\n", *(s.label for s in Song), "\n"]),
    "connected_types": ConnectionState.labels(),
    "history_types": History.labels(),
    "creation_methods": CreationMethod.labels(),
    "admin_level_names": name_table([a.label for a in AdminLevel]),
}  # the C++'s tables, now a GameEnum family's data


def table(name: str) -> name_table:
    if name in ENUM_TABLES:
        return ENUM_TABLES[name]
    if name in FLAG_TABLES:
        return family_named(FLAG_TABLES[name]).labels()
    found = getattr(dbat.consts, name)
    assert isinstance(found, name_table)
    return found


def family_named(name: str) -> type[GameFlag]:
    found = getattr(dbat.consts, name)
    assert isinstance(found, type) and issubclass(found, GameFlag)
    return found


def bit(f: GameFlag | None) -> int | None:
    return None if f is None else f.bit


@pytest.mark.parametrize("case", list(cases("flags")), ids=lambda c: c.where)
def test_flags(case: Case) -> None:
    match case.f:
        case "flag_count":
            assert family(case.a[0]).count() == case.r
        case "flag_name":
            assert fixture(family(case.a[0]).labels()[case.a[1]]) == case.r
        case "flag_names":
            assert fixture(family(case.a[0]).from_words(case.a[1]).label_list() or "None ") == case.r
        case "flag_mask_names":
            v = family(case.a[0]).from_words(case.a[1])  # "None " only with no bit at all (one may have no label)
            assert fixture(v.mask_label_list() if v.word(0) else "None ") == case.r
        case "flags":  # every one of the family's bits that's set, a gap's too
            fam = family(case.a[0])
            v = fam.from_words(case.a[1])
            assert [i for i in range(fam.count()) if v.has_bit(i)] == case.r
        case "flag_by_name":
            assert bit(family(case.a[0]).by_label(text(case.a[1]))) == case.r
        case "flag_from_index":
            assert bit(family(case.a[0]).from_bit(case.a[1])) == case.r
        case "name_table":
            assert fixture(table(case.a[0])[case.a[1]]) == case.r
        case "type_name":
            assert fixture(type_name(table(case.a[0]), case.a[1])) == case.r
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


def test_a_gap_bit_is_held() -> None:
    from dbat.consts import MobTrig

    gap = MobTrig.from_bit(18)  # MobTrig has no 18, but a file can set it
    assert gap is not None and gap.bit == 18 and gap.name is None
    assert MobTrig.from_words([1 << 18]).has_bit(18)


def test_vnums() -> None:
    from dbat.util.formatting import str_format
    from dbat.vnum import mob_vnum, raw_or_none, room_vnum, vnum_or_none, vnum_range

    assert room_vnum(3001) == room_vnum(3001)
    assert room_vnum(3001) != mob_vnum(3001)
    assert room_vnum(1) < room_vnum(2)
    with pytest.raises(TypeError):
        _ = room_vnum(1) < mob_vnum(2)  # pyright: ignore
    assert vnum_or_none(room_vnum, -1) is None
    assert raw_or_none(vnum_or_none(room_vnum, 5)) == 5
    assert vnum_range(10, 20).holds(room_vnum(15))
    assert str_format("[{:5d}]", room_vnum(42)) == "[   42]"

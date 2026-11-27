"""dbat.flag_set, dbat.name_table and the generated flag families against flags.jsonl."""

from __future__ import annotations

import pytest

import dbat.consts
from dbat.flag_set import (
    flag_by_name,
    flag_count,
    flag_family,
    flag_from_index,
    flag_mask_names,
    flag_name,
    flag_names,
    flag_set,
)
from dbat.name_table import name_table, type_name
from golden import Case, cases, fixture, text


def family(name: str) -> type[flag_family]:
    found = getattr(dbat.consts, name)
    assert isinstance(found, type) and issubclass(found, flag_family)
    return found


def table(name: str) -> name_table:
    found = getattr(dbat.consts, name)
    assert isinstance(found, name_table)
    return found


def index(f: flag_family | None) -> int | None:
    return None if f is None else int(f)


@pytest.mark.parametrize("case", list(cases("flags")), ids=lambda c: c.where)
def test_flags(case: Case) -> None:
    match case.f:
        case "flag_count":
            assert flag_count(family(case.a[0])) == case.r
        case "flag_name":
            assert fixture(flag_name(family(case.a[0])(case.a[1]))) == case.r
        case "flag_names":
            assert fixture(flag_names(flag_set.from_words(family(case.a[0]), case.a[1]))) == case.r
        case "flag_mask_names":
            assert fixture(flag_mask_names(flag_set.from_words(family(case.a[0]), case.a[1]))) == case.r
        case "flags":
            assert [int(f) for f in flag_set.from_words(family(case.a[0]), case.a[1]).flags()] == case.r
        case "flag_by_name":
            assert index(flag_by_name(family(case.a[0]), text(case.a[1]))) == case.r
        case "flag_from_index":
            assert index(flag_from_index(family(case.a[0]), case.a[1])) == case.r
        case "name_table":
            assert fixture(table(case.a[0])[case.a[1]]) == case.r
        case "type_name":
            assert fixture(type_name(table(case.a[0]), case.a[1])) == case.r
        case _:
            pytest.fail(f"no test for {case.f}")


def test_a_set_is_one_familys() -> None:
    from dbat.consts import exit_flag, room_flag

    s = room_flag.dark | room_flag.indoors
    assert s.test(room_flag.indoors) and not s.test(room_flag.death)
    with pytest.raises(TypeError):
        s.test(exit_flag.isdoor)  # type: ignore[arg-type]
    s |= room_flag.death
    s -= room_flag.dark
    assert list(s.flags()) == [room_flag.death, room_flag.indoors]
    t = s.copy()
    t.reset(room_flag.death)
    assert s.test(room_flag.death) and not t.test(room_flag.death)
    assert flag_set.from_words(room_flag, s.words()) == s


def test_any_number_is_a_member() -> None:
    from dbat.consts import mob_trig

    gap = mob_trig(18)  # mob_trig has no 18, but C++ can hold one
    assert int(gap) == 18 and gap.name == "mob_trig(18)" and mob_trig(18) is gap
    assert list(flag_set.from_words(mob_trig, [1 << 18]).flags()) == [gap]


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

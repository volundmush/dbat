"""The golden fixtures are present and well formed. The tests of each function use them; this only checks the files."""

from __future__ import annotations

from collections import Counter

import pytest

from golden import AREAS, GOLDEN, cases

EXPECTED_FUNCTIONS = {
    "rng": {"circle_random", "rand_number", "large_rand", "dice", "axion_dice", "roll_aff_duration"},
    "cint": {
        "div_int",
        "mod_int",
        "div_int64",
        "mod_int64",
        "int64_to_int",
        "int_to_unsigned",
        "int64_to_uint64",
        "int_to_char",
        "add_u32",
        "sub_u32",
        "mul_u32",
        "double_to_int",
        "double_to_int64",
        "int64_via_double",
        "int64_times_double_to_int64",
    },
    "args": {"take_arg", "take_word", "take_quoted", "skip_spaces", "is_fill_word", "is_reserved_word"},
    "colour": {"colourize"},
    "flags": {
        "flag_count",
        "flag_name",
        "flag_names",
        "flag_mask_names",
        "flags",
        "flag_by_name",
        "flag_from_index",
        "name_table",
        "type_name",
    },
    "dg": {"lex"},
    "commands": {"cmd_info"},
    "io": {
        "scan_ints",
        "scan_range",
        "fields",
        "scan_float",
        "ascii_flags",
        "raw_lines",
        "lines",
        "tilde_strings",
        "peek_line_bytes",
        "cursor",
        "fgets_pieces",
        "read_index",
        "player_file",
    },
}


@pytest.mark.parametrize("area", AREAS)
def test_area_loads(area: str) -> None:
    assert (GOLDEN / f"{area}.jsonl").is_file(), "run tools/golden.sh"
    loaded = list(cases(area))
    assert loaded, f"{area}.jsonl is empty"
    for case in loaded:
        assert isinstance(case.a, list), case.where


@pytest.mark.parametrize("area", sorted(EXPECTED_FUNCTIONS))
def test_area_functions(area: str) -> None:
    seen = Counter(c.f for c in cases(area))
    assert set(seen) == EXPECTED_FUNCTIONS[area]


def test_rng_calls_carry_the_seed() -> None:
    for case in cases("rng"):
        if case.f != "circle_random":
            assert isinstance(case.extra.get("seed"), int), case.where


def test_strings_are_bytes() -> None:
    for case in cases("colour"):
        text = case.a[0]
        assert isinstance(text, str)
        assert all(ord(ch) < 256 for ch in text), case.where

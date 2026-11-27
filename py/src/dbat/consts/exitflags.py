"""Generated from dbat/consts/exitflags.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.flag_set import flag_family, flag_traits
from dbat.name_table import name_table

__all__ = ["exit_bits", "exit_flag"]

exit_bits: Final = name_table(
    (
        "DOOR",
        "CLOSED",
        "LOCKED",
        "PICKPROOF",
        "SECRET",
    )
)


class exit_flag(flag_family):
    isdoor = 0
    closed = 1
    locked = 2
    pickproof = 3
    secret = 4
    count_ = 5


flag_traits(exit_flag, exit_bits)

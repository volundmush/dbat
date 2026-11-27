"""Generated from dbat/consts/sex.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.name_table import name_table

__all__ = ["NUM_SEX", "SEX_FEMALE", "SEX_MALE", "SEX_NEUTRAL", "genders"]

SEX_NEUTRAL: Final = 0
SEX_MALE: Final = 1
SEX_FEMALE: Final = 2
NUM_SEX: Final = 3
genders: Final = name_table(
    (
        "neutral",
        "male",
        "female",
    )
)

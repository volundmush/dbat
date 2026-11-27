"""Generated from dbat/consts/time.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.name_table import name_table

__all__ = ["NUM_MONTHS", "NUM_WEEK_DAYS", "month_name", "weekdays"]

NUM_WEEK_DAYS: Final = 7
NUM_MONTHS: Final = 12
weekdays: Final = name_table(
    (
        "Sunday",
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
    )
)
month_name: Final = name_table(
    (
        "Month of January",
        "Month of February",
        "Month of March",
        "Month of April",
        "Month of May",
        "Month of June",
        "Month of July",
        "Month of August",
        "Month of September",
        "Month of October",
        "Month of November",
        "Month of December",
    )
)

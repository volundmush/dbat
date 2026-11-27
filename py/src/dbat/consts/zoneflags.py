"""Generated from dbat/consts/zoneflags.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.flag_set import flag_family, flag_traits
from dbat.name_table import name_table

__all__ = ["zone_bits", "zone_flag"]

zone_bits: Final = name_table(
    (
        "CLOSED",
        "NO_IMMORT",
        "QUEST",
        "DBALL_LOAD",
        "SPARE2",
        "SPARE3",
        "SPARE4",
        "SPARE5",
        "SPARE6",
        "SPARE7",
        "SPARE8",
        "SPARE9",
        "SPARE10",
        "SPARE11",
        "SPARE12",
        "SPARE13",
        "SPARE14",
        "SPARE15",
        "SPARE16",
        "SPARE17",
        "SPARE18",
        "SPARE19",
        "SPARE20",
        "SPARE21",
        "SPARE22",
        "SPARE23",
        "SPARE24",
        "SPARE25",
        "SPARE26",
        "SPARE27",
        "SPARE28",
        "SPARE29",
        "SPARE30",
        "SPARE31",
        "SPARE32",
        "SPARE33",
    )
)


class zone_flag(flag_family):
    closed = 0
    noimmort = 1
    quest = 2
    dballs = 3
    spare2 = 4
    spare3 = 5
    spare4 = 6
    spare5 = 7
    spare6 = 8
    spare7 = 9
    spare8 = 10
    spare9 = 11
    spare10 = 12
    spare11 = 13
    spare12 = 14
    spare13 = 15
    spare14 = 16
    spare15 = 17
    spare16 = 18
    spare17 = 19
    spare18 = 20
    spare19 = 21
    spare20 = 22
    spare21 = 23
    spare22 = 24
    spare23 = 25
    spare24 = 26
    spare25 = 27
    spare26 = 28
    spare27 = 29
    spare28 = 30
    spare29 = 31
    spare30 = 32
    spare31 = 33
    spare32 = 34
    spare33 = 35
    count_ = 36


flag_traits(zone_flag, zone_bits)

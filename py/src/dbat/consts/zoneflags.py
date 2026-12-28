"""The C++'s dbat/consts/zoneflags.hpp: the flag families are dbat.flags.GameFlag classes (PORT_HISTORY.md §8.5)."""

from __future__ import annotations

from dbat.flags import GameFlag

__all__ = ["ZoneFlag"]


class ZoneFlag(GameFlag):
    """dbat/consts/zoneflags.hpp"""

    CLOSED = 0, "CLOSED", ""
    NOIMMORT = 1, "NO_IMMORT", ""
    QUEST = 2, "QUEST", ""
    DBALLS = 3, "DBALL_LOAD", ""
    SPARE2 = 4, "SPARE2", ""
    SPARE3 = 5, "SPARE3", ""
    SPARE4 = 6, "SPARE4", ""
    SPARE5 = 7, "SPARE5", ""
    SPARE6 = 8, "SPARE6", ""
    SPARE7 = 9, "SPARE7", ""
    SPARE8 = 10, "SPARE8", ""
    SPARE9 = 11, "SPARE9", ""
    SPARE10 = 12, "SPARE10", ""
    SPARE11 = 13, "SPARE11", ""
    SPARE12 = 14, "SPARE12", ""
    SPARE13 = 15, "SPARE13", ""
    SPARE14 = 16, "SPARE14", ""
    SPARE15 = 17, "SPARE15", ""
    SPARE16 = 18, "SPARE16", ""
    SPARE17 = 19, "SPARE17", ""
    SPARE18 = 20, "SPARE18", ""
    SPARE19 = 21, "SPARE19", ""
    SPARE20 = 22, "SPARE20", ""
    SPARE21 = 23, "SPARE21", ""
    SPARE22 = 24, "SPARE22", ""
    SPARE23 = 25, "SPARE23", ""
    SPARE24 = 26, "SPARE24", ""
    SPARE25 = 27, "SPARE25", ""
    SPARE26 = 28, "SPARE26", ""
    SPARE27 = 29, "SPARE27", ""
    SPARE28 = 30, "SPARE28", ""
    SPARE29 = 31, "SPARE29", ""
    SPARE30 = 32, "SPARE30", ""
    SPARE31 = 33, "SPARE31", ""
    SPARE32 = 34, "SPARE32", ""
    SPARE33 = 35, "SPARE33", ""
    SPACE_MAP = 36, "SPACE_MAP", "Where look shows the radar in place of the map (the Python's own)"

"""Generated from dbat/consts/history.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.name_table import name_table

__all__ = [
    "HIST_ALL",
    "HIST_AUCTION",
    "HIST_GOSSIP",
    "HIST_GRATS",
    "HIST_HOLLER",
    "HIST_SAY",
    "HIST_SHOUT",
    "HIST_SNET",
    "HIST_TELL",
    "HIST_WIZNET",
    "NUM_HIST",
    "history_types",
]

HIST_ALL: Final = 0
HIST_SAY: Final = 1
HIST_GOSSIP: Final = 2
HIST_WIZNET: Final = 3
HIST_TELL: Final = 4
HIST_SHOUT: Final = 5
HIST_GRATS: Final = 6
HIST_HOLLER: Final = 7
HIST_AUCTION: Final = 8
HIST_SNET: Final = 9
NUM_HIST: Final = 10
history_types: Final = name_table(
    (
        "all",
        "say",
        "ooc",
        "wiznet",
        "tell",
        "shout",
        "grats",
        "holler",
        "newbie",
        "snet",
    )
)

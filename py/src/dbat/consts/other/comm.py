"""Generated from dbat/comm.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.c_enum import c_enum

__all__ = [
    "COPYOVER_FILE",
    "MAX_CONNECTIONS_PER_IP",
    "MAX_QUEUED_INPUT",
    "NUM_RESERVED_DESCS",
    "PAGE_WIDTH",
    "act_option",
    "act_to",
]

NUM_RESERVED_DESCS: Final = 8
MAX_CONNECTIONS_PER_IP: Final = 10
MAX_QUEUED_INPUT: Final = 100
COPYOVER_FILE: Final = "copyover.dat"


class act_to(c_enum):
    room = 1
    vict = 2
    notvict = 3
    actor = 4
    gmote = 5


class act_option(c_enum):
    even_asleep = 0
    no_trig = 1
    sneak_resist = 2
    hide_resist = 3


PAGE_WIDTH: Final = 79

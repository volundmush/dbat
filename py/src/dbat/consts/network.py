"""The C++'s dbat/comm.hpp."""

from __future__ import annotations

from typing import Final

__all__ = ["COPYOVER_FILE", "MAX_CONNECTIONS_PER_IP", "MAX_QUEUED_INPUT", "NUM_RESERVED_DESCS", "PAGE_WIDTH"]


NUM_RESERVED_DESCS: Final = 8
MAX_CONNECTIONS_PER_IP: Final = 10
MAX_QUEUED_INPUT: Final = 100
COPYOVER_FILE: Final = "copyover.dat"


PAGE_WIDTH: Final = 79

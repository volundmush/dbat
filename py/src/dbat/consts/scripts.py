"""Constants of DG scripts and their editor: the C++'s dbat/dg_olc.hpp, dbat/dg_scripts.hpp."""

from __future__ import annotations

from typing import Final

from dbat.name_table import NameTable

__all__ = ["DG_SCRIPT_VERSION", "MAX_DG_VAR_LENGTH", "NUM_TRIG_TYPE_FLAGS", "PULSE_DG_SCRIPT", "dg_door_fields"]


NUM_TRIG_TYPE_FLAGS: Final = 20


DG_SCRIPT_VERSION: Final = "DG Scripts 1.0.14"
PULSE_DG_SCRIPT: Final = 130
MAX_DG_VAR_LENGTH: Final = 16383
dg_door_fields: Final = NameTable(
    (
        "purge",
        "description",
        "flags",
        "key",
        "name",
        "room",
    )
)

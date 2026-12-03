"""The C++'s dbat/dg_scripts.hpp."""

from __future__ import annotations

from typing import Final

from dbat.name_table import name_table

__all__ = ["DG_SCRIPT_VERSION", "MAX_DG_VAR_LENGTH", "PULSE_DG_SCRIPT", "dg_door_fields"]

DG_SCRIPT_VERSION: Final = "DG Scripts 1.0.14"
PULSE_DG_SCRIPT: Final = 130
MAX_DG_VAR_LENGTH: Final = 16383
dg_door_fields: Final = name_table(
    (
        "purge",
        "description",
        "flags",
        "key",
        "name",
        "room",
    )
)

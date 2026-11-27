"""Generated from dbat/dg_scripts.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.name_table import name_table

__all__ = ["MAX_DG_VAR_LENGTH", "NUM_DOOR_FIELDS", "PULSE_DG_SCRIPT", "dg_door_fields"]

PULSE_DG_SCRIPT: Final = 130
MAX_DG_VAR_LENGTH: Final = 16383
NUM_DOOR_FIELDS: Final = 6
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

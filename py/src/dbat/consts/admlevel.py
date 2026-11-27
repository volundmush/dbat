"""Generated from dbat/consts/admlevel.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.name_table import name_table

__all__ = [
    "ADMLVL_BUILDER",
    "ADMLVL_GOD",
    "ADMLVL_GRGOD",
    "ADMLVL_IMMORT",
    "ADMLVL_IMPL",
    "ADMLVL_NONE",
    "ADMLVL_VICE",
    "admin_level_names",
]

ADMLVL_NONE: Final = 0
ADMLVL_IMMORT: Final = 1
ADMLVL_BUILDER: Final = 2
ADMLVL_GOD: Final = 3
ADMLVL_VICE: Final = 4
ADMLVL_GRGOD: Final = 5
ADMLVL_IMPL: Final = 6
admin_level_names: Final = name_table(
    (
        "Mortal",
        "Enforcer",
        "1st C. Enforcer",
        "High Enforcer",
        "Vice-Admin",
        "Admin",
        "Implementor",
    )
)

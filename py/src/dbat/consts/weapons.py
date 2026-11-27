"""Generated from dbat/consts/weapons.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.name_table import name_table

__all__ = [
    "CRIT_X2",
    "CRIT_X3",
    "CRIT_X4",
    "MAX_ARMOR_TYPES",
    "MAX_CRIT_TYPE",
    "MAX_WEAPON_TYPES",
    "NUM_CRIT_TYPES",
    "NUM_WIELD_NAMES",
    "WIELD_LIGHT",
    "WIELD_NONE",
    "WIELD_ONEHAND",
    "WIELD_TWOHAND",
    "armor_type",
    "crit_type",
    "weapon_type",
    "wield_names",
]

WIELD_NONE: Final = 0
WIELD_LIGHT: Final = 1
WIELD_ONEHAND: Final = 2
WIELD_TWOHAND: Final = 3
MAX_WEAPON_TYPES: Final = 26
CRIT_X2: Final = 0
CRIT_X3: Final = 1
CRIT_X4: Final = 2
MAX_CRIT_TYPE: Final = 2
NUM_CRIT_TYPES: Final = 3
MAX_ARMOR_TYPES: Final = 5
NUM_WIELD_NAMES: Final = 4
weapon_type: Final = name_table(
    (
        "undefined",
        "unarmed",
        "dagger",
        "mace",
        "sickle",
        "spear",
        "staff",
        "crossbow",
        "longbow",
        "shortbow",
        "sling",
        "shuriken",
        "hammer",
        "lance",
        "flail",
        "longsword",
        "shortsword",
        "greatsword",
        "rapier",
        "scimitar",
        "polearm",
        "club",
        "bastard sword",
        "monk weapon",
        "double weapon",
        "axe",
        "whip",
    )
)
armor_type: Final = name_table(
    (
        "Undefined",
        "Light",
        "Medium",
        "Heavy",
        "Shield",
    )
)
wield_names: Final = name_table(
    (
        "if you were bigger",
        "with ease",
        "one-handed",
        "two-handed",
    )
)
crit_type: Final = name_table(
    (
        "x2",
        "x3",
        "x4",
    )
)

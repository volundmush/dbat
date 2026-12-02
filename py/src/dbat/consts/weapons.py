"""The kinds of weapon, and how they're held."""

from __future__ import annotations

from typing import Final

from dbat.game_enum import GameEnum
from dbat.name_table import name_table

__all__ = [
    "CRIT_X2",
    "CRIT_X3",
    "CRIT_X4",
    "MAX_ARMOR_TYPES",
    "MAX_CRIT_TYPE",
    "NUM_CRIT_TYPES",
    "WeaponType",
    "WieldEase",
    "armor_type",
    "crit_type",
]

CRIT_X2: Final = 0
CRIT_X3: Final = 1
CRIT_X4: Final = 2
MAX_CRIT_TYPE: Final = 2
NUM_CRIT_TYPES: Final = 3
MAX_ARMOR_TYPES: Final = 5
armor_type: Final = name_table(
    (
        "Undefined",
        "Light",
        "Medium",
        "Heavy",
        "Shield",
    )
)
crit_type: Final = name_table(
    (
        "x2",
        "x3",
        "x4",
    )
)


class WeaponType(GameEnum):
    """A kind of weapon, the number in its values (Object.weapon_type()). A member is `NAME = id, label`."""

    UNDEFINED = 0, "undefined"
    UNARMED = 1, "unarmed"
    DAGGER = 2, "dagger"
    MACE = 3, "mace"
    SICKLE = 4, "sickle"
    SPEAR = 5, "spear"
    STAFF = 6, "staff"
    CROSSBOW = 7, "crossbow"
    LONGBOW = 8, "longbow"
    SHORTBOW = 9, "shortbow"
    SLING = 10, "sling"
    THROWN = 11, "shuriken"
    HAMMER = 12, "hammer"
    LANCE = 13, "lance"
    FLAIL = 14, "flail"
    LONGSWORD = 15, "longsword"
    SHORTSWORD = 16, "shortsword"
    GREATSWORD = 17, "greatsword"
    RAPIER = 18, "rapier"
    SCIMITAR = 19, "scimitar"
    POLEARM = 20, "polearm"
    CLUB = 21, "club"
    BASTARD_SWORD = 22, "bastard sword"
    MONK_WEAPON = 23, "monk weapon"
    DOUBLE_WEAPON = 24, "double weapon"
    AXE = 25, "axe"
    WHIP = 26, "whip"


class WieldEase(GameEnum):
    """How a weapon is held, by who holds it. A member is `NAME = id, label`."""

    NONE = 0, "if you were bigger"
    LIGHT = 1, "with ease"
    ONEHAND = 2, "one-handed"
    TWOHAND = 3, "two-handed"

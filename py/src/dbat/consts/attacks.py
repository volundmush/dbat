"""Generated from dbat/consts/attacks.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.name_table import name_table

__all__ = [
    "NUM_ATTACK_NAMES",
    "TYPE_BITE",
    "TYPE_BLAST",
    "TYPE_BLUDGEON",
    "TYPE_CLAW",
    "TYPE_CRUSH",
    "TYPE_HIT",
    "TYPE_MAUL",
    "TYPE_PIERCE",
    "TYPE_POUND",
    "TYPE_PUNCH",
    "TYPE_SLASH",
    "TYPE_STAB",
    "TYPE_STING",
    "TYPE_SUFFERING",
    "TYPE_THRASH",
    "TYPE_WHIP",
    "attack_names",
    "attack_names_comp",
    "attack_skills",
]

NUM_ATTACK_NAMES: Final = 14
attack_names_comp: Final = name_table(
    (
        "Kamehameha",
        "Galik Gun",
        "Masenko",
        "Deathbeam",
        "Honoo",
        "Twin Slash",
        "Hell Flash",
        "Psychic Blast",
        "Crusher Ball",
        "Water Spikes",
        "Tribeam",
        "Star Breaker",
        "Seishou Enko",
        "Renzokou Energy Dan",
    )
)
attack_names: Final = name_table(
    (
        "kamehameha",
        "galik gun",
        "masenko",
        "deathbeam",
        "honoo",
        "twin slash",
        "hell flash",
        "psychic blast",
        "crusher ball",
        "water spikes",
        "tribeam",
        "star breaker",
        "seishou enko",
        "renzokou energy dan",
    )
)
attack_skills: Final = (464, 444, 441, 472, 476, 474, 488, 475, 485, 510, 482, 533, 528, 440)
TYPE_HIT: Final = 300
TYPE_STING: Final = 301
TYPE_WHIP: Final = 302
TYPE_SLASH: Final = 303
TYPE_BITE: Final = 304
TYPE_BLUDGEON: Final = 305
TYPE_CRUSH: Final = 306
TYPE_POUND: Final = 307
TYPE_CLAW: Final = 308
TYPE_MAUL: Final = 309
TYPE_THRASH: Final = 310
TYPE_PIERCE: Final = 311
TYPE_BLAST: Final = 312
TYPE_PUNCH: Final = 313
TYPE_STAB: Final = 314
TYPE_SUFFERING: Final = 399

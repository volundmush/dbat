"""Generated from dbat/consts/races.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.name_table import name_table

__all__ = [
    "NUM_RACES",
    "RACE_ANDROID",
    "RACE_ANIMAL",
    "RACE_ARLIAN",
    "RACE_BIO",
    "RACE_DEMON",
    "RACE_DRAGON",
    "RACE_HALFBREED",
    "RACE_HOSHIJIN",
    "RACE_HUMAN",
    "RACE_ICER",
    "RACE_KAI",
    "RACE_KANASSAN",
    "RACE_KONATSU",
    "RACE_MAJIN",
    "RACE_MECHANICAL",
    "RACE_MUTANT",
    "RACE_NAMEK",
    "RACE_OGRE",
    "RACE_SAIBA",
    "RACE_SAIYAN",
    "RACE_SERPENT",
    "RACE_SPIRIT",
    "RACE_TRUFFLE",
    "RACE_UNDEFINED",
    "RACE_YARDRATIAN",
    "pc_race_types",
    "race_abbrevs",
    "race_names",
]

RACE_UNDEFINED: Final = -1
RACE_HUMAN: Final = 0
RACE_SAIYAN: Final = 1
RACE_ICER: Final = 2
RACE_KONATSU: Final = 3
RACE_NAMEK: Final = 4
RACE_MUTANT: Final = 5
RACE_KANASSAN: Final = 6
RACE_HALFBREED: Final = 7
RACE_BIO: Final = 8
RACE_ANDROID: Final = 9
RACE_DEMON: Final = 10
RACE_MAJIN: Final = 11
RACE_KAI: Final = 12
RACE_TRUFFLE: Final = 13
RACE_HOSHIJIN: Final = 14
RACE_ANIMAL: Final = 15
RACE_SAIBA: Final = 16
RACE_SERPENT: Final = 17
RACE_OGRE: Final = 18
RACE_YARDRATIAN: Final = 19
RACE_ARLIAN: Final = 20
RACE_DRAGON: Final = 21
RACE_MECHANICAL: Final = 22
RACE_SPIRIT: Final = 23
NUM_RACES: Final = 24
race_names: Final = name_table(
    (
        "human",
        "saiyan",
        "icer",
        "konatsu",
        "namekian",
        "mutant",
        "kanassan",
        "halfbreed",
        "bioandroid",
        "android",
        "demon",
        "majin",
        "kai",
        "truffle",
        "hoshijin",
        "animal",
        "saiba",
        "serpent",
        "ogre",
        "yardratian",
        "arlian",
        "dragon",
        "mechanical",
        "spirit",
    )
)
pc_race_types: Final = name_table(
    (
        "Human",
        "Saiyan",
        "Icer",
        "Konatsu",
        "Namekian",
        "Mutant",
        "Kanassan",
        "Halfbreed",
        "Bioandroid",
        "Android",
        "Demon",
        "Majin",
        "Kai",
        "Truffle",
        "Hoshijin",
        "animal",
        "Saiba",
        "Serpent",
        "Ogre",
        "Yardratian",
        "Arlian",
        "Dragon",
        "mechanical",
        "Spirit",
    )
)
race_abbrevs: Final = name_table(
    (
        "Hum",
        "Sai",
        "Ice",
        "Kon",
        "Nam",
        "Mut",
        "Kan",
        "H-B",
        "Bio",
        "And",
        "Dem",
        "Maj",
        "Kai",
        "Tru",
        "Hos",
        "Ict",
        "Sab",
        "Ser",
        "Trl",
        "Dra",
        "Arl",
        "Mnd",
        "Mec",
        "Spi",
    )
)

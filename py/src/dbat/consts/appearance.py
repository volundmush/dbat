"""Generated from dbat/consts/appearance.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.name_table import name_table

__all__ = [
    "AURA_BLACK",
    "AURA_BLUE",
    "AURA_GREEN",
    "AURA_ORANGE",
    "AURA_PINK",
    "AURA_PURPLE",
    "AURA_RED",
    "AURA_WHITE",
    "AURA_YELLOW",
    "DISTFEA_EYE",
    "DISTFEA_HAIR",
    "DISTFEA_HEIGHT",
    "DISTFEA_SKIN",
    "DISTFEA_WEIGHT",
    "EYE_AMBER",
    "EYE_AQUA",
    "EYE_BLACK",
    "EYE_BLUE",
    "EYE_BROWN",
    "EYE_CRIMSON",
    "EYE_EMERALD",
    "EYE_GOLD",
    "EYE_GREEN",
    "EYE_PINK",
    "EYE_PURPLE",
    "EYE_RED",
    "EYE_UNDEFINED",
    "HAIRC_BLACK",
    "HAIRC_BLONDE",
    "HAIRC_BLUE",
    "HAIRC_BROWN",
    "HAIRC_CRIMSON",
    "HAIRC_GREEN",
    "HAIRC_GREY",
    "HAIRC_NONE",
    "HAIRC_ORANGE",
    "HAIRC_PINK",
    "HAIRC_PURPLE",
    "HAIRC_RED",
    "HAIRC_SILVER",
    "HAIRC_UNDEFINED",
    "HAIRC_WHITE",
    "HAIRL_BALD",
    "HAIRL_LONG",
    "HAIRL_MEDIUM",
    "HAIRL_RLONG",
    "HAIRL_SHORT",
    "HAIRL_UNDEFINED",
    "HAIRS_AFRO",
    "HAIRS_CREW",
    "HAIRS_CURLY",
    "HAIRS_DRED",
    "HAIRS_FADE",
    "HAIRS_FEATHERED",
    "HAIRS_MOHAWK",
    "HAIRS_NONE",
    "HAIRS_PLAIN",
    "HAIRS_PONYTAIL",
    "HAIRS_SPIKY",
    "HAIRS_UNDEFINED",
    "HAIRS_UNEVEN",
    "PHASE_BRAVERY",
    "PHASE_DOMINANCE",
    "PHASE_GUARDIAN",
    "PHASE_HATRED",
    "PHASE_LOVE",
    "PHASE_PURITY",
    "PHASE_STRENGTH",
    "SKIN_AQUA",
    "SKIN_BLACK",
    "SKIN_BLUE",
    "SKIN_GREEN",
    "SKIN_GREY",
    "SKIN_ORANGE",
    "SKIN_PINK",
    "SKIN_PURPLE",
    "SKIN_RED",
    "SKIN_TAN",
    "SKIN_UNDEFINED",
    "SKIN_WHITE",
    "SKIN_YELLOW",
    "FHA_types",
    "aura_types",
    "eye_types",
    "hairc_types",
    "hairl_types",
    "hairs_types",
    "skin_types",
]

DISTFEA_EYE: Final = 0
DISTFEA_HAIR: Final = 1
DISTFEA_SKIN: Final = 2
DISTFEA_HEIGHT: Final = 3
DISTFEA_WEIGHT: Final = 4
AURA_WHITE: Final = 0
AURA_BLUE: Final = 1
AURA_RED: Final = 2
AURA_GREEN: Final = 3
AURA_PINK: Final = 4
AURA_PURPLE: Final = 5
AURA_YELLOW: Final = 6
AURA_BLACK: Final = 7
AURA_ORANGE: Final = 8
EYE_UNDEFINED: Final = -1
EYE_BLUE: Final = 0
EYE_BLACK: Final = 1
EYE_GREEN: Final = 2
EYE_BROWN: Final = 3
EYE_RED: Final = 4
EYE_AQUA: Final = 5
EYE_PINK: Final = 6
EYE_PURPLE: Final = 7
EYE_CRIMSON: Final = 8
EYE_GOLD: Final = 9
EYE_AMBER: Final = 10
EYE_EMERALD: Final = 11
HAIRL_UNDEFINED: Final = -1
HAIRL_BALD: Final = 0
HAIRL_SHORT: Final = 1
HAIRL_MEDIUM: Final = 2
HAIRL_LONG: Final = 3
HAIRL_RLONG: Final = 4
HAIRC_UNDEFINED: Final = -1
HAIRC_NONE: Final = 0
HAIRC_BLACK: Final = 1
HAIRC_BROWN: Final = 2
HAIRC_BLONDE: Final = 3
HAIRC_GREY: Final = 4
HAIRC_RED: Final = 5
HAIRC_ORANGE: Final = 6
HAIRC_GREEN: Final = 7
HAIRC_BLUE: Final = 8
HAIRC_PINK: Final = 9
HAIRC_PURPLE: Final = 10
HAIRC_SILVER: Final = 11
HAIRC_CRIMSON: Final = 12
HAIRC_WHITE: Final = 13
HAIRS_UNDEFINED: Final = -1
HAIRS_NONE: Final = 0
HAIRS_PLAIN: Final = 1
HAIRS_MOHAWK: Final = 2
HAIRS_SPIKY: Final = 3
HAIRS_CURLY: Final = 4
HAIRS_UNEVEN: Final = 5
HAIRS_PONYTAIL: Final = 6
HAIRS_AFRO: Final = 7
HAIRS_FADE: Final = 8
HAIRS_CREW: Final = 9
HAIRS_FEATHERED: Final = 10
HAIRS_DRED: Final = 11
SKIN_UNDEFINED: Final = -1
SKIN_WHITE: Final = 0
SKIN_BLACK: Final = 1
SKIN_GREEN: Final = 2
SKIN_ORANGE: Final = 3
SKIN_YELLOW: Final = 4
SKIN_RED: Final = 5
SKIN_GREY: Final = 6
SKIN_BLUE: Final = 7
SKIN_AQUA: Final = 8
SKIN_PINK: Final = 9
SKIN_PURPLE: Final = 10
SKIN_TAN: Final = 11
PHASE_PURITY: Final = 0
PHASE_BRAVERY: Final = 1
PHASE_HATRED: Final = 2
PHASE_DOMINANCE: Final = 3
PHASE_GUARDIAN: Final = 4
PHASE_LOVE: Final = 5
PHASE_STRENGTH: Final = 6
hairl_types: Final = name_table(
    (
        "bald",
        "short",
        "medium",
        "long",
        "really long",
    )
)
eye_types: Final = name_table(
    (
        "blue",
        "black",
        "green",
        "brown",
        "red",
        "aqua",
        "pink",
        "purple",
        "crimson",
        "gold",
        "amber",
        "emerald",
    )
)
FHA_types: Final = name_table(
    (
        "stubby",
        "short",
        "medium",
        "long",
        "really long",
    )
)
hairc_types: Final = name_table(
    (
        "headed",
        "black",
        "brown",
        "blonde",
        "grey",
        "red",
        "orange",
        "green",
        "blue",
        "pink",
        "purple",
        "silver",
        "crimson",
        "white",
    )
)
hairs_types: Final = name_table(
    (
        "",
        "with a plain look",
        "in a mohawk",
        "with a spiky look",
        "with a curly look",
        "with an uneven look",
        "in a ponytail",
        "in an afro",
        "with a fade look",
        "in a crew cut",
        "with a feathered look",
        "in dred locks",
    )
)
skin_types: Final = name_table(
    (
        "white",
        "black",
        "green",
        "orange",
        "yellow",
        "red",
        "grey",
        "blue",
        "aqua",
        "pink",
        "purple",
        "tan",
    )
)
aura_types: Final = name_table(
    (
        "white",
        "blue",
        "red",
        "green",
        "pink",
        "purple",
        "yellow",
        "black",
        "orange",
    )
)

"""How a character looks."""

from __future__ import annotations

from dbat.game_enum import GameEnum

__all__ = ["AuraColor", "DistinguishingFeature", "EyeColor", "HairColor", "HairLength", "HairStyle", "SkinColor"]


class EyeColor(GameEnum):
    """An eye's color. A member is `NAME = id, label`."""

    BLUE = 0, "blue"
    BLACK = 1, "black"
    GREEN = 2, "green"
    BROWN = 3, "brown"
    RED = 4, "red"
    AQUA = 5, "aqua"
    PINK = 6, "pink"
    PURPLE = 7, "purple"
    CRIMSON = 8, "crimson"
    GOLD = 9, "gold"
    AMBER = 10, "amber"
    EMERALD = 11, "emerald"


class HairLength(GameEnum):
    """How long hair is, or horns, antennae or a forelock. A member is `NAME = id, label, feature`: feature is the
    word for those."""

    feature: str

    def __init__(self, id: int, label: str, feature: str) -> None:
        self.feature = feature

    BALD = 0, "bald", "stubby"
    SHORT = 1, "short", "short"
    MEDIUM = 2, "medium", "medium"
    LONG = 3, "long", "long"
    REALLY_LONG = 4, "really long", "really long"


class HairColor(GameEnum):
    """Hair's color, and that of a female Arlian's wings. A member is `NAME = id, label`."""

    NONE = 0, "headed"
    BLACK = 1, "black"
    BROWN = 2, "brown"
    BLONDE = 3, "blonde"
    GREY = 4, "grey"
    RED = 5, "red"
    ORANGE = 6, "orange"
    GREEN = 7, "green"
    BLUE = 8, "blue"
    PINK = 9, "pink"
    PURPLE = 10, "purple"
    SILVER = 11, "silver"
    CRIMSON = 12, "crimson"
    WHITE = 13, "white"


class HairStyle(GameEnum):
    """How hair is worn. A member is `NAME = id, label`."""

    NONE = 0, ""
    PLAIN = 1, "with a plain look"
    MOHAWK = 2, "in a mohawk"
    SPIKY = 3, "with a spiky look"
    CURLY = 4, "with a curly look"
    UNEVEN = 5, "with an uneven look"
    PONYTAIL = 6, "in a ponytail"
    AFRO = 7, "in an afro"
    FADE = 8, "with a fade look"
    CREW_CUT = 9, "in a crew cut"
    FEATHERED = 10, "with a feathered look"
    DREADLOCKS = 11, "in dred locks"


class SkinColor(GameEnum):
    """A skin's color. A member is `NAME = id, label`."""

    WHITE = 0, "white"
    BLACK = 1, "black"
    GREEN = 2, "green"
    ORANGE = 3, "orange"
    YELLOW = 4, "yellow"
    RED = 5, "red"
    GREY = 6, "grey"
    BLUE = 7, "blue"
    AQUA = 8, "aqua"
    PINK = 9, "pink"
    PURPLE = 10, "purple"
    TAN = 11, "tan"


class AuraColor(GameEnum):
    """An aura's color. A member is `NAME = id, label`."""

    WHITE = 0, "white"
    BLUE = 1, "blue"
    RED = 2, "red"
    GREEN = 3, "green"
    PINK = 4, "pink"
    PURPLE = 5, "purple"
    YELLOW = 6, "yellow"
    BLACK = 7, "black"
    ORANGE = 8, "orange"


class DistinguishingFeature(GameEnum):
    """What a stranger notices first."""

    EYE = 0, "eye"
    HAIR = 1, "hair"
    SKIN = 2, "skin"
    HEIGHT = 3, "height"
    WEIGHT = 4, "weight"

"""The ways of putting things together."""

from __future__ import annotations

from dbat.game_enum import GameEnum

__all__ = ["AssemblyType"]


class AssemblyType(GameEnum):
    """How a thing is put together. A member is `NAME = id, label`."""

    MAKE = 0, "Don't Use"
    BAKE = 1, "Don't Use"
    BREW = 2, "build"
    ASSEMBLE = 3, "Don't Use"
    CRAFT = 4, "Don't Use"
    FLETCH = 5, "Don't Use"
    KNIT = 6, "Don't Use"
    MIX = 7, "Don't Use"
    THATCH = 8, "Don't Use"
    WEAVE = 9, "Don't Use"
    FORGE = 10, "Don't Use"

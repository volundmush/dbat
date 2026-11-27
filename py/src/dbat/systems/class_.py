"""Classes and senseis, as libs/dbat/src/systems/class.cpp ("class" is a keyword, hence the "_"): so far the ages
loading a player uses."""

from __future__ import annotations

from dbat.structs import GameWorld, char_data
from dbat.util.rng import rand_number

__all__ = ["birth_age", "max_age"]


def birth_age(g: GameWorld, ch: char_data) -> int:
    return rand_number(g, 16, 18)


def max_age(ch: char_data) -> int:
    return 120

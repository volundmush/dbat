"""Characters, as libs/dbat/src/entities/characters.cpp: so far what loading mobs uses."""

from __future__ import annotations

from dbat.consts import POS_STANDING, SIZE_UNDEFINED
from dbat.entities.character_utils import (
    char_get_level,
    char_is_android,
    char_is_humanoid,
    char_is_icer,
    char_is_konatsu,
    char_is_majin,
    char_is_saiyan,
    char_is_truffle,
)
from dbat.structs import GameWorld, char_data
from dbat.util.rng import rand_number
from dbat.value_semantics import reset

__all__ = ["clear_char", "mob_stats"]


def clear_char(ch: char_data) -> None:
    """ch with each field's initial value, then nowhere, standing and of no size."""
    reset(ch)
    ch.in_room = None
    ch.pfilepos = -1
    ch.nr = None
    ch.was_in_room = None
    ch.position = POS_STANDING
    ch.mob_specials.default_pos = POS_STANDING
    ch.size = SIZE_UNDEFINED


def mob_stats(g: GameWorld, mob: char_data) -> None:
    """An E mob's abilities, rolled for its level and race."""
    start = int(char_get_level(mob) * 0.5)
    finish = char_get_level(mob)
    if finish < 20:
        finish = 20
    a = mob.real_abils

    def roll(lo: int, hi: int) -> int:
        return rand_number(g, lo, hi)

    # each in the order the C++ rolls them: str, intel, wis, dex, con, cha
    if not char_is_humanoid(mob):
        a.str = roll(start, finish)
        a.intel = roll(start, finish) - 30
        a.wis = roll(start, finish) - 30
        a.dex = roll(start + 5, finish)
        a.con = roll(start + 5, finish)
        a.cha = roll(start, finish)
    elif char_is_saiyan(mob):
        a.str = roll(start + 10, finish)
        a.intel = roll(start, finish - 10)
        a.wis = roll(start, finish - 5)
        a.dex = roll(start, finish)
        a.con = roll(start + 5, finish)
        a.cha = roll(start + 5, finish)
    elif char_is_konatsu(mob):
        a.str = roll(start, finish - 10)
        a.intel = roll(start, finish)
        a.wis = roll(start, finish)
        a.dex = roll(start + 10, finish)
        a.con = roll(start, finish)
        a.cha = roll(start, finish)
    elif char_is_android(mob):
        a.str = roll(start, finish)
        a.intel = roll(start, finish)
        a.wis = roll(start, finish - 10)
        a.dex = roll(start, finish)
        a.con = roll(start, finish)
        a.cha = roll(start, finish)
    elif char_is_majin(mob):
        a.str = roll(start, finish)
        a.intel = roll(start, finish - 10)
        a.wis = roll(start, finish - 5)
        a.dex = roll(start, finish)
        a.con = roll(start + 15, finish)
        a.cha = roll(start, finish)
    elif char_is_truffle(mob):
        a.str = roll(start, finish - 10)
        a.intel = roll(start + 15, finish)
        a.wis = roll(start, finish)
        a.dex = roll(start, finish)
        a.con = roll(start, finish)
        a.cha = roll(start, finish)
    elif char_is_icer(mob):
        a.str = roll(start + 5, finish)
        a.intel = roll(start, finish)
        a.wis = roll(start, finish)
        a.dex = roll(start, finish)
        a.con = roll(start, finish)
        a.cha = roll(start + 10, finish)
    else:
        a.str = roll(start, finish)
        a.intel = roll(start, finish)
        a.wis = roll(start, finish)
        a.dex = roll(start, finish)
        a.con = roll(start, finish)
        a.cha = roll(start, finish)

    # held to 100, and one under 5 rerolled from 5 to 8, in this order (dex last)
    for name in ("str", "intel", "wis", "con", "cha", "dex"):
        v = getattr(a, name)
        if v > 100:
            setattr(a, name, 100)
        elif v < 5:
            setattr(a, name, roll(5, 8))

"""Guilds, as libs/dbat/src/systems/guild.cpp: so far assigning the guildmasters."""

from __future__ import annotations

from dbat.entities.accessors import char_get_race
from dbat.entities.character_utils import char_get_level, mob_index_of
from dbat.structs import GameWorld, char_data
from dbat.systems.races import race_rpp_cost
from dbat.systems.spec_procs import guild

__all__ = [
    "assign_the_guilds",
    "rpp_to_level",
]


def assign_the_guilds(g: GameWorld) -> None:
    """Each guild's master runs guild, the guild keeping any procedure the master had. (The C++ also finds the say and
    tell commands here: that comes with the commands, P5.)"""
    for gd in g.guilds.all():
        if gd.gm is None:
            continue
        index = mob_index_of(g, gd.gm)
        assert index is not None  # the loader drops a guildmaster with no prototype
        if index.func is not None and index.func is not guild:
            gd.func = index.func
        index.func = guild


def rpp_to_level(ch: char_data) -> int:
    """(guild.cpp) The RPP the character's next level costs."""
    level = char_get_level(ch)
    if level == 2:
        return int(race_rpp_cost(char_get_race(ch)))
    if 91 <= level <= 95:
        return 3
    if 96 <= level <= 98:
        return 4
    if level == 99:
        return 5
    return 0

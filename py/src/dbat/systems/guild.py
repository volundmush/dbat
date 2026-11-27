"""Guilds, as libs/dbat/src/systems/guild.cpp: so far assigning the guildmasters."""

from __future__ import annotations

from dbat.entities.character_utils import mob_index_of
from dbat.structs import GameWorld
from dbat.systems.spec_procs import guild

__all__ = ["assign_the_guilds"]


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

"""Generic OLC library, guilds, as libs/dbat/src/olc/gengld.cpp: finding one, and putting an edited guild into the
world. (Saving them is dbat.storage.world's.)"""

from __future__ import annotations

from dbat.consts import AdminLevel, LogLevel, SaveKind
from dbat.entities import Guild
from dbat.olc.genolc import add_to_save_list
from dbat.util.log import mudlog
from dbat.value_semantics import assign

__all__ = [
    "add_guild",
    "copy_guild",
]


def copy_guild(tgm: Guild, fgm: Guild) -> None:
    """*tgm = *fgm"""
    assign(tgm, fgm, pointers=frozenset({"func"}))


def add_guild(ngld: Guild) -> Guild:
    g = ngld.world
    rznum = g.zone_holding(ngld.vnum.value)
    guild = g.guild(ngld.vnum)
    if guild is None:  # otherwise it exists, and is updated
        guild = g.guilds.emplace(ngld.vnum)
    copy_guild(guild, ngld)
    if rznum is not None:
        add_to_save_list(g, rznum.number, SaveKind.GLD)
    else:
        mudlog(g, LogLevel.BRIEF, AdminLevel.BUILDER, True, "SYSERR: GenOLC: Cannot determine guild zone.")
    return guild

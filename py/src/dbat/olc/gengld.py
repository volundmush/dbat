"""Generic OLC library, guilds, as libs/dbat/src/olc/gengld.cpp: finding one, and putting an edited guild into the
world. (Saving them is db/world/guilds.py's.)"""

from __future__ import annotations

from dbat.consts import ADMLVL_BUILDER, LOG_BRF, SL_GLD
from dbat.olc.genolc import add_to_save_list
from dbat.olc.genzon import find_zone_by_thing
from dbat.structs import GameWorld, guild_data, guild_vnum
from dbat.util.log import mudlog
from dbat.value_semantics import assign

__all__ = ["add_guild", "copy_guild", "find_guild"]


def copy_guild(tgm: guild_data, fgm: guild_data) -> None:
    """*tgm = *fgm"""
    assign(tgm, fgm, pointers=frozenset({"func"}))


def find_guild(g: GameWorld, vnum: guild_vnum) -> guild_data | None:
    """The guild numbered vnum, or None."""
    return g.guilds.find(vnum)


def add_guild(g: GameWorld, ngld: guild_data) -> guild_data:
    rznum = find_zone_by_thing(g, ngld.vnum.value)
    guild = find_guild(g, ngld.vnum)
    if guild is None:  # otherwise it exists, and is updated
        guild = g.guilds.emplace(ngld.vnum)
    copy_guild(guild, ngld)
    if rznum is not None:
        add_to_save_list(g, rznum.number, SL_GLD)
    else:
        mudlog(g, LOG_BRF, ADMLVL_BUILDER, True, "SYSERR: GenOLC: Cannot determine guild zone.")
    return guild

"""Generic OLC library, shops, as libs/dbat/src/olc/genshp.cpp: finding one, its messages, and putting an edited shop
into the world. (Saving them is db/world/shops.py's.)"""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dbat.consts import AdminLevel, LogLevel, SaveKind
from dbat.entities import Shop
from dbat.net.output import write_to_output
from dbat.olc.genolc import add_to_save_list, npc_msg_format_problem
from dbat.olc.genzon import find_zone_by_thing
from dbat.structs import GameWorld, descriptor_data, shop_vnum
from dbat.util.formatting import str_format
from dbat.util.log import mudlog
from dbat.value_semantics import assign

__all__ = ["add_shop", "copy_shop", "find_shop", "set_npc_message"]


def copy_shop(tshop: Shop, fshop: Shop) -> None:
    """*tshop = *fshop"""
    assign(tshop, fshop, pointers=frozenset({"func"}))


def find_shop(g: GameWorld, vnum: shop_vnum) -> Shop | None:
    """The shop numbered vnum, or None."""
    return g.shops.find(vnum)


def set_npc_message(g: GameWorld, d: descriptor_data, message: str, text: str, allow_int: bool) -> str:
    """A builder's shopkeeper or guildmaster message, "%s " put before it if it doesn't start with a code; or, telling
    d why it won't do, the old one."""
    wanted = text if text.startswith("%") else str_format("%s {}", text)
    problem = npc_msg_format_problem(wanted, allow_int)
    if problem is not None:
        write_to_output(g, d, str_format(
            "Invalid message: {}. It starts with %s, the customer's name (added if you leave it off){}, and can have no other % codes.\r\n",
            problem, ", may then use one %d for the price" if allow_int else ""))  # fmt: skip
        return message
    return wanted


def add_shop(nshp: Shop) -> Shop:
    g = nshp.world
    rznum = find_zone_by_thing(g, nshp.vnum.value)
    shop = find_shop(g, nshp.vnum)
    if shop is None:  # Otherwise the shop already exists: just update it.
        shop = g.shops.emplace(nshp.vnum)
    copy_shop(shop, nshp)
    if rznum is not None:
        add_to_save_list(g, rznum.number, SaveKind.SHP)
    else:
        mudlog(g, LogLevel.BRIEF, AdminLevel.BUILDER, True, "SYSERR: GenOLC: Cannot determine shop zone.")
    return shop

"""Shops, as libs/dbat/src/systems/shop.cpp: so far assigning the shopkeepers."""

from __future__ import annotations

from dbat.entities.character_utils import mob_index_of
from dbat.structs import GameWorld
from dbat.systems.spec_procs import shop_keeper

__all__ = ["assign_the_shopkeepers"]


def assign_the_shopkeepers(g: GameWorld) -> None:
    """Each shop's keeper runs shop_keeper, the shop keeping any procedure the keeper had. (The C++ also finds the
    say, tell, emote, slap and puke commands here, for the keepers to use: that comes with the commands, P5.)"""
    for shop in g.shops.all():
        if shop.keeper is None:
            continue
        index = mob_index_of(g, shop.keeper)
        assert index is not None  # the loader drops a keeper with no prototype
        # Having the shop's func be shop_keeper would cause infinite recursion.
        if index.func is not None and index.func is not shop_keeper:
            shop.func = index.func
        index.func = shop_keeper

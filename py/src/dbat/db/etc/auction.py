"""The auction house's file, etc/auction, as libs/dbat/src/db/etc/auction.cpp: a line for each object up for auction
in room 80,

  <unique id> <seller's name> <seller's id> <highest bidder's id> <starting bid> <bid> <when it ends>

and "~END~". (Each object, as it loads, looks itself up in it: auc_load() comes with objects' instances, P3.)
"""

from __future__ import annotations

from dbat.consts import AUCTION_FILE
from dbat.io.writer import text_writer
from dbat.structs import GameWorld
from dbat.vnum import room_vnum

__all__ = ["auc_save"]


def auc_save(g: GameWorld) -> None:
    out = text_writer(AUCTION_FILE)
    room = g.rooms.find(room_vnum(80))
    if room is not None and room.contents:
        raise NotImplementedError("objects lying in the auction room: their instances are P3")
    out.write("~END~\n")
    out.commit()

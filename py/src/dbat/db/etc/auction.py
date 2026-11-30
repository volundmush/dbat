"""The auction house's file, etc/auction, as libs/dbat/src/db/etc/auction.cpp: a line for each object up for auction
in room 80,

  <unique id> <seller's name> <seller's id> <highest bidder's id> <starting bid> <bid> <when it ends>

and "~END~". Each object, as it loads, looks itself up in it.
"""

from __future__ import annotations

from dbat.consts import AUCTION_FILE
from dbat.entities import Object
from dbat.io.load_error import load_error
from dbat.io.reader import fields, text_reader
from dbat.io.writer import text_writer
from dbat.structs import GameWorld
from dbat.util.log import mud_log
from dbat.vnum import room_vnum

__all__ = ["auc_load", "auc_save"]


def auc_save(g: GameWorld) -> None:
    """Saves the auction file."""
    out = text_writer(AUCTION_FILE)
    room = g.rooms.find(room_vnum(80))
    if room is not None:
        for id_ in room.contents.ids():
            obj = g.objects.find(id_)
            if obj is not None:
                # an object no one put up (an imm's, say) has "(null)" for its seller, as printf wrote the null: an
                # empty word would leave the line a field short
                out.print(
                    "{:d} {} {:d} {:d} {:d} {:d} {:d}\n",
                    obj.unique_id,
                    obj.auctname or "(null)",
                    obj.aucter,
                    obj.curBidder,
                    obj.startbid,
                    obj.bid,
                    obj.aucTime,
                )
    out.write("~END~\n")
    out.commit()


def auc_load(obj: Object) -> None:
    """obj's auction, if the file has one for it: its seller, bids and when it ends."""
    try:
        file = text_reader.open(AUCTION_FILE)
    except load_error:
        mud_log("SYSERR: Can't read from '{}' auction file.", AUCTION_FILE)
        return

    # quirk: a line that is cut short keeps the rest of the line before it, as sscanf() left them
    id_ = timer = 0
    have_id = False
    seller = ""
    a_id = b_id = cost = startc = 0
    while (line := file.line()) is not None:
        f = fields(line)
        id_ = f.number64(id_)
        if f.count == 1:
            have_id = True
        seller = f.word(seller, 49)
        if f.count == 2:
            a_id = f.number(a_id)
        if f.count == 3:
            b_id = f.number(b_id)
        if f.count == 4:
            startc = f.number(startc)
        if f.count == 5:
            cost = f.number(cost)
        if f.count == 6:
            timer = f.number64(timer)
        if have_id and obj.unique_id == id_:
            obj.auctname = seller
            obj.aucter = a_id
            obj.curBidder = b_id
            obj.startbid = startc
            obj.bid = cost
            obj.aucTime = timer

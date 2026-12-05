"""The auction house's file, etc/auction, as libs/dbat/src/db/etc/auction.cpp: a line for each object up for auction
in room 80,

  <unique id> <seller's name> <seller's id> <highest bidder's id> <starting bid> <bid> <when it ends>

and "~END~". Each object, as it loads, looks itself up in it.
"""

from __future__ import annotations

from collections.abc import Iterable

from dbat.entities import Object
from dbat.legacy.text import TextReader, scanf

__all__ = ["dumps", "load_into"]


def dumps(objects: Iterable[Object]) -> str:
    """The file, for these objects (those in the auction room)."""
    # an object no one put up (an imm's, say) has "(null)" for its seller, as printf wrote the null: an empty word
    # would leave the line a field short
    lines = [
        f"{obj.unique_id:d} {obj.auctname or '(null)'} {obj.aucter:d} {obj.curBidder:d} {obj.startbid:d} {obj.bid:d} "
        f"{obj.aucTime:d}\n"
        for obj in objects
    ]
    return "".join(lines) + "~END~\n"


def load_into(obj: Object, reader: TextReader) -> None:
    """obj's auction, if the file has one for it: its seller, bids and when it ends."""
    # quirk: a line that is cut short keeps the rest of the line before it, as sscanf() left them
    id_ = timer = 0
    have_id = False
    seller = ""
    a_id = b_id = cost = startc = 0
    for line in reader.lines():
        s = scanf(line, "%lld %49s %d %d %d %d %lld")
        have_id = have_id or s.read >= 1
        id_, seller, a_id, b_id = s.get(0, id_), s.get(1, seller), s.get(2, a_id), s.get(3, b_id)
        startc, cost, timer = s.get(4, startc), s.get(5, cost), s.get(6, timer)
        if have_id and obj.unique_id == id_:
            obj.auctname = seller
            obj.aucter = a_id
            obj.curBidder = b_id
            obj.startbid = startc
            obj.bid = cost
            obj.aucTime = timer

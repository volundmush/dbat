"""The auction (objects.cpp's auction): the lot, its seller and its best bidder, the auctioneer's calls as each auction
pulse moves it on a step (check_auction, the heartbeat's), selling, returning and calling it off; and the auction
house's lots taken down when their time is up (expire_auction_lots). The auction and bid commands are
commands/objects.py's."""

from __future__ import annotations

from dbat.consts import (
    AuctionState,
    ConnectionState,
    RoomFlag,
    act_to,
)
from dbat.entities import Character, Object
from dbat.entities.flags import has_flag, set_flag
from dbat.net.messages import act, act_target
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.stringutils import (
    CAP,
)
lazy from dbat.systems.spec_procs import AUCTION_ROOM, AUCTION_TIME

__all__ = [
    "auc_stat",
    "auction_buyer",
    "auction_obj",
    "auction_seller",
    "auction_set_buyer",
    "auction_set_obj",
    "auction_set_seller",
    "check_auction",
    "expire_auction_lots",
    "start_auction",
    "stop_auction",
]


def auction_seller(g: GameWorld) -> Character | None:
    return g.characters.find(g.ch_selling_uid)


def auction_buyer(g: GameWorld) -> Character | None:
    return g.characters.find(g.ch_buying_uid)


def auction_obj(g: GameWorld) -> Object | None:
    return g.objects.find(g.obj_selling_uid)


def auction_set_seller(g: GameWorld, ch: Character | None) -> None:
    g.ch_selling_uid = (ch.id or None) if ch is not None else None


def auction_set_buyer(g: GameWorld, ch: Character | None) -> None:
    g.ch_buying_uid = (ch.id or None) if ch is not None else None


def auction_set_obj(g: GameWorld, obj: Object | None) -> None:
    g.obj_selling_uid = (obj.id or None) if obj is not None else None


_AUCTIONEER = (
    "@D[@CAUCTION@c: @C$n@W puts $p@W up for sale at @Y{:d}@W zenni.@D]@n",
    "@D[@CAUCTION@c: @W$p@W at @Y{:d}@W zenni going once!@D]@n",
    "@D[@CAUCTION@c: @W$p@W at @Y{:d}@W zenni going twice!@D]@n",
    "@D[@CAUCTION@c: @WLast call: $p@W going for @Y{:d}@W zenni.@D]@n",
    "@D[@CAUCTION@c: @WUnfortunately $p@W is unsold, returning it to $n. @D]@n",
    "@D[@CAUCTION@c: @WSOLD! $p@W to @C$n@W for @Y{:d}@W zenni!@D]@n",
    "@D[@CAUCTION@c: @WSorry, @C$n@W has cancelled the auction.@D]@n",
    "@D[@CAUCTION@c: @WSorry, @C$n@W has left us, the auction can't go on.@D]@n",
    "@D[@CAUCTION@c: @WSorry, $p@W has been confiscated, shame on you $n.@D]@n",
    "@D[@CAUCTION@c: @C$n@W is selling $p@W for @Y{:d}@W zenni.@D]@n",
    "@D[@CAUCTION@c: @C$n@W bids @Y{:d}@W zenni on $p@W.@D]@n",
)


def _auction_message(i: AuctionState, bid: int, capitalised: bool = False) -> str:
    """The auctioneer's line i, with the bid where it has {:d}, capitalised if asked."""
    line = _AUCTIONEER[i.id]
    message = str_format(line, bid) if "{:d}" in line else line
    return CAP(message) if capitalised else message


def _auc_send_to_all(g: GameWorld, messg: str, buyer: bool) -> None:
    """To everyone playing but in the time chamber or the past, as the buyer or the seller says it."""
    for i in g.each_connection():
        if i.state != ConnectionState.PLAYING:
            continue
        tch = nn(i.character)
        if has_flag(g.room(tch.in_room), RoomFlag.HBTC) or has_flag(g.room(tch.in_room), RoomFlag.PAST):
            continue
        act(
            messg,
            True,
            auction_buyer(g) if buyer else auction_seller(g),
            auction_obj(g),
            tch,
            act_target(act_to.vict, even_asleep=True),
        )


def _auction_over(g: GameWorld) -> None:
    """No one is selling, buying or bidding any more."""
    auction_set_seller(g, None)
    auction_set_buyer(g, None)
    g.curbid = 0
    g.aucstat = AuctionState.NULL_STATE


def _auction_lost(g: GameWorld) -> None:
    """... as the thing has gone"""
    _auc_send_to_all(
        g, "@RThe auction has stopped because someone has made off with the auctioned object!@n\r\n", False
    )
    _auction_over(g)


def _auction_return(ch: Character) -> None:
    """The thing on auction, back to ch."""
    g = ch.world
    obj = nn(auction_obj(g))
    ch.send(CAP(str_format("{} flies out the sky and into your hands.\r\n", obj.short_description)))
    ch.inventory.add(obj)


def start_auction(ch: Character, obj: Object, bid: int) -> None:
    g = ch.world
    obj.leave()
    auction_set_obj(g, obj)
    auction_set_seller(g, ch)
    auction_set_buyer(g, None)
    g.curbid = bid
    nn(auction_seller(g)).send(
        CAP(str_format("{} magicly flies away from your hands to be auctioned!\r\n", obj.short_description))
    )
    _auc_send_to_all(g, _auction_message(AuctionState.NULL_STATE, g.curbid), False)
    g.aucstat = AuctionState.OFFERING


def _auction_sold(g: GameWorld) -> None:
    seller, buyer, obj = nn(auction_seller(g)), nn(auction_buyer(g)), nn(auction_obj(g))

    _auc_send_to_all(g, _auction_message(AuctionState.SOLD, g.curbid), True)
    buyer.inventory.add(obj)
    buyer.send(CAP(str_format("{} flies out the sky and into your hands, what a steal!\r\n", obj.short_description)))
    seller.send("Congrats! You have sold {} for @Y{:d}@W zenni!\r\n", obj.short_description, g.curbid)

    if seller.gold + g.curbid > seller.maximum_gold():
        # quirk: the buyer is told of the seller's deposit
        buyer.send("You couldn't hold all the zenni, so some of it was deposited for you.\r\n")
        diff = (seller.gold + g.curbid) - seller.maximum_gold()
        seller.gold = seller.maximum_gold()
        seller.bank_gold = seller.bank_gold + diff
    else:
        seller.gold = seller.gold + g.curbid
    auction_set_obj(g, None)
    _auction_over(g)


def auc_stat(ch: Character, obj: Object | None) -> None:
    g = ch.world
    if g.aucstat == AuctionState.NULL_STATE:
        ch.send("Nothing is being auctioned!\r\n")
        return
    if ch is auction_seller(g):
        ch.send("You should have found that out BEFORE auctioning it!\r\n")
        return
    if ch.gold < 500:
        ch.send("You can't afford to find the stats on that, it costs 500 zenni!\r\n")
        return
    act(
        _auction_message(AuctionState.STAT, g.curbid),
        True,
        auction_seller(g),
        obj,
        ch,
        act_target(act_to.vict, even_asleep=True),
    )
    ch.gold = ch.gold - 500


def check_auction(g: GameWorld) -> None:
    """The auction moved on a step, each auction pulse."""
    if g.aucstat == AuctionState.NULL_STATE:
        return
    if auction_obj(g) is None:
        _auction_lost(g)
        return
    if g.aucstat in (AuctionState.OFFERING, AuctionState.GOING_ONCE, AuctionState.GOING_TWICE):
        _auc_send_to_all(g, _auction_message(g.aucstat, g.curbid, True), False)
        g.aucstat = nn(AuctionState.by_id(g.aucstat.id + 1))
    elif g.aucstat == AuctionState.LAST_CALL:
        if auction_buyer(g) is not None:
            _auction_sold(g)
            return
        _auc_send_to_all(g, _auction_message(AuctionState.LAST_CALL, g.curbid, True), False)
        _auction_return(nn(auction_seller(g)))
        auction_set_obj(g, None)
        _auction_over(g)


def stop_auction(g: GameWorld, type_: AuctionState, ch: Character | None) -> None:
    """The auction called off, as type says (by the seller, as they quit, or by an immortal, who gets the thing)."""
    if auction_obj(g) is None:
        _auction_lost(g)
        return
    if type_ not in (AuctionState.NORMAL_CANCEL, AuctionState.QUIT_CANCEL, AuctionState.WIZ_CANCEL):
        nn(ch).send("Sorry, that is an unrecognised cancel command, please report.")
        return
    _auc_send_to_all(g, _auction_message(type_, g.curbid), False)
    _auction_return(nn(ch if type_ == AuctionState.WIZ_CANCEL else auction_seller(g)))
    buyer = auction_buyer(g)
    if buyer is not None:
        buyer.gold = buyer.gold + g.curbid
    auction_set_obj(g, None)
    _auction_over(g)


def expire_auction_lots(g: GameWorld) -> None:
    """The lots whose time is up are gone."""
    for obj in list(g.room_contents(AUCTION_ROOM)):
        if obj.aucter > 0 and obj.aucTime + AUCTION_TIME <= g.now():
            set_flag(g.room(AUCTION_ROOM), RoomFlag.HOUSE_CRASH, False)
            obj.extract()

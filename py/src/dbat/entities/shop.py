"""A shop, as libs/dbat/include/dbat/shop.hpp's shop_data."""

from __future__ import annotations

from dataclasses import dataclass, field

from dbat.consts import ItemType, ShopFlag, TradeFlag
from dbat.entities.entity import Entity
from dbat.entities.location import Location
from dbat.value_semantics import assign
from dbat.vnum import mob_vnum, obj_vnum, shop_vnum

__all__ = ["Shop", "ShopBuyType"]


@dataclass(slots=True, eq=False)
class ShopBuyType:
    """dbat/shop.hpp"""

    type: ItemType = ItemType.UNDEFINED
    keywords: str = ""


@dataclass(slots=True, eq=False)
class Shop(Entity):
    """dbat/shop.hpp"""

    vnum: shop_vnum = shop_vnum(0)
    producing: list[obj_vnum] = field(default_factory=lambda: [])
    profit_buy: float = 0.0
    profit_sell: float = 0.0
    type: list[ShopBuyType] = field(default_factory=lambda: [])
    no_such_item1: str = ""
    no_such_item2: str = ""
    missing_cash1: str = ""
    missing_cash2: str = ""
    do_not_buy: str = ""
    message_buy: str = ""
    message_sell: str = ""
    temper1: int = 0
    bitvector: ShopFlag = field(default_factory=lambda: ShopFlag(0))
    keeper: mob_vnum | None = mob_vnum(0)
    with_who: TradeFlag = field(default_factory=lambda: TradeFlag(0))
    rooms: list[Location] = field(default_factory=lambda: [])
    open1: int = 0
    open2: int = 0
    close1: int = 0
    close2: int = 0
    bankAccount: int = 0
    lastsort: int = 0
    func: object | None = None

    def copy_from(self, other: Shop) -> None:
        """Every field of other (but its world), as an editor copies one in or out; the special procedure shared."""
        assign(self, other, pointers=frozenset({"func"}))

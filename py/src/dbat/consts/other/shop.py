"""First generated from dbat/shop.hpp by tools/gen_py_consts.py, and maintained by hand since: the families are
dbat.game_enum classes (PYTHON_PORT.md §8.11)."""

from __future__ import annotations

from typing import Final

from dbat.game_enum import GameEnum, OrderedEnum

__all__ = [
    "MAX_OPER",
    "MAX_OUTSIDE_BANK",
    "MAX_SHOP_OBJ",
    "MIN_OUTSIDE_BANK",
    "MSG_CANT_KILL_KEEPER",
    "MSG_CLOSED_FOR_DAY",
    "MSG_NOT_OPEN_YET",
    "MSG_NOT_REOPEN_YET",
    "MSG_NO_BUY_BROKEN",
    "MSG_NO_SEE_CHAR",
    "MSG_NO_SELL_ALIGN",
    "MSG_NO_SELL_CLASS",
    "MSG_NO_SELL_RACE",
    "MSG_NO_STEAL_HERE",
    "MSG_NO_USED_WANDSTAFF",
    "NUM_TRADER_NAMES",
    "VERSION3_TAG",
    "ShopList",
    "ShopMessage",
    "ShopOperator",
    "TradeVerdict",
    "shop_default_msgs",
]

shop_default_msgs: Final = (
    "%s Sorry, I don't stock that item.",
    "%s You don't seem to have that.",
    "%s I don't trade in such items.",
    "%s I can't afford that!",
    "%s You are too poor!",
    "%s That'll be %d zenni, thanks.",
    "%s I'll give you %d zenni for that.",
)
VERSION3_TAG: Final = "v3.0"
MAX_SHOP_OBJ: Final = 100
MAX_OPER: Final = 4
MIN_OUTSIDE_BANK: Final = 5000
MAX_OUTSIDE_BANK: Final = 15000
MSG_NOT_OPEN_YET: Final = "Come back later!"
MSG_NOT_REOPEN_YET: Final = "Sorry, we have closed, but come back later."
MSG_CLOSED_FOR_DAY: Final = "Sorry, come back tomorrow."
MSG_NO_STEAL_HERE: Final = "$n is a bloody thief!"
MSG_NO_SEE_CHAR: Final = "I don't trade with someone I can't see!"
MSG_NO_SELL_ALIGN: Final = "Get out of here before I call the guards!"
MSG_NO_SELL_CLASS: Final = "We don't serve your kind here!"
MSG_NO_SELL_RACE: Final = "Get lost! We don't serve you kind here!"
MSG_NO_USED_WANDSTAFF: Final = "I don't buy used up wands or staves!"
MSG_CANT_KILL_KEEPER: Final = "Get out of here before I call the guards!"
MSG_NO_BUY_BROKEN: Final = "Sorry, but I don't deal in broken items."
NUM_TRADER_NAMES: Final = 77


class ShopMessage(GameEnum):
    """What a shopkeeper says."""

    NOITEM1 = 0, "noitem1"
    NOITEM2 = 1, "noitem2"
    NOBUY = 2, "nobuy"
    NOCASH1 = 3, "nocash1"
    NOCASH2 = 4, "nocash2"
    BUY = 5, "buy"
    SELL = 6, "sell"


class ShopList(GameEnum):
    """A list in a shop's file."""

    PRODUCE = 0, "produce"
    TRADE = 1, "trade"
    ROOM = 2, "room"


class TradeVerdict(GameEnum):
    """Whether a shop buys a thing."""

    DEAD = 0, "dead"
    NOTOK = 1, "notok"
    OK = 2, "ok"
    NOVAL = 3, "noval"


class ShopOperator(OrderedEnum):
    """An operator of a shop's keyword expressions, in order of precedence."""

    OPEN_PAREN = 0, "open paren"
    CLOSE_PAREN = 1, "close paren"
    OR = 2, "or"
    AND = 3, "and"
    NOT = 4, "not"

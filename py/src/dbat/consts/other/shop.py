"""Generated from dbat/shop.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

__all__ = [
    "LIST_PRODUCE",
    "LIST_ROOM",
    "LIST_TRADE",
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
    "OBJECT_DEAD",
    "OBJECT_NOTOK",
    "OBJECT_NOVAL",
    "OBJECT_OK",
    "OPER_AND",
    "OPER_CLOSE_PAREN",
    "OPER_NOT",
    "OPER_OPEN_PAREN",
    "OPER_OR",
    "VERSION3_TAG",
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
OBJECT_DEAD: Final = 0
OBJECT_NOTOK: Final = 1
OBJECT_OK: Final = 2
OBJECT_NOVAL: Final = 3
LIST_PRODUCE: Final = 0
LIST_TRADE: Final = 1
LIST_ROOM: Final = 2
OPER_OPEN_PAREN: Final = 0
OPER_CLOSE_PAREN: Final = 1
OPER_OR: Final = 2
OPER_AND: Final = 3
OPER_NOT: Final = 4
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

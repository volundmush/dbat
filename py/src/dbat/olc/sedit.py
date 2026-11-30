"""OasisOLC, shops, as libs/dbat/src/olc/sedit.cpp: the shop editor, a copy of one shop put into the world when saved.
(Original author: Levork; Harvey Gilpin, George Greer.)"""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dataclasses import dataclass

from dbat.consts import (
    ADMLVL_BUILDER,
    ADMLVL_IMMORT,
    CON_SEDIT,
    CONTEXT_SEDIT_BUY,
    CONTEXT_SEDIT_BUY_PROFIT,
    CONTEXT_SEDIT_CLOSE1,
    CONTEXT_SEDIT_CLOSE2,
    CONTEXT_SEDIT_CONFIRM_SAVESTRING,
    CONTEXT_SEDIT_DELETE_PRODUCT,
    CONTEXT_SEDIT_DELETE_ROOM,
    CONTEXT_SEDIT_DELETE_TYPE,
    CONTEXT_SEDIT_KEEPER,
    CONTEXT_SEDIT_MAIN_MENU,
    CONTEXT_SEDIT_NAMELIST,
    CONTEXT_SEDIT_NAMELIST_MENU,
    CONTEXT_SEDIT_NEW_PRODUCT,
    CONTEXT_SEDIT_NEW_ROOM,
    CONTEXT_SEDIT_NOBUY,
    CONTEXT_SEDIT_NOCASH1,
    CONTEXT_SEDIT_NOCASH2,
    CONTEXT_SEDIT_NOITEM1,
    CONTEXT_SEDIT_NOITEM2,
    CONTEXT_SEDIT_NOTRADE,
    CONTEXT_SEDIT_OPEN1,
    CONTEXT_SEDIT_OPEN2,
    CONTEXT_SEDIT_PRODUCTS_MENU,
    CONTEXT_SEDIT_ROOMS_MENU,
    CONTEXT_SEDIT_SELL,
    CONTEXT_SEDIT_SELL_PROFIT,
    CONTEXT_SEDIT_SHOP_FLAGS,
    CONTEXT_SEDIT_TYPE_MENU,
    LOG_BRF,
    LOG_CMP,
    NUM_ITEM_TYPES,
    NUM_SHOP_FLAGS,
    NUM_TRADERS,
    SHOP_MSG_BUY,
    SHOP_MSG_NOBUY,
    SHOP_MSG_NOCASH1,
    SHOP_MSG_NOCASH2,
    SHOP_MSG_NOITEM1,
    SHOP_MSG_NOITEM2,
    SHOP_MSG_SELL,
    ShopFlag,
    TradeFlag,
    item_types,
    shop_default_msgs,
)
from dbat.db.world.shops import save_shops
from dbat.entities.accessors import char_get_invis_level, char_get_olc_zone, char_get_sdesc
from dbat.entities.character_utils import char_get_name, mob_index_of, mob_proto_of
from dbat.entities.objects import obj_index_of, obj_proto_of
from dbat.entities.room_utils import room_of
from dbat.io.reader import scan_float
from dbat.net.output import write_to_output
from dbat.olc.genshp import add_shop, copy_shop, find_shop, set_npc_message
from dbat.olc.genzon import find_zone_by_thing
from dbat.olc.modify import smash_tilde
from dbat.olc.oasis import clear_screen
from dbat.olc.session import begin_editing, leave_olc, log_stops_editing, minus_without_digit, olc_session, yes_or_no
from dbat.structs import (
    GameWorld,
    descriptor_data,
    mob_vnum,
    obj_vnum,
    room_vnum,
    shop_buy_data,
    shop_data,
    shop_vnum,
    zone_data,
)
from dbat.systems.spec_procs import shop_keeper
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mudlog
from dbat.util.stringutils import parse_int
from dbat.vnum import raw_or_none, vnum_or_none

__all__ = ["shop_editor", "start_shop_editor"]


def _limit(n: int, lo: int, hi: int) -> int:
    return lo if n < lo else hi if n > hi else n


# What the shop editor is asking; from _OPEN1 on, the answer is a number
(_MAIN_MENU, _CONFIRM_SAVE, _PRODUCTS_MENU, _ROOMS_MENU, _NAMELIST_MENU, _NAMELIST, _NO_ITEM1, _NO_ITEM2, _NO_CASH1,
 _NO_CASH2, _NO_BUY, _BUY, _SELL, _OPEN1, _OPEN2, _CLOSE1, _CLOSE2, _KEEPER, _BUY_PROFIT, _SELL_PROFIT, _TYPE_MENU,
 _DELETE_TYPE, _DELETE_PRODUCT, _NEW_PRODUCT, _DELETE_ROOM, _NEW_ROOM, _SHOP_FLAGS, _NO_TRADE, _COPY) = range(29)  # fmt: skip


@dataclass(frozen=True, slots=True)
class _field:
    """A field the main menu asks for straight away: its key, and where the answer goes"""

    key: str
    asks: int
    context: int
    where: str  # the shop's field
    kind: str  # "int" (an hour), "float" (a rate), or "str" (a message)
    allow_int: bool = False  # a message that may give the price (%d)


_FIELDS = (
    _field("1", _OPEN1, CONTEXT_SEDIT_OPEN1, "open1", "int"),
    _field("2", _CLOSE1, CONTEXT_SEDIT_CLOSE1, "close1", "int"),
    _field("3", _OPEN2, CONTEXT_SEDIT_OPEN2, "open2", "int"),
    _field("4", _CLOSE2, CONTEXT_SEDIT_CLOSE2, "close2", "int"),
    _field("5", _BUY_PROFIT, CONTEXT_SEDIT_BUY_PROFIT, "profit_buy", "float"),
    _field("6", _SELL_PROFIT, CONTEXT_SEDIT_SELL_PROFIT, "profit_sell", "float"),
    _field("7", _NO_ITEM1, CONTEXT_SEDIT_NOITEM1, "no_such_item1", "str"),
    _field("8", _NO_ITEM2, CONTEXT_SEDIT_NOITEM2, "no_such_item2", "str"),
    _field("9", _NO_CASH1, CONTEXT_SEDIT_NOCASH1, "missing_cash1", "str"),
    _field("a", _NO_CASH2, CONTEXT_SEDIT_NOCASH2, "missing_cash2", "str"),
    _field("b", _NO_BUY, CONTEXT_SEDIT_NOBUY, "do_not_buy", "str"),
    _field("c", _BUY, CONTEXT_SEDIT_BUY, "message_buy", "str", True),
    _field("d", _SELL, CONTEXT_SEDIT_SELL, "message_sell", "str", True),
)

# The context help of the modes that aren't fields
_CONTEXTS = {
    _MAIN_MENU: CONTEXT_SEDIT_MAIN_MENU, _CONFIRM_SAVE: CONTEXT_SEDIT_CONFIRM_SAVESTRING, _PRODUCTS_MENU: CONTEXT_SEDIT_PRODUCTS_MENU,
    _ROOMS_MENU: CONTEXT_SEDIT_ROOMS_MENU, _NAMELIST_MENU: CONTEXT_SEDIT_NAMELIST_MENU, _NAMELIST: CONTEXT_SEDIT_NAMELIST,
    _KEEPER: CONTEXT_SEDIT_KEEPER, _TYPE_MENU: CONTEXT_SEDIT_TYPE_MENU, _DELETE_TYPE: CONTEXT_SEDIT_DELETE_TYPE,
    _DELETE_PRODUCT: CONTEXT_SEDIT_DELETE_PRODUCT, _NEW_PRODUCT: CONTEXT_SEDIT_NEW_PRODUCT, _DELETE_ROOM: CONTEXT_SEDIT_DELETE_ROOM,
    _NEW_ROOM: CONTEXT_SEDIT_NEW_ROOM, _SHOP_FLAGS: CONTEXT_SEDIT_SHOP_FLAGS, _NO_TRADE: CONTEXT_SEDIT_NOTRADE,
}  # fmt: skip


def _field_asked(asking: int) -> _field | None:
    return next((f for f in _FIELDS if f.asks == asking), None)


def _erase_at(items: list[object], n: int) -> None:
    """Removes the entry the builder numbered n, if there is one"""
    if 0 <= n < len(items):
        del items[n]


class shop_editor(olc_session):
    """The shop editor: a copy of one shop, put into the world when saved"""

    def __init__(self) -> None:
        self.asking = _MAIN_MENU
        self.zone: zone_data | None = None
        self.number = shop_vnum(0)  # set before the editor is shown
        self.shop = shop_data()
        self.new_type = 0  # the item type of the namelist being added
        self.changed = False

    def log_leaving(self, g: GameWorld, d: descriptor_data) -> None:
        log_stops_editing(g, d, nn(self.zone).number)

    def takes_numbers(self) -> bool:
        return self.asking >= _OPEN1

    def edit_new(self) -> None:
        """A new shop sells nothing, nowhere, and buys nothing, until the builder says otherwise"""
        shop = self.shop = shop_data()
        shop.keeper = None
        shop.close1 = 28
        shop.profit_buy = 1.0
        shop.profit_sell = 1.0
        shop.no_such_item1 = shop_default_msgs[SHOP_MSG_NOITEM1]
        shop.no_such_item2 = shop_default_msgs[SHOP_MSG_NOITEM2]
        shop.missing_cash1 = shop_default_msgs[SHOP_MSG_NOCASH1]
        shop.missing_cash2 = shop_default_msgs[SHOP_MSG_NOCASH2]
        shop.do_not_buy = shop_default_msgs[SHOP_MSG_NOBUY]
        shop.message_buy = shop_default_msgs[SHOP_MSG_BUY]
        shop.message_sell = shop_default_msgs[SHOP_MSG_SELL]
        shop.with_who = shop.with_who.with_flag(TradeFlag.NOBROKEN, True)

    def done(self, g: GameWorld, d: descriptor_data) -> None:
        self.changed = True
        self.menu(g, d)

    def products_menu(self, g: GameWorld, d: descriptor_data) -> None:
        clear_screen(g, d)
        write_to_output(g, d, "##     VNUM     Product\r\n")
        for i, p in enumerate(self.shop.producing):
            write_to_output(
                g,
                d,
                str_format(
                    "{:>2d} - [@c{:>5d}@n] - @y{}@n\r\n",
                    i,
                    nn(obj_index_of(g, p)).vnum,
                    nn(obj_proto_of(g, p)).short_description,
                ),
            )
        write_to_output(
            g, d, "\r\n@gA@n) Add a new product.\r\n@gD@n) Delete a product.\r\n@gQ@n) Quit\r\nEnter choice : "
        )
        self.asking = _PRODUCTS_MENU

    def compact_rooms_menu(self, g: GameWorld, d: descriptor_data) -> None:
        clear_screen(g, d)
        for i, r in enumerate(self.shop.in_room):
            write_to_output(g, d, str_format("{:>2d} - [@c{:>5d}@n]  | {}", i, r, "" if (i + 1) % 5 else "\r\n"))
        write_to_output(
            g,
            d,
            "\r\n@gA@n) Add a new room.\r\n@gD@n) Delete a room.\r\n@gL@n) Long display.\r\n@gQ@n) Quit\r\nEnter choice : ",
        )
        self.asking = _ROOMS_MENU

    def rooms_menu(self, g: GameWorld, d: descriptor_data) -> None:
        clear_screen(g, d)
        write_to_output(g, d, "##     VNUM     Room\r\n\r\n")
        for i, r in enumerate(self.shop.in_room):
            room = room_of(g, r)
            if room is not None:
                write_to_output(g, d, str_format("{:>2d} - [@c{:>5d}@n] - @y{}@n\r\n", i, r, room.name))
            else:
                write_to_output(g, d, str_format("{:>2d} - [@R!Removed Room!@n]\r\n", i))
        write_to_output(
            g,
            d,
            "\r\n@gA@n) Add a new room.\r\n@gD@n) Delete a room.\r\n@gC@n) Compact Display.\r\n@gQ@n) Quit\r\nEnter choice : ",
        )
        self.asking = _ROOMS_MENU

    def namelist_menu(self, g: GameWorld, d: descriptor_data) -> None:
        clear_screen(g, d)
        write_to_output(g, d, "##              Type   Namelist\r\n\r\n")
        for i, t in enumerate(self.shop.type):
            write_to_output(
                g, d, str_format("{:>2d} - @c{:>15}@n - @y{}@n\r\n", i, item_types[t.type], t.keywords or "<None>")
            )
        write_to_output(
            g, d, "\r\n@gA@n) Add a new entry.\r\n@gD@n) Delete an entry.\r\n@gQ@n) Quit\r\nEnter choice : "
        )
        self.asking = _NAMELIST_MENU

    def flags_menu(self, g: GameWorld, d: descriptor_data) -> None:
        clear_screen(g, d)
        for i in range(NUM_SHOP_FLAGS):
            write_to_output(
                g,
                d,
                str_format("@g{:>2d}@n) {:<20.20}   {}", i + 1, ShopFlag.labels()[i], "" if (i + 1) % 2 else "\r\n"),
            )
        write_to_output(
            g,
            d,
            str_format(
                "\r\nCurrent Shop Flags : @c{}@n\r\nEnter choice : ", (self.shop.bitvector.mask_label_list() or "None ")
            ),
        )
        self.asking = _SHOP_FLAGS

    def no_trade_menu(self, g: GameWorld, d: descriptor_data) -> None:
        clear_screen(g, d)
        for i in range(NUM_TRADERS):
            write_to_output(
                g,
                d,
                str_format("@g{:>2d}@n) {:<20.20}   {}", i + 1, TradeFlag.labels()[i], "" if (i + 1) % 2 else "\r\n"),
            )
        write_to_output(
            g,
            d,
            str_format(
                "\r\nCurrently won't trade with: @c{}@n\r\nEnter choice : ",
                (self.shop.with_who.label_list() or "None "),
            ),
        )
        self.asking = _NO_TRADE

    def types_menu(self, g: GameWorld, d: descriptor_data) -> None:
        clear_screen(g, d)
        for i in range(NUM_ITEM_TYPES):
            write_to_output(
                g, d, str_format("@g{:>2d}@n) @c{:<20}@n  {}", i, item_types[i], "" if (i + 1) % 3 else "\r\n")
            )
        write_to_output(g, d, "@nEnter choice : ")
        self.asking = _TYPE_MENU

    def menu(self, g: GameWorld, d: descriptor_data) -> None:
        shop = self.shop
        clear_screen(g, d)
        keeper = shop.keeper is not None
        write_to_output(g, d, str_format(
            "-- Shop Number : [@c{:d}@n]\r\n@g0@n) Keeper      : [@c{:d}@n] @y{}\r\n@g1@n) Open 1      : @c{:>4d}@n          @g2@n) Close 1     : @c{:>4d}\r\n@g3@n) Open 2      : @c{:>4d}@n          @g4@n) Close 2     : @c{:>4d}\r\n@g5@n) Sell rate   : @c{:>1.2f}@n          @g6@n) Buy rate    : @c{:>1.2f}\r\n@g7@n) Keeper no item : @y{}\r\n@g8@n) Player no item : @y{}\r\n@g9@n) Keeper no cash : @y{}\r\n@gA@n) Player no cash : @y{}\r\n@gB@n) Keeper no buy  : @y{}\r\n@gC@n) Buy success    : @y{}\r\n@gD@n) Sell success   : @y{}\r\n@gE@n) No Trade With  : @c{}\r\n@gF@n) Shop flags     : @c{}\r\n@gR@n) Rooms Menu\r\n@gP@n) Products Menu\r\n@gT@n) Accept Types Menu\r\n@gW@n) Copy Shop\r\n@gQ@n) Quit\r\nEnter Choice : ",
            self.number, nn(mob_index_of(g, shop.keeper)).vnum.value if keeper else -1,
            char_get_sdesc(nn(mob_proto_of(g, shop.keeper))) if keeper else "None", shop.open1, shop.close1, shop.open2, shop.close2,
            shop.profit_buy, shop.profit_sell, shop.no_such_item1, shop.no_such_item2, shop.missing_cash1, shop.missing_cash2,
            shop.do_not_buy, shop.message_buy, shop.message_sell, (shop.with_who.label_list() or "None "), (shop.bitvector.mask_label_list() or "None ")))  # fmt: skip
        self.asking = _MAIN_MENU

    def main_menu_choice(self, g: GameWorld, d: descriptor_data, line: str) -> None:
        key = line[:1].lower()
        f = next((f for f in _FIELDS if f.key == key), None)
        if key and f is not None:
            self.asking = f.asks
            write_to_output(g, d, "\r\nEnter new text :\r\n] " if f.kind == "str" else "\r\nEnter new value : ")
            return
        if key == "q":
            if self.changed:
                write_to_output(g, d, "Do you wish to save your changes? : ")
                self.asking = _CONFIRM_SAVE
            else:
                leave_olc(g, d)
        elif key == "0":
            self.asking = _KEEPER
            write_to_output(g, d, "Enter vnum number of shop keeper : ")
        elif key == "e":
            self.no_trade_menu(g, d)
        elif key == "f":
            self.flags_menu(g, d)
        elif key == "r":
            self.rooms_menu(g, d)
        elif key == "p":
            self.products_menu(g, d)
        elif key == "t":
            self.namelist_menu(g, d)
        elif key == "w":
            write_to_output(g, d, "Copy what shop? ")
            self.asking = _COPY
        else:
            self.menu(g, d)

    def save_answer(self, g: GameWorld, d: descriptor_data, line: str) -> None:
        save = yes_or_no(line)
        if save is None:
            write_to_output(g, d, "Invalid choice!\r\nDo you wish to save your changes? : ")
            return
        ch = nn(d.character)
        if save:
            self.shop.vnum = self.number
            add_shop(g, self.shop)
            mudlog(
                g,
                LOG_CMP,
                max(ADMLVL_BUILDER, char_get_invis_level(g, ch)),
                True,
                "OLC: {} edits shop {:d}",
                char_get_name(ch),
                self.number,
            )
            if g.config_info.operation.auto_save_olc:
                save_shops(g, find_zone_by_thing(g, self.number.value))
                write_to_output(g, d, "Shop saved to disk.\r\n")
            else:
                write_to_output(g, d, "Shop saved to memory.\r\n")
        leave_olc(g, d)

    def set(self, g: GameWorld, d: descriptor_data, f: _field, line: str) -> None:
        """Stores the answer to one of the main menu's fields"""
        shop = self.shop
        if f.kind == "int":
            setattr(shop, f.where, _limit(parse_int(line), 0, 28))
        elif f.kind == "float":
            _, value = scan_float(line, getattr(shop, f.where))
            setattr(shop, f.where, value)
        else:
            setattr(shop, f.where, set_npc_message(g, d, getattr(shop, f.where), smash_tilde(line), f.allow_int))

    def parse(self, g: GameWorld, d: descriptor_data, line: str) -> None:
        if self.takes_numbers() and minus_without_digit(line):
            write_to_output(g, d, "Field must be numerical, try again : ")
            return
        n = parse_int(line)
        shop = self.shop
        a = self.asking
        key = line[:1].lower()
        if a == _CONFIRM_SAVE:
            self.save_answer(g, d, line)
            return
        if a == _MAIN_MENU:
            self.main_menu_choice(g, d, line)
            return
        if a == _NAMELIST_MENU:
            if key == "a":
                self.types_menu(g, d)
                return
            if key == "d":
                write_to_output(g, d, "\r\nDelete which entry? : ")
                self.asking = _DELETE_TYPE
                return
        elif a == _PRODUCTS_MENU:
            if key == "a":
                write_to_output(g, d, "\r\nEnter new product vnum number : ")
                self.asking = _NEW_PRODUCT
                return
            if key == "d":
                write_to_output(g, d, "\r\nDelete which product? : ")
                self.asking = _DELETE_PRODUCT
                return
        elif a == _ROOMS_MENU:
            if key == "a":
                write_to_output(g, d, "\r\nEnter new room vnum number : ")
                self.asking = _NEW_ROOM
                return
            if key == "c":
                self.compact_rooms_menu(g, d)
                return
            if key == "l":
                self.rooms_menu(g, d)
                return
            if key == "d":
                write_to_output(g, d, "\r\nDelete which room? : ")
                self.asking = _DELETE_ROOM
                return
        elif a == _NAMELIST:
            shop.type.append(shop_buy_data(type=self.new_type, keywords=smash_tilde(line)))
            self.namelist_menu(g, d)
            return
        elif a == _KEEPER:
            keeper = vnum_or_none(mob_vnum, n)  # -1 for none
            if keeper is not None and mob_proto_of(g, keeper) is None:
                write_to_output(g, d, "That mobile does not exist, try again : ")
                return
            shop.keeper = keeper
            if keeper is not None:  # the keeper's own special goes behind the shop's
                index = nn(mob_index_of(g, keeper))
                shop.func = index.func if index.func is not shop_keeper else None
                index.func = shop_keeper
        elif a == _TYPE_MENU:
            self.new_type = _limit(n, 0, NUM_ITEM_TYPES - 1)
            write_to_output(g, d, "Enter namelist (return for none) :-\r\n] ")
            self.asking = _NAMELIST
            return
        elif a == _DELETE_TYPE:
            _erase_at(shop.type, n)  # type: ignore[arg-type]
            self.namelist_menu(g, d)
            return
        elif a == _NEW_PRODUCT:
            if n != -1 and obj_proto_of(g, obj_vnum(n)) is None:  # -1 adds nothing
                write_to_output(g, d, "That object does not exist, try again : ")
                return
            if n > 0:
                shop.producing.append(obj_vnum(n))
            self.products_menu(g, d)
            return
        elif a == _DELETE_PRODUCT:
            _erase_at(shop.producing, n)  # type: ignore[arg-type]
            self.products_menu(g, d)
            return
        elif a == _NEW_ROOM:
            if n != -1 and room_of(g, room_vnum(n)) is None:  # -1 adds no room
                write_to_output(g, d, "That room does not exist, try again : ")
                return
            if n >= 0:
                shop.in_room.append(room_vnum(n))
            self.rooms_menu(g, d)
            return
        elif a == _DELETE_ROOM:
            _erase_at(shop.in_room, n)  # type: ignore[arg-type]
            self.rooms_menu(g, d)
            return
        elif a == _SHOP_FLAGS:
            flag = _limit(n, 0, NUM_SHOP_FLAGS)
            if flag > 0:
                shop.bitvector = shop.bitvector.toggled_bit(flag - 1)  # 1 to NUM_SHOP_FLAGS
                self.flags_menu(g, d)
                return
        elif a == _NO_TRADE:
            trader = _limit(n, 0, NUM_TRADERS)
            if trader > 0:
                shop.with_who ^= nn(TradeFlag.from_bit(trader - 1))  # 0 to NUM_TRADERS - 1
                self.no_trade_menu(g, d)
                return
        elif a == _COPY:
            source = find_shop(g, shop_vnum(n))
            if source is not None:
                copy_shop(shop, source)
            else:
                write_to_output(g, d, "That shop does not exist.\r\n")
        else:
            f = _field_asked(a)
            if f is not None:
                self.set(g, d, f, line)
        self.done(g, d)

    def help_context(self, d: descriptor_data) -> int | None:
        f = _field_asked(self.asking)
        if f is not None:
            return f.context
        return _CONTEXTS.get(self.asking)


def start_shop_editor(g: GameWorld, d: descriptor_data, editor: shop_editor, number: int) -> None:
    """The end of do_oasis_sedit(): the shop (or a new one) copied into the editor, and its menu."""
    ch = nn(d.character)
    editor.number = shop_vnum(number)
    existing = find_shop(g, editor.number)
    if existing is not None:
        copy_shop(editor.shop, existing)
    else:
        editor.edit_new()
    editor.menu(g, d)
    begin_editing(g, d, CON_SEDIT)
    mudlog(g, LOG_BRF, ADMLVL_IMMORT, True, "OLC: {} starts editing zone {:d} allowed zone {:d}", char_get_name(ch), nn(editor.zone).number,
           raw_or_none(char_get_olc_zone(g, ch)))  # fmt: skip

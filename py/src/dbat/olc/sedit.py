"""OasisOLC, shops, as libs/dbat/src/olc/sedit.cpp: the shop editor, a copy of one shop put into the world when saved.
(Original author: Levork; Harvey Gilpin, George Greer.)"""

from __future__ import annotations

from dataclasses import dataclass

from dbat.consts import (
    NUM_SHOP_FLAGS,
    NUM_TRADERS,
    AdminLevel,
    ConnectionState,
    ContextHelp,
    ItemType,
    LogLevel,
    ShopFlag,
    ShopMessage,
    TradeFlag,
    shop_default_msgs,
)
from dbat.entities import Shop, Zone
from dbat.olc.editor import Editor
from dbat.olc.fields import Field, FieldKind, fields
from dbat.olc.genshp import add_shop, copy_shop, set_npc_message
from dbat.olc.session import log_stops_editing, yes_or_no
from dbat.olc.text_editor import smash_tilde
from dbat.storage.world import save_shops
from dbat.structs import descriptor_data, mob_vnum, obj_vnum, room_vnum, shop_buy_data, shop_vnum
from dbat.systems.spec_procs import shop_keeper
from dbat.util.asserts import nn
from dbat.util.cscan import scan_float
from dbat.util.log import mudlog
from dbat.util.stringutils import parse_int
from dbat.vnum import raw_or_none, vnum_or_none

__all__ = ["ShopEditor", "start_shop_editor"]


def _limit(n: int, lo: int, hi: int) -> int:
    return lo if n < lo else hi if n > hi else n


@dataclass(frozen=True, slots=True)
class _field:
    """A field the main menu asks for straight away: its key, and where the answer goes"""

    key: str
    context: ContextHelp
    where: str  # the shop's field
    kind: str  # "int" (an hour), "float" (a rate), or "str" (a message)
    allow_int: bool = False  # a message that may give the price (%d)


_FIELDS = (
    _field("1", ContextHelp.SEDIT_OPEN1, "open1", "int"),
    _field("2", ContextHelp.SEDIT_CLOSE1, "close1", "int"),
    _field("3", ContextHelp.SEDIT_OPEN2, "open2", "int"),
    _field("4", ContextHelp.SEDIT_CLOSE2, "close2", "int"),
    _field("5", ContextHelp.SEDIT_BUY_PROFIT, "profit_buy", "float"),
    _field("6", ContextHelp.SEDIT_SELL_PROFIT, "profit_sell", "float"),
    _field("7", ContextHelp.SEDIT_NOITEM1, "no_such_item1", "str"),
    _field("8", ContextHelp.SEDIT_NOITEM2, "no_such_item2", "str"),
    _field("9", ContextHelp.SEDIT_NOCASH1, "missing_cash1", "str"),
    _field("a", ContextHelp.SEDIT_NOCASH2, "missing_cash2", "str"),
    _field("b", ContextHelp.SEDIT_NOBUY, "do_not_buy", "str"),
    _field("c", ContextHelp.SEDIT_BUY, "message_buy", "str", True),
    _field("d", ContextHelp.SEDIT_SELL, "message_sell", "str", True),
)


def _described(f: _field) -> Field:
    """A main menu field, as the field table describes it"""
    if f.kind == "int":
        return Field(f.where, FieldKind.NUMBER, f.where, f.context, low=0, high=28)
    return Field(f.where, FieldKind.DECIMAL if f.kind == "float" else FieldKind.TEXT, f.where, f.context)


fields(
    Shop,
    Field("keeper", FieldKind.VNUM, "Keeper", ContextHelp.SEDIT_KEEPER),
    *(_described(f) for f in _FIELDS),
    Field("with_who", FieldKind.FLAGS, "No Trade With", ContextHelp.SEDIT_NOTRADE, choices=TradeFlag),
    Field("bitvector", FieldKind.FLAGS, "Shop flags", ContextHelp.SEDIT_SHOP_FLAGS, choices=ShopFlag),
    Field("in_room", FieldKind.LIST, "Rooms Menu", ContextHelp.SEDIT_ROOMS_MENU),
    Field("producing", FieldKind.LIST, "Products Menu", ContextHelp.SEDIT_PRODUCTS_MENU),
    Field("type", FieldKind.LIST, "Accept Types Menu", ContextHelp.SEDIT_NAMELIST_MENU),
)


def _erase_at(items: list[object], n: int) -> None:
    """Removes the entry the builder numbered n, if there is one"""
    if 0 <= n < len(items):
        del items[n]


class ShopEditor(Editor):
    """The shop editor: a copy of one shop, put into the world when saved"""

    def __init__(self, d: descriptor_data) -> None:
        super().__init__(d)
        self.zone: Zone | None = None
        self.number = shop_vnum(0)  # set before the editor is shown
        self.shop = Shop(d.world)
        self.new_type = ItemType.UNDEFINED  # the item type of the namelist being added
        self.changed = False

    def log_leave(self) -> None:
        log_stops_editing(self.d, nn(self.zone).number)

    def edit_new(self) -> None:
        """A new shop sells nothing, nowhere, and buys nothing, until the builder says otherwise"""
        shop = self.shop = Shop(self.world)
        shop.keeper = None
        shop.close1 = 28
        shop.profit_buy = 1.0
        shop.profit_sell = 1.0
        shop.no_such_item1 = shop_default_msgs[ShopMessage.NOITEM1.id]
        shop.no_such_item2 = shop_default_msgs[ShopMessage.NOITEM2.id]
        shop.missing_cash1 = shop_default_msgs[ShopMessage.NOCASH1.id]
        shop.missing_cash2 = shop_default_msgs[ShopMessage.NOCASH2.id]
        shop.do_not_buy = shop_default_msgs[ShopMessage.NOBUY.id]
        shop.message_buy = shop_default_msgs[ShopMessage.BUY.id]
        shop.message_sell = shop_default_msgs[ShopMessage.SELL.id]
        shop.with_who = shop.with_who.with_flag(TradeFlag.NOBROKEN, True)

    def done(self) -> None:
        """Something was changed: back to the main menu"""
        self.changed = True
        self.menu()

    def menu(self) -> None:
        g = self.world
        shop = self.shop
        self.clear_screen()
        keeper = nn(g.mob_proto(shop.keeper)) if shop.keeper is not None else None
        self.send(
            "-- Shop Number : [@c{:d}@n]\r\n"
            "@g0@n) Keeper      : [@c{:d}@n] @y{}\r\n"
            "@g1@n) Open 1      : @c{:>4d}@n          @g2@n) Close 1     : @c{:>4d}\r\n"
            "@g3@n) Open 2      : @c{:>4d}@n          @g4@n) Close 2     : @c{:>4d}\r\n"
            "@g5@n) Sell rate   : @c{:>1.2f}@n          @g6@n) Buy rate    : @c{:>1.2f}\r\n"
            "@g7@n) Keeper no item : @y{}\r\n"
            "@g8@n) Player no item : @y{}\r\n"
            "@g9@n) Keeper no cash : @y{}\r\n"
            "@gA@n) Player no cash : @y{}\r\n"
            "@gB@n) Keeper no buy  : @y{}\r\n"
            "@gC@n) Buy success    : @y{}\r\n"
            "@gD@n) Sell success   : @y{}\r\n"
            "@gE@n) No Trade With  : @c{}\r\n"
            "@gF@n) Shop flags     : @c{}\r\n"
            "@gR@n) Rooms Menu\r\n@gP@n) Products Menu\r\n@gT@n) Accept Types Menu\r\n@gW@n) Copy Shop\r\n"
            "@gQ@n) Quit\r\nEnter Choice : ",
            self.number, keeper.vnum.value if keeper is not None else -1,
            keeper.short_descr if keeper is not None else "None", shop.open1, shop.close1, shop.open2, shop.close2,
            shop.profit_buy, shop.profit_sell, shop.no_such_item1, shop.no_such_item2, shop.missing_cash1,
            shop.missing_cash2, shop.do_not_buy, shop.message_buy, shop.message_sell,
            (shop.with_who.label_list() or "None "), (shop.bitvector.mask_label_list() or "None "),
        )  # fmt: skip
        self.ask(self.main_choice, help=ContextHelp.SEDIT_MAIN_MENU)

    def main_choice(self, line: str) -> None:
        key = line[:1].lower()
        f = next((f for f in _FIELDS if f.key == key), None)
        if key and f is not None:
            if f.kind == "str":
                self.ask(lambda typed: self.set_field(f, typed), "\r\nEnter new text :\r\n] ", f.context)
            else:
                self.ask_number(lambda typed: self.set_field(f, typed), "\r\nEnter new value : ", f.context)
            return
        match key:
            case "q":
                if self.changed:
                    self.ask(
                        self.save_answer, "Do you wish to save your changes? : ", ContextHelp.SEDIT_CONFIRM_SAVESTRING
                    )
                else:
                    self.leave()
            case "0":
                self.ask_number(self.set_keeper, "Enter vnum number of shop keeper : ", ContextHelp.SEDIT_KEEPER)
            case "e":
                self.no_trade_menu()
            case "f":
                self.flags_menu()
            case "r":
                self.rooms_menu()
            case "p":
                self.products_menu()
            case "t":
                self.namelist_menu()
            case "w":
                self.ask_number(self.copy_from, "Copy what shop? ")
            case _:
                self.menu()

    def save_answer(self, line: str) -> None:
        g = self.world
        save = yes_or_no(line)
        if save is None:
            self.send("Invalid choice!\r\nDo you wish to save your changes? : ")
            return
        ch = self.ch
        if save:
            self.shop.vnum = self.number
            add_shop(self.shop)
            mudlog(g, LogLevel.COMPLETE, max(AdminLevel.BUILDER, ch.invis_level), True, "OLC: {} edits shop {:d}",
                   ch.display_name(), self.number)  # fmt: skip
            if g.config_info.operation.auto_save_olc:
                save_shops(g, g.zone_holding(self.number.value))
                self.send("Shop saved to disk.\r\n")
            else:
                self.send("Shop saved to memory.\r\n")
        self.leave()

    def set_field(self, f: _field, line: str) -> None:
        """Stores the answer to one of the main menu's fields"""
        shop = self.shop
        if f.kind == "int":
            setattr(shop, f.where, _limit(parse_int(line), 0, 28))
        elif f.kind == "float":
            _, value = scan_float(line, getattr(shop, f.where))
            setattr(shop, f.where, value)
        else:
            setattr(shop, f.where, set_npc_message(self.d, getattr(shop, f.where), smash_tilde(line), f.allow_int))
        self.done()

    def set_keeper(self, line: str) -> None:
        g = self.world
        shop = self.shop
        keeper = vnum_or_none(mob_vnum, parse_int(line))  # -1 for none
        if keeper is not None and g.mob_proto(keeper) is None:
            self.send("That mobile does not exist, try again : ")
            return
        shop.keeper = keeper
        if keeper is not None:  # the keeper's own special goes behind the shop's
            index = nn(g.mob_proto(keeper))
            shop.func = index.func if index.func is not shop_keeper else None
            index.func = shop_keeper
        self.done()

    def copy_from(self, line: str) -> None:
        source = self.world.shop(shop_vnum(parse_int(line)))
        if source is not None:
            copy_shop(self.shop, source)
        else:
            self.send("That shop does not exist.\r\n")
        self.done()

    # ---- the flags ----

    def flags_menu(self) -> None:
        self.clear_screen()
        for i in range(NUM_SHOP_FLAGS):
            self.send("@g{:>2d}@n) {:<20.20}   {}", i + 1, ShopFlag.labels()[i], "" if (i + 1) % 2 else "\r\n")
        self.send(
            "\r\nCurrent Shop Flags : @c{}@n\r\nEnter choice : ", (self.shop.bitvector.mask_label_list() or "None ")
        )
        self.ask_number(self.toggle_flag, help=ContextHelp.SEDIT_SHOP_FLAGS)

    def toggle_flag(self, line: str) -> None:
        flag = _limit(parse_int(line), 0, NUM_SHOP_FLAGS)
        if flag > 0:
            self.shop.bitvector = self.shop.bitvector.toggled_bit(flag - 1)  # 1 to NUM_SHOP_FLAGS
            self.flags_menu()
            return
        self.done()

    def no_trade_menu(self) -> None:
        self.clear_screen()
        for i in range(NUM_TRADERS):
            self.send("@g{:>2d}@n) {:<20.20}   {}", i + 1, TradeFlag.labels()[i], "" if (i + 1) % 2 else "\r\n")
        self.send(
            "\r\nCurrently won't trade with: @c{}@n\r\nEnter choice : ", (self.shop.with_who.label_list() or "None ")
        )
        self.ask_number(self.toggle_trader, help=ContextHelp.SEDIT_NOTRADE)

    def toggle_trader(self, line: str) -> None:
        trader = _limit(parse_int(line), 0, NUM_TRADERS)
        if trader > 0:
            self.shop.with_who ^= nn(TradeFlag.from_bit(trader - 1))  # 0 to NUM_TRADERS - 1
            self.no_trade_menu()
            return
        self.done()

    # ---- the products ----

    def products_menu(self) -> None:
        g = self.world
        self.clear_screen()
        self.send("##     VNUM     Product\r\n")
        for i, p in enumerate(self.shop.producing):
            proto = nn(g.obj_proto(p))
            self.send("{:>2d} - [@c{:>5d}@n] - @y{}@n\r\n", i, proto.vnum, proto.short_description)
        self.send("\r\n@gA@n) Add a new product.\r\n@gD@n) Delete a product.\r\n@gQ@n) Quit\r\nEnter choice : ")
        self.ask(self.products_choice, help=ContextHelp.SEDIT_PRODUCTS_MENU)

    def products_choice(self, line: str) -> None:
        match line[:1].lower():
            case "a":
                self.ask_number(self.new_product, "\r\nEnter new product vnum number : ", ContextHelp.SEDIT_NEW_PRODUCT)
            case "d":
                self.ask_number(self.delete_product, "\r\nDelete which product? : ", ContextHelp.SEDIT_DELETE_PRODUCT)
            case _:
                self.done()

    def new_product(self, line: str) -> None:
        n = parse_int(line)
        if n != -1 and self.world.obj_proto(obj_vnum(n)) is None:  # -1 adds nothing
            self.send("That object does not exist, try again : ")
            return
        if n > 0:
            self.shop.producing.append(obj_vnum(n))
        self.products_menu()

    def delete_product(self, line: str) -> None:
        _erase_at(self.shop.producing, parse_int(line))  # type: ignore[arg-type]
        self.products_menu()

    # ---- the rooms ----

    def rooms_menu(self) -> None:
        g = self.world
        self.clear_screen()
        self.send("##     VNUM     Room\r\n\r\n")
        for i, r in enumerate(self.shop.in_room):
            room = g.room(r)
            if room is not None:
                self.send("{:>2d} - [@c{:>5d}@n] - @y{}@n\r\n", i, r, room.name)
            else:
                self.send("{:>2d} - [@R!Removed Room!@n]\r\n", i)
        self.send("\r\n@gA@n) Add a new room.\r\n@gD@n) Delete a room.\r\n@gC@n) Compact Display.\r\n@gQ@n) Quit\r\n"
                  "Enter choice : ")  # fmt: skip
        self.ask(self.rooms_choice, help=ContextHelp.SEDIT_ROOMS_MENU)

    def compact_rooms_menu(self) -> None:
        self.clear_screen()
        for i, r in enumerate(self.shop.in_room):
            self.send("{:>2d} - [@c{:>5d}@n]  | {}", i, r, "" if (i + 1) % 5 else "\r\n")
        self.send("\r\n@gA@n) Add a new room.\r\n@gD@n) Delete a room.\r\n@gL@n) Long display.\r\n@gQ@n) Quit\r\n"
                  "Enter choice : ")  # fmt: skip
        self.ask(self.rooms_choice, help=ContextHelp.SEDIT_ROOMS_MENU)

    def rooms_choice(self, line: str) -> None:
        match line[:1].lower():
            case "a":
                self.ask_number(self.new_room, "\r\nEnter new room vnum number : ", ContextHelp.SEDIT_NEW_ROOM)
            case "c":
                self.compact_rooms_menu()
            case "l":
                self.rooms_menu()
            case "d":
                self.ask_number(self.delete_room, "\r\nDelete which room? : ", ContextHelp.SEDIT_DELETE_ROOM)
            case _:
                self.done()

    def new_room(self, line: str) -> None:
        n = parse_int(line)
        if n != -1 and self.world.room(room_vnum(n)) is None:  # -1 adds no room
            self.send("That room does not exist, try again : ")
            return
        if n >= 0:
            self.shop.in_room.append(room_vnum(n))
        self.rooms_menu()

    def delete_room(self, line: str) -> None:
        _erase_at(self.shop.in_room, parse_int(line))  # type: ignore[arg-type]
        self.rooms_menu()

    # ---- what it buys ----

    def namelist_menu(self) -> None:
        self.clear_screen()
        self.send("##              Type   Namelist\r\n\r\n")
        for i, t in enumerate(self.shop.type):
            self.send("{:>2d} - @c{:>15}@n - @y{}@n\r\n", i, t.type.label, t.keywords or "<None>")
        self.send("\r\n@gA@n) Add a new entry.\r\n@gD@n) Delete an entry.\r\n@gQ@n) Quit\r\nEnter choice : ")
        self.ask(self.namelist_choice, help=ContextHelp.SEDIT_NAMELIST_MENU)

    def namelist_choice(self, line: str) -> None:
        match line[:1].lower():
            case "a":
                self.types_menu()
            case "d":
                self.ask_number(self.delete_type, "\r\nDelete which entry? : ", ContextHelp.SEDIT_DELETE_TYPE)
            case _:
                self.done()

    def types_menu(self) -> None:
        self.clear_screen()
        for i in ItemType:
            self.send("@g{:>2d}@n) @c{:<20}@n  {}", i.id, i.label, "" if (i.id + 1) % 3 else "\r\n")
        self.send("@nEnter choice : ")
        self.ask_number(self.set_new_type, help=ContextHelp.SEDIT_TYPE_MENU)

    def set_new_type(self, line: str) -> None:
        self.new_type = nn(ItemType.by_id(_limit(parse_int(line), 0, len(ItemType) - 1)))
        self.ask(self.add_namelist, "Enter namelist (return for none) :-\r\n] ", ContextHelp.SEDIT_NAMELIST)

    def add_namelist(self, line: str) -> None:
        self.shop.type.append(shop_buy_data(type=self.new_type, keywords=smash_tilde(line)))
        self.namelist_menu()

    def delete_type(self, line: str) -> None:
        _erase_at(self.shop.type, parse_int(line))  # type: ignore[arg-type]
        self.namelist_menu()


def start_shop_editor(d: descriptor_data, editor: ShopEditor, number: int) -> None:
    """The end of do_oasis_sedit(): the shop (or a new one) copied into the editor, and its menu."""
    g = d.world
    ch = editor.ch
    editor.number = shop_vnum(number)
    existing = g.shop(editor.number)
    if existing is not None:
        copy_shop(editor.shop, existing)
    else:
        editor.edit_new()
    editor.menu()
    editor.open(ConnectionState.SEDIT)
    mudlog(g, LogLevel.BRIEF, AdminLevel.IMMORTAL, True, "OLC: {} starts editing zone {:d} allowed zone {:d}",
           ch.display_name(), nn(editor.zone).number, raw_or_none(ch.olc_zone))  # fmt: skip

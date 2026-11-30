"""The shop files, world/shp/<zone>.shp, as libs/dbat/src/db/world/shops.cpp. Each record is a "~" string; a shop
starts with "#<vnum>~", and only after the header string with "v3.0" in it, which says the lists end in -1 (the older
lists of fixed length are no longer read).

  CircleMUD v3.0 Shop File~
  #<vnum>~
  <object vnum>                                    what it makes, any number of them, then
  -1
  <buy profit>
  <sell profit>
  <item type>[<keywords>][;<comment>]              what it buys, as a number or a type's name, then
  -1
  <7 messages, each ending in ~>
  <temper>
  <flags>
  <keeper's mob vnum>
  <with whom it won't trade, up to 4 numbers>
  <room vnum>                                      where it is, any number of them, then
  -1
  <open> <close> <open> <close>                    one to a line
  ...
  $~
"""

from __future__ import annotations

from dbat.consts import (
    ADMLVL_GOD,
    FLAG_WORDS,
    LIST_PRODUCE,
    LIST_ROOM,
    LIST_TRADE,
    LOG_BRF,
    MAX_SHOP_OBJ,
    NUM_ITEM_TYPES,
    NUM_SHOP_MSGS,
    SHOP_MSG_BUY,
    SHOP_MSG_SELL,
    SHP_PREFIX,
    SL_SHP,
    VERSION3_TAG,
    item_types,
    shop_default_msgs,
)
from dbat.entities import Shop, Zone
from dbat.entities.character_utils import mob_index_of, mob_proto_of
from dbat.io.reader import c_atol, fields, scan_float, scan_ints, text_reader
from dbat.io.writer import text_writer
from dbat.olc.genolc import genolc_zone_bottom, in_save_list, npc_msg_format_problem, remove_from_save_list
from dbat.olc.genzon import create_world_index
from dbat.structs import GameWorld, shop_buy_data
from dbat.util.cint import int32, uint16, uint32
from dbat.util.ctype import is_digit, is_space
from dbat.util.log import mud_log, mudlog
from dbat.util.stringutils import str_eq_nocase, until_nul
from dbat.vnum import mob_vnum, obj_vnum, room_vnum, shop_vnum

__all__ = ["read_shop_file", "save_shops"]

_MESSAGES = ("no_such_item1", "no_such_item2", "do_not_buy", "missing_cash1", "missing_cash2", "message_buy",
             "message_sell")  # fmt: skip


def _read_number(reader: text_reader, vnum: shop_vnum, n: int, what: str) -> int:
    """A line read as sscanf("%d") reads it: load_error if there is none, or it doesn't start with a number. quirk: a
    line of only spaces reads as nothing, leaving n as it was."""
    line = reader.line()
    out = [n]
    if line is None or scan_ints(line, out) == 0:
        raise reader.fail(f"shop #{vnum.value:d}: expected {what}, got '{line or ''}'")
    return out[0]


def _read_real(reader: text_reader, vnum: shop_vnum, x: float, what: str) -> float:
    line = reader.line()
    if line is None:
        raise reader.fail(f"shop #{vnum.value:d}: expected {what}, got ''")
    read, x = scan_float(line, x)
    if read == 0:
        raise reader.fail(f"shop #{vnum.value:d}: expected {what}, got '{line}'")
    return x


def _add_to_list(g: GameWorld, vnum: shop_vnum, items: list[shop_buy_data], type_: int, val: int) -> tuple[bool, int]:
    """Adds an entry to one of a shop's lists, as the lists have always taken them: a negative one is passed over, a
    product with no prototype is dropped (val made -1, as the caller sees), and an item type there isn't is logged
    and dropped. Returns whether the list was full, and val."""
    if val < 0:
        return False, val
    if type_ == LIST_TRADE and val >= NUM_ITEM_TYPES:
        mud_log("SYSERR: Shop #{:d} buys item type {:d}, which doesn't exist; ignoring it.", vnum, val)
        return False, val
    if len(items) >= MAX_SHOP_OBJ:
        return True, val
    if type_ == LIST_PRODUCE and g.obj_proto.find(obj_vnum(val)) is None:
        val = -1
    if val != -1:
        items.append(shop_buy_data(type=val))
    return False, val


def _log_full_list(items: list[shop_buy_data], dropped: int) -> None:
    if dropped:  # the count includes the -1 that ended the old lists
        mud_log("SYSERR: Raise MAX_SHOP_OBJ constant in shop.hpp to {:d}", len(items) + 1 + dropped)


def _read_list(g: GameWorld, reader: text_reader, vnum: shop_vnum, type_: int, what: str) -> list[shop_buy_data]:
    """A list of numbers, one to a line, up to a negative one."""
    items: list[shop_buy_data] = []
    dropped = 0
    n = -1  # quirk: a line of spaces reads as the number before it
    while True:
        n = _read_number(reader, vnum, n, what)
        if n < 0:
            break
        full, n = _add_to_list(g, vnum, items, type_, n)
        dropped += full
    _log_full_list(items, dropped)
    return items


def _read_buy_types(g: GameWorld, reader: text_reader, vnum: shop_vnum) -> list[shop_buy_data]:
    """What a shop buys: "<type>[<keywords>]", the type a number or the start of an item type's name, each on its own
    raw line (quirk: comments and blank lines aren't passed over here), with anything after a ";" left out; up to a
    negative type, or the end of the file."""
    items: list[shop_buy_data] = []
    dropped = 0
    while True:
        raw = reader.raw_line()
        if raw is None:
            break
        buf = until_nul(raw)
        semicolon = buf.find(";")
        if semicolon != -1:
            buf = buf[:semicolon]
        elif buf:
            buf = buf[:-1]  # the line end; quirk: on a last line with none, its last character

        num = -1
        if not buf.startswith("-1"):
            for i in range(NUM_ITEM_TYPES):
                name = item_types[i]
                if len(buf) >= len(name) and str_eq_nocase(buf[: len(name)], name):
                    num = i
                    buf = buf[len(name) :]
                    break
        at = 0
        if num == -1:
            out = [num]
            scan_ints(buf, out)
            num = out[0]
            while at < len(buf) and not is_digit(buf[at]):
                at += 1
            while at < len(buf) and is_digit(buf[at]):
                at += 1
        while at < len(buf) and is_space(buf[at]):
            at += 1
        keywords = buf[at:]
        end = len(keywords)
        while end > 0 and is_space(keywords[end - 1]):
            end -= 1
        keywords = keywords[:end]

        before = len(items)
        full, num = _add_to_list(g, vnum, items, LIST_TRADE, num)
        dropped += full
        if keywords and len(items) > before:
            items[-1].keywords = keywords
        if num < 0:
            break
    _log_full_list(items, dropped)
    return items


def _read_message(reader: text_reader, vnum: shop_vnum, which: int) -> str:
    """A message, or its default if it is empty or would be an unsafe format for npc_message()."""
    text = reader.tilde_string(f"shop #{vnum.value:d}")
    if not text:
        return shop_default_msgs[which]
    problem = npc_msg_format_problem(until_nul(text), which in (SHOP_MSG_BUY, SHOP_MSG_SELL))
    if problem is not None:
        mud_log("SYSERR: Shop #{:d} message #{:d}: {}; using the default.", vnum, which, problem)
        return shop_default_msgs[which]
    return text


def _with_whom(text: str, first_slot: int, context: str, what: str) -> list[int]:
    """With whom it won't trade: numbers, with anything but digits and "-" between them, from slot first_slot; the
    words they set, and 0 for the slots after the last."""
    words: list[int] = []
    slot = first_slot
    at = 0
    while slot < FLAG_WORDS and at < len(text):
        n = [0]
        if scan_ints(text[at:], n) != 1:
            mud_log("SYSERR: Can't parse {} line in {}: '{}'", what, context, text)
            break
        words.append(uint32(n[0]))
        while at < len(text) and (is_digit(text[at]) or text[at] == "-"):
            at += 1
        while at < len(text) and not (is_digit(text[at]) or text[at] == "-"):
            at += 1
        slot += 1
    return words + [0] * (FLAG_WORDS - first_slot - len(words))


def _read_shop(g: GameWorld, reader: text_reader, vnum: shop_vnum) -> None:
    context = f"shop #{vnum.value:d} in shop file {reader.name}"
    shop = Shop()
    shop.vnum = vnum

    shop.producing = [obj_vnum(p.type) for p in _read_list(g, reader, vnum, LIST_PRODUCE, "an object it makes")]
    shop.profit_buy = _read_real(reader, vnum, shop.profit_buy, "its buy profit")
    shop.profit_sell = _read_real(reader, vnum, shop.profit_sell, "its sell profit")
    shop.type = _read_buy_types(g, reader, vnum)
    for i in range(NUM_SHOP_MSGS):
        setattr(shop, _MESSAGES[i], _read_message(reader, vnum, i))

    shop.temper1 = _read_number(reader, vnum, shop.temper1, "its temper")
    # quirk: the flags were read with "%ld" into 4 bytes, and the keeper with "%hd" into the 2 bytes after them: on
    # the builds the game has run on, the flags' long spilled its high 4 bytes into the keeper, whose low 2 bytes were
    # then the keeper read. A negative flags word thus made the keeper a vnum no mob has.
    keeper = 0
    line = reader.line()
    scanned = scan_ints(line, [0]) if line is not None else 0
    if scanned == 0:
        raise reader.fail(f"shop #{vnum.value:d}: expected its flags, got '{line or ''}'")
    if scanned == 1:
        assert line is not None
        flags = c_atol(line)
        shop.bitvector = shop.bitvector.with_word(0, uint32(flags))
        keeper = (flags & 0xFFFFFFFFFFFFFFFF) >> 32
    line = reader.line()
    scanned = scan_ints(line, [0]) if line is not None else 0
    if scanned == 0:
        raise reader.fail(f"shop #{vnum.value:d}: expected its keeper's vnum, got '{line or ''}'")
    if scanned == 1:
        assert line is not None
        keeper = (keeper & 0xFFFF0000) | uint16(c_atol(line))
    shop.keeper = mob_vnum(int32(keeper))
    if mob_proto_of(g, shop.keeper) is None:
        shop.keeper = None

    for i, w in enumerate(_with_whom(reader.line() or "", 0, context, "TRADE_WITH")):
        shop.with_who = shop.with_who.with_word(i, w)

    shop.in_room = [room_vnum(r.type) for r in _read_list(g, reader, vnum, LIST_ROOM, "a room it is in")]
    shop.open1 = _read_number(reader, vnum, shop.open1, "the hour it first opens")
    shop.close1 = _read_number(reader, vnum, shop.close1, "the hour it first closes")
    shop.open2 = _read_number(reader, vnum, shop.open2, "the hour it opens again")
    shop.close2 = _read_number(reader, vnum, shop.close2, "the hour it closes again")

    shop.bankAccount = 0
    shop.lastsort = 0
    shop.func = None
    if g.shops.find(vnum) is not None:
        mud_log("SYSERR: Shop #{:d} is defined twice; ignoring the second one.", vnum)
    else:
        g.shops.insert(vnum, shop)


def read_shop_file(g: GameWorld, reader: text_reader) -> None:
    context = f"beginning of shop file {reader.name}"
    version3 = False
    while True:
        record = reader.tilde_string(context)
        if not record:  # nothing to read, and no end of the file either
            mud_log("SYSERR: Empty record in {}; skipping it.", context)
            continue
        if record[0] == "$":
            return
        if record[0] != "#":
            if VERSION3_TAG in record:
                version3 = True
            continue  # the header, or anything else there that isn't a shop
        f = fields(record[1:])
        n = f.number(0)
        if not f.count:
            raise reader.fail(f"expected a number after the '#', got '{record}'")
        if not version3:
            raise reader.fail(
                f'shop #{n:d} comes before the "{VERSION3_TAG}" header; shops older than v3.0 aren\'t read any more'
            )
        context = f"shop #{n:d} in shop file {reader.name}"
        _read_shop(g, reader, shop_vnum(n))


def save_shops(g: GameWorld, zone: Zone | None) -> bool:
    """Writes every shop of the zone to <zone>.shp; False, having logged why, if it couldn't."""
    if zone is None:
        mud_log("SYSERR: no zone given.")
        return False
    out = text_writer(f"{SHP_PREFIX}{zone.number.value:d}.shp")
    out.write("CircleMUD v3.0 Shop File~\n")
    for vnum in g.shops.vnums_in(shop_vnum(genolc_zone_bottom(g, zone)), shop_vnum(zone.top)):
        shop = g.shops.find(vnum)
        if shop is None:
            continue
        out.write(f"#{vnum.value:d}~\n")
        for product in shop.producing:
            out.write(f"{product.value:d}\n")
        out.write(f"-1\n{shop.profit_buy:>1.2f}\n{shop.profit_sell:>1.2f}\n")
        for buy in shop.type:
            out.write(f"{buy.type:d}{buy.keywords}\n")
        out.write("-1\n")
        keeper = -1
        if shop.keeper is not None:
            index = mob_index_of(g, shop.keeper)
            assert index is not None
            keeper = index.vnum.value
        for i, default in enumerate(("%s Ke?!",) * 5 + ("%s Ke?! %d?",) * 2):
            out.write(f"{getattr(shop, _MESSAGES[i]) or default}~\n")
        out.write(f"{shop.temper1:d}\n{int32(shop.bitvector.word(0)):d}\n{keeper:d}\n")  # the flags as signed
        out.write(" ".join(f"{int32(shop.with_who.word(i)):d}" for i in range(FLAG_WORDS)) + "\n")
        for room in shop.in_room:
            out.write(f"{room.value:d}\n")
        out.write(f"-1\n{shop.open1:d}\n{shop.close1:d}\n{shop.open2:d}\n{shop.close2:d}\n")
    out.write("$~\n")
    if not out.commit():
        mudlog(g, LOG_BRF, ADMLVL_GOD, True, "SYSERR: OLC: Cannot open shop file!")
        return False
    if in_save_list(g, zone.number, SL_SHP):
        remove_from_save_list(g, zone.number, SL_SHP)
        create_world_index(g, zone.number, "shp")
        mud_log("GenOLC: save_shops: Saving shops '{}'", out.path)
    return True

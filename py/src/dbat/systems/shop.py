"""Shops, as libs/dbat/src/systems/shop.cpp: assigning the shopkeepers, and the shopping they do for shop_keeper()
(buying, selling, valuing, listing and appraising), and the shop listings immortals look at."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dataclasses import dataclass, field

from dbat.commands.command import acmd
from dbat.commands.other.rp import log_imm_action
from dbat.consts import (
    APPLY_FEAT,
    APPLY_SKILL,
    BONUS_IMPULSE,
    BONUS_THRIFTY,
    ITEM_PLANT,
    ITEM_STAFF,
    ITEM_WAND,
    ITEM_WEAPON,
    MAX_OBJ_AFFECT,
    MAX_OPER,
    MAX_OUTSIDE_BANK,
    MIN_OUTSIDE_BANK,
    MSG_CLOSED_FOR_DAY,
    MSG_NO_BUY_BROKEN,
    MSG_NO_SEE_CHAR,
    MSG_NO_SELL_ALIGN,
    MSG_NO_SELL_CLASS,
    MSG_NO_SELL_RACE,
    MSG_NO_STEAL_HERE,
    MSG_NO_USED_WANDSTAFF,
    MSG_NOT_OPEN_YET,
    MSG_NOT_REOPEN_YET,
    NUM_TRADER_NAMES,
    OBJECT_DEAD,
    OBJECT_NOTOK,
    OBJECT_NOVAL,
    OBJECT_OK,
    OPER_AND,
    OPER_CLOSE_PAREN,
    OPER_NOT,
    OPER_OPEN_PAREN,
    OPER_OR,
    PULSE_2SEC,
    SCMD_EMOTE,
    SKILL_APPRAISE,
    VAL_ALL_HEALTH,
    VAL_MAXMATURE,
    VAL_WAND_CHARGES,
    VAL_WAND_MAXCHARGES,
    VAL_WATERLEVEL,
    act_to,
    admin_flag,
    apply_types,
    extra_bits,
    extra_flag,
    item_types,
    shop_flag,
    size_names,
    trade_flag,
)
from dbat.entities.accessors import (
    char_get_alignment,
    char_get_bank_gold,
    char_get_bonuses,
    char_get_carry_items,
    char_get_carry_weight,
    char_get_gold,
    char_set_bank_gold,
    char_set_gold,
    char_set_wait,
    obj_get_cost,
    obj_get_level,
    obj_get_name,
    obj_get_short_description,
    obj_get_size,
    obj_get_type_flag,
    obj_get_value,
    obj_get_weight,
    obj_set_value,
)
from dbat.entities.character_utils import (
    char_adm_flagged,
    char_can_carry_n,
    char_can_see,
    char_can_see_obj,
    char_get_name,
    char_get_skill,
    char_gold_carry,
    char_is_andsix,
    char_is_arlian,
    char_is_assassin,
    char_is_bardock,
    char_is_blackguard,
    char_is_dabura,
    char_is_dragon_disciple,
    char_is_duelist,
    char_is_dwarven_defender,
    char_is_eldritch_knight,
    char_is_frieza,
    char_is_ginyu,
    char_is_hierophant,
    char_is_horizon_walker,
    char_is_human,
    char_is_icer,
    char_is_jinto,
    char_is_kabito,
    char_is_konatsu,
    char_is_krane,
    char_is_kurzak,
    char_is_loremaster,
    char_is_mystic_theurge,
    char_is_nail,
    char_is_npc,
    char_is_piccolo,
    char_is_roshi,
    char_is_saiyan,
    char_is_shadowdancer,
    char_is_tapion,
    char_is_thaumaturgist,
    char_is_tsuna,
    getMaxCarryWeight,
    improve_skill,
    mob_index_of,
    mob_proto_of,
    send_to_char,
    send_to_imm,
)
from dbat.entities.iterate import char_inventory, each_char, each_obj, first_obj, obj_list
from dbat.entities.object_utils import obj_extra_flagged
from dbat.entities.objects import add_unique_id, obj_get_vnum, obj_index_of, obj_proto_of, read_object
from dbat.entities.relocate import obj_from_char, obj_to_char
from dbat.entities.room_utils import room_get_name, room_of
from dbat.flag_set import flag_count, flag_from_index, flag_mask_names, flag_names
from dbat.name_table import name_table, type_name
from dbat.net.messages import act, act_target
from dbat.structs import GameWorld, char_data, id_list, obj_data, room_vnum, shop_data
from dbat.systems.search import get_number, get_obj_in_list_num, get_obj_in_list_vis, isname, search_target
from dbat.util.args import take_arg
from dbat.util.cfloat import float32
from dbat.util.cint import int32, nn
from dbat.util.ctype import is_space
from dbat.util.formatting import printf_width, str_format
from dbat.util.log import mud_log
from dbat.util.rng import rand_number
from dbat.util.stringutils import (
    AN,
    CAP,
    add_commas,
    count_color_chars,
    fname,
    is_number,
    parse_int,
    search_replace,
    str_eq_nocase,
    until_nul,
)
from dbat.vnum import raw_or_none, vnum_range
lazy from dbat.entities.extract import extract_obj  # lazy: extract saves objects, which reach the shops

__all__ = [
    "assign_the_shopkeepers",
    "count_shops",
    "npc_message",
    "ok_shop_room",
    "shop_command",
    "shop_producing",
    "show_shops",
    "trade_letters",
]

_OPERATOR_STR = ("[({", "])}", "|+", "&*", "^'")

# Constant list for printing out who we sell to
trade_letters = name_table(
    (
        "No Good", "No Evil", "No Neutral",  # First, the alignment based ones
        "No Roshi", "No Piccolo", "No Krane", "No Nail",  # Then the class based ones
        "No Human", "No Icer", "No Saiyan", "No Konatsu", "No Namek", "No Mutant", "No Kanassan", "No Bio",  # And finally the race based ones
        "No Android", "No Demon", "No Majin", "No Kai", "No Truffle", "No Goblin", "No Animal", "No Orc", "No Snake",
        "No Halfbreed", "No Minotaur", "No Kobold", "No Lizardfolk", "No Bardock", "No Ginyu", "UNUSED",
        "Must be Roshi", "Must be Piccolo", "Must be Krane", "Must be Nail", "Must be Bardock", "Must be Ginyu",
        "No Frieza", "No Tapion", "No Android 16", "No Dabura", "No Kabito",
        "Must be Frieza", "Must be Tapion", "Must be Android 16", "Must be Dabura", "Must be Kabito", "Must be Jinto",
        "Must be Tsuna", "Must be Kurzak", "Must be Assassin", "Must be Blackguard", "Must be Dragon Disciple",
        "Must be Duelist", "Must be Dwarven Defender", "Must be Eldritch Knight", "Must be Hierophant",
        "Must be Horizon Walker", "Must be Loremaster", "Must be Mystic Theurge", "Must be Shadowdancer",
        "Must be Thaumaturgist", "No Jinto", "No Tsuna", "No Kurzak", "No Assassin", "No Blackguard",
        "No Dragon Disciple", "No Duelist", "No Dwarven Defender", "No Eldritch Knight", "No Hierophant",
        "No Horizon Walker", "No Loremaster", "No Mystic Theurge", "No Shadowdancer", "No Thaumaturgist",
    )
)  # fmt: skip


def npc_message(msg: str, name: str, amount: int = 0) -> str:
    """(genolc.cpp) A shop's message, its %s the name and its %d the amount; %% and anything else as itself."""
    out: list[str] = []
    i = 0
    while i < len(msg):
        if msg[i] != "%" or i + 1 == len(msg):
            out.append(msg[i])
        else:
            i += 1
            out.append(name if msg[i] == "s" else str(amount) if msg[i] == "d" else msg[i])
        i += 1
    return "".join(out)


def _trade_flagged(shop: shop_data, flag: trade_flag) -> bool:
    return shop.with_who.test(flag)


def _tell(g: GameWorld, keeper: char_data, text: str) -> None:
    acmd("do_tell")(g, keeper, text, g.cmd_tell, 0)


def _is_ok_char(g: GameWorld, keeper: char_data, ch: char_data, shop: shop_data) -> bool:
    if not char_can_see(g, keeper, ch):
        acmd("do_say")(g, keeper, MSG_NO_SEE_CHAR, g.cmd_say, 0)
        return False
    if char_adm_flagged(ch, admin_flag.allshops):
        return True

    align = char_get_alignment(ch)
    if (
        (align > 0 and _trade_flagged(shop, trade_flag.nogood))
        or (align < 0 and _trade_flagged(shop, trade_flag.noevil))
        or (align == 0 and _trade_flagged(shop, trade_flag.noneutral))
    ):
        _tell(g, keeper, str_format("{} {}", char_get_name(ch), MSG_NO_SELL_ALIGN))
        return False
    if char_is_npc(ch):
        return True

    classes = (
        (char_is_roshi, trade_flag.nowizard), (char_is_piccolo, trade_flag.nocleric), (char_is_krane, trade_flag.norogue),
        (char_is_bardock, trade_flag.nomonk), (char_is_ginyu, trade_flag.nopaladin), (char_is_nail, trade_flag.nofighter),
        (char_is_kabito, trade_flag.nobarbarian), (char_is_frieza, trade_flag.nosorcerer), (char_is_andsix, trade_flag.nobard),
        (char_is_dabura, trade_flag.noranger), (char_is_tapion, trade_flag.nodruid), (char_is_jinto, trade_flag.noarcane_archer),
        (char_is_tsuna, trade_flag.noarcane_trickster), (char_is_kurzak, trade_flag.noarchmage),
        (char_is_assassin, trade_flag.noassassin), (char_is_blackguard, trade_flag.noblackguard),
        (char_is_dragon_disciple, trade_flag.nodragon_disciple), (char_is_duelist, trade_flag.noduelist),
        (char_is_dwarven_defender, trade_flag.nodwarven_defender), (char_is_eldritch_knight, trade_flag.noeldritch_knight),
        (char_is_hierophant, trade_flag.nohierophant), (char_is_horizon_walker, trade_flag.nohorizon_walker),
        (char_is_loremaster, trade_flag.noloremaster), (char_is_mystic_theurge, trade_flag.nomystic_theurge),
        (char_is_shadowdancer, trade_flag.noshadowdancer), (char_is_thaumaturgist, trade_flag.nothaumaturgist),
    )  # fmt: skip
    if any(is_(ch) and _trade_flagged(shop, flag) for is_, flag in classes):
        _tell(g, keeper, str_format("{} {}", char_get_name(ch), MSG_NO_SELL_CLASS))
        return False
    races = (
        (char_is_human, trade_flag.nohuman),
        (char_is_icer, trade_flag.noicer),
        (char_is_saiyan, trade_flag.nosaiyan),
        (char_is_konatsu, trade_flag.nokonatsu),
    )
    if any(is_(ch) and _trade_flagged(shop, flag) for is_, flag in races):
        _tell(g, keeper, str_format("{} {}", char_get_name(ch), MSG_NO_SELL_RACE))
        return False
    return True


def _is_ok_obj(g: GameWorld, keeper: char_data, ch: char_data, obj: obj_data, shop: shop_data) -> bool:
    if obj_extra_flagged(obj, extra_flag.broken) and _trade_flagged(shop, trade_flag.nobroken):
        _tell(g, keeper, str_format("{} {}", char_get_name(ch), MSG_NO_BUY_BROKEN))
        return False
    if obj_extra_flagged(obj, extra_flag.forged):
        _tell(g, keeper, str_format("{} that piece of junk is an obvious forgery!", char_get_name(ch)))
        return False
    return True


def _is_open(g: GameWorld, keeper: char_data, shop: shop_data, msg: bool) -> bool:
    hours = g.time_info.hours
    buf = ""
    if shop.open1 > hours:
        buf = MSG_NOT_OPEN_YET
    elif shop.close1 < hours:
        if shop.open2 > hours:
            buf = MSG_NOT_REOPEN_YET
        elif shop.close2 < hours:
            buf = MSG_CLOSED_FOR_DAY
    if not buf:
        return True
    if msg:
        acmd("do_say")(g, keeper, buf, g.cmd_tell, 0)
    return False


def _is_ok(g: GameWorld, keeper: char_data, ch: char_data, shop: shop_data) -> bool:
    return _is_open(g, keeper, shop, True) and _is_ok_char(g, keeper, ch, shop)


@dataclass(slots=True)
class _stack:
    data: list[int] = field(default_factory=lambda: [0] * 100)
    len: int = 0

    def push(self, v: int) -> None:
        self.data[self.len] = v
        self.len += 1

    def top(self) -> int:
        return self.data[self.len - 1] if self.len > 0 else -1

    def pop(self) -> int:
        if self.len > 0:
            self.len -= 1
            return self.data[self.len]
        mud_log("SYSERR: Illegal expression {:d} in shop keyword list.", self.len)
        return 0


def _evaluate_operation(ops: _stack, vals: _stack) -> None:
    oper = ops.pop()
    if oper == OPER_NOT:
        vals.push(int(not vals.pop()))
    else:
        val1 = vals.pop()
        val2 = vals.pop()
        # Compiler would previously short-circuit these.
        if oper == OPER_AND:
            vals.push(int(bool(val1 and val2)))
        elif oper == OPER_OR:
            vals.push(int(bool(val1 or val2)))


def _find_oper_num(token: str) -> int | None:
    """The operator token is, if it is one."""
    return next((i for i in range(MAX_OPER + 1) if token in _OPERATOR_STR[i]), None)


def _evaluate_expression(obj: obj_data, expr: str) -> bool:
    """Whether obj fits a shop's keyword expression: extra flags or names, with ( ) | & and ^ for not."""
    expr = until_nul(expr)  # where the C string it was ended
    if not expr:  # Allows opening ( first.
        return True

    ops, vals = _stack(), _stack()
    at = 0
    while at < len(expr):
        if is_space(expr[at]):
            at += 1
            continue
        oper = _find_oper_num(expr[at])
        if oper is None:
            start = at
            while at < len(expr) and not is_space(expr[at]) and _find_oper_num(expr[at]) is None:
                at += 1
            name = expr[start:at]
            index = next((i for i in range(flag_count(extra_flag)) if str_eq_nocase(name, extra_bits[i])), None)
            if index is not None:
                vals.push(int(obj_extra_flagged(obj, nn(flag_from_index(extra_flag, index)))))
            else:
                vals.push(int(isname(name, obj_get_name(obj))))
        else:
            temp = oper
            if temp != OPER_OPEN_PAREN:
                while ops.top() > temp:
                    _evaluate_operation(ops, vals)
            if temp == OPER_CLOSE_PAREN:
                if ops.pop() != OPER_OPEN_PAREN:
                    mud_log("SYSERR: Illegal parenthesis in shop keyword expression.")
                    return False
            else:
                ops.push(temp)
            at += 1
    while ops.top() != -1:
        _evaluate_operation(ops, vals)
    temp = vals.pop()
    if vals.top() != -1:
        mud_log("SYSERR: Extra operands left on shop keyword expression stack.")
        return False
    return temp != 0


def _trade_with(g: GameWorld, item: obj_data, shop: shop_data) -> int:
    if obj_get_cost(item) < 1:
        return OBJECT_NOVAL
    if obj_extra_flagged(item, extra_flag.nosell):
        return OBJECT_NOTOK
    for buy in shop.type:
        if buy.type == obj_get_type_flag(item):
            if obj_get_value(item, VAL_WAND_CHARGES) == 0 and obj_get_type_flag(item) in (ITEM_WAND, ITEM_STAFF):
                return OBJECT_DEAD
            if _evaluate_expression(item, buy.keywords):
                return OBJECT_OK
    return OBJECT_NOTOK


def _same_obj(obj1: obj_data | None, obj2: obj_data | None) -> bool:
    if obj1 is None or obj2 is None:
        return obj1 is obj2
    if obj1.item_number != obj2.item_number:
        return False
    if obj_get_cost(obj1) != obj_get_cost(obj2):
        return False
    ef1, ef2 = obj1.extra_flags.copy(), obj2.extra_flags.copy()
    ef1.reset(extra_flag.unique_save)
    ef2.reset(extra_flag.unique_save)
    if ef1 != ef2:
        return False
    return all(
        a.location == b.location and a.modifier == b.modifier
        for a, b in zip(obj1.affected[:MAX_OBJ_AFFECT], obj2.affected[:MAX_OBJ_AFFECT], strict=True)
    )


def shop_producing(g: GameWorld, item: obj_data, shop: shop_data) -> bool:
    """Whether the shop makes as many of item as are bought."""
    if item.item_number is None:
        return False
    return any(_same_obj(item, obj_proto_of(g, product)) for product in shop.producing)


def _transaction_amt(arg: str) -> tuple[int, str]:
    """How many are asked for ("buy 5 3" is 5 of #3; "buy 5" is #5), and the line left."""
    amount, rest = take_arg(arg)
    if rest and amount and is_number(amount):
        return parse_int(amount), arg[
            len(amount) + 1 :
        ]  # quirk: that many from the start of the line, whatever came before the number
    return 1, arg


def _times_message(obj: obj_data | None, name: str, num: int) -> str:
    if obj is not None:
        buf = obj_get_short_description(obj)
    else:
        what = name[name.find(".") + 1 :]  # after a "2.", if there is one
        buf = str_format("{} {}", AN(what), what)
    if num > 1:
        buf += str_format(" (x {:d})", num)
    return buf


def _get_slide_obj_vis(g: GameWorld, ch: char_data, name: str, list_: id_list) -> obj_data | None:
    last_match: obj_data | None = None
    t = search_target(name)
    number = get_number(t)
    if not number:
        return None
    j = 1
    for i in obj_list(g, list_):
        if j > number:
            break
        if isname(t.name, obj_get_name(i)) and char_can_see_obj(g, ch, i) and not _same_obj(last_match, i):
            if j == number:
                return i
            last_match = i
            j += 1
    return None


def _get_hash_obj_vis(g: GameWorld, ch: char_data, name: str, list_: id_list) -> obj_data | None:
    if is_number(name):
        qindex = parse_int(name)
    elif is_number(name[1:]):  # "#3"
        qindex = parse_int(name[1:])
    else:
        return None
    last_obj: obj_data | None = None
    for loop in obj_list(g, list_):
        if char_can_see_obj(g, ch, loop) and obj_get_cost(loop) > 0 and not _same_obj(last_obj, loop):
            qindex -= 1
            if qindex == 0:
                return loop
            last_obj = loop
    return None


def _get_purchase_obj(
    g: GameWorld, ch: char_data, arg: str, keeper: char_data, shop: shop_data, msg: bool
) -> obj_data | None:
    name, _ = take_arg(arg)
    while True:
        if name.startswith("#") or is_number(name):
            obj = _get_hash_obj_vis(g, ch, name, keeper.carrying)
        else:
            obj = _get_slide_obj_vis(g, ch, name, keeper.carrying)
        if obj is None:
            if msg:
                _tell(g, keeper, npc_message(shop.no_such_item1, char_get_name(ch)))
            return None
        if obj_get_cost(obj) <= 0:
            extract_obj(g, obj)
            continue
        return obj


def _f32_times(n: int, f: float) -> float:
    """An int times a C float, as C++ does it: the int made a float, and the product a float."""
    return float32(float32(n) * float32(f))


def _buy_price(g: GameWorld, obj: obj_data, shop: shop_data, keeper: char_data, buyer: char_data) -> int:
    """What the keeper asks for obj: its cost by the shop's markup, and the buyer's traits."""
    cost = int32(int(_f32_times(obj_get_cost(obj), shop.profit_buy)))
    if not char_is_npc(buyer):
        if char_get_bonuses(buyer, BONUS_THRIFTY) > 0:
            cost = int32(int(cost + cost * 0.2)) if char_is_arlian(buyer) else int32(int(cost - cost * 0.1))
        elif char_get_bonuses(buyer, BONUS_IMPULSE):
            cost = int32(int(cost + cost * 0.25))
        elif char_is_arlian(buyer):
            cost = int32(int(cost + cost * 0.20))
    return cost


def _sell_price(g: GameWorld, obj: obj_data, shop: shop_data, keeper: char_data, seller: char_data) -> int:
    """When the shopkeeper is buying, we reverse the discount. Also make sure we don't buy for more than we sell for,
    to prevent infinite money-making."""
    sell_cost_modifier = float32(shop.profit_sell)
    buy_cost_modifier = float32(shop.profit_buy)
    sell_cost_modifier = min(sell_cost_modifier, buy_cost_modifier)

    adjust = 1.0
    vnum = obj_get_vnum(g, obj)
    for k in each_obj(g):
        if obj_get_vnum(g, k) == vnum:
            adjust -= 0.00025
    adjust = max(adjust, 0.15)

    half = float32(sell_cost_modifier / 2)
    if not char_is_npc(seller) and char_get_bonuses(seller, BONUS_THRIFTY) > 0:
        haggle = int32(int(_f32_times(obj_get_cost(obj), half)))
        if char_is_arlian(seller):
            haggle = int32(int(haggle - haggle * 0.2))
        haggle = int32(int(haggle + haggle * 0.1))
        return int32(int(haggle * adjust))
    if not char_is_npc(seller) and char_is_arlian(seller):
        haggle = int32(int(_f32_times(obj_get_cost(obj), half)))
        haggle = int32(int(haggle - haggle * 0.2))
        return int32(int(haggle * adjust))
    return int32(int(_f32_times(obj_get_cost(obj), half) * adjust))


def _shopping_app(g: GameWorld, arg: str, ch: char_data, keeper: char_data, shop: shop_data) -> None:
    if not _is_ok(g, keeper, ch, shop):
        return
    if shop.lastsort < char_get_carry_items(keeper):
        _sort_keeper_objs(g, keeper, shop)
    if not arg:
        _tell(g, keeper, str_format("{} What do you want to appraise?", char_get_name(ch)))
        return
    obj = _get_purchase_obj(g, ch, arg, keeper, shop, True)
    if obj is None:
        acmd("do_appraise")(g, ch, arg, 0, 0)
        return

    act(
        g,
        "@C$N@W hands you @G$p@W for a moment and let's you examine it before taking it back.@n",
        True,
        ch,
        obj,
        keeper,
        act_target(act_to.actor),
    )
    act(
        g,
        "@c$N@W hands @C$n@W @G$p@W for a moment and let's $m examine it before taking it back.@n",
        True,
        ch,
        obj,
        keeper,
        act_target(act_to.room),
    )

    if not char_get_skill(ch, SKILL_APPRAISE):
        send_to_char(g, ch, "You are unskilled at appraising.\r\n")
        return
    improve_skill(g, ch, SKILL_APPRAISE, 1)
    if char_get_skill(ch, SKILL_APPRAISE) < rand_number(g, 1, 101):
        send_to_char(g, ch, "@wYou were completely stumped about the worth of {}@n\r\n", obj_get_short_description(obj))
        char_set_wait(ch, PULSE_2SEC)
        return
    displevel = obj_get_level(obj)
    if obj_get_type_flag(obj) == ITEM_WEAPON and obj_extra_flagged(obj, extra_flag.custom):
        displevel = 20

    health = obj_get_value(obj, VAL_ALL_HEALTH)
    send_to_char(g, ch, "@c---------------------------------------------------------------@n\n")
    send_to_char(g, ch, "@GItem Name   @W: @w{}@n\n", obj_get_short_description(obj))
    send_to_char(g, ch, "@GTrue Value  @W: @Y{}@n\n", add_commas(obj_get_cost(obj)))
    send_to_char(g, ch, "@GItem Min LVL@W: @w{:d}@n\n", displevel)
    colour = "@C" if health >= 100 else "@y" if health >= 50 else "@r" if health >= 1 else "@D"
    send_to_char(g, ch, "@GCondition   @W: " + colour + "{:d}{}@n\n", health, "%")
    send_to_char(g, ch, "@GItem Size   @W:@w {}@n\n", size_names[obj_get_size(obj)])
    send_to_char(g, ch, "@GItem Weight @W: @w{}@n\n", add_commas(obj_get_weight(obj)))
    slot1, slot2 = obj_extra_flagged(obj, extra_flag.slot1), obj_extra_flagged(obj, extra_flag.slot2)
    slot_one, filled = obj_extra_flagged(obj, extra_flag.slot_one), obj_extra_flagged(obj, extra_flag.slots_filled)
    if slot1 and not filled:
        send_to_char(g, ch, "GToken Slots  @W: @m0/1@n\n")
    elif slot1 and filled:
        send_to_char(g, ch, "GToken Slots  @W: @m1/1@n\n")
    elif slot2 and not slot_one and not filled:
        send_to_char(g, ch, "GToken Slots  @W: @m0/2@n\n")
    elif slot2 and slot_one and not filled:
        send_to_char(g, ch, "GToken Slots  @W: @m1/2@n\n")
    elif slot2 and not filled:
        send_to_char(g, ch, "GToken Slots  @W: @m2/2@n\n")
    send_to_char(g, ch, "@GWear Loc.   @W:@w{}\n", search_replace(flag_names(obj.wear_flags), "TAKE", ""))
    if obj_get_type_flag(obj) == ITEM_WEAPON:
        grades = (
            (extra_flag.weaplvl1, 1, 5),
            (extra_flag.weaplvl2, 2, 10),
            (extra_flag.weaplvl3, 3, 20),
            (extra_flag.weaplvl4, 4, 30),
            (extra_flag.weaplvl5, 5, 50),
        )
        grade = next(((lvl, bonus) for flag, lvl, bonus in grades if obj_extra_flagged(obj, flag)), None)
        if grade is not None:
            send_to_char(
                g,
                ch,
                str_format("@GWeapon Level@W: @D[@C{:d}@D]\n@GDamage Bonus@W: @D[@w{:d}", grade[0], grade[1])
                + "{}@D]@n\r\n",
                "%",
            )
    send_to_char(g, ch, "@GItem Bonuses@W:@w")
    found = 0
    for aff in obj.affected[:MAX_OBJ_AFFECT]:
        if aff.modifier:
            send_to_char(
                g, ch, "{} {:+d} to {}", "," if found else "", aff.modifier, type_name(apply_types.names, aff.location)
            )
            found += 1
            if aff.location == APPLY_FEAT:
                send_to_char(g, ch, " ({})", g.feat_list[aff.specific].name)
            elif aff.location == APPLY_SKILL:
                send_to_char(g, ch, " ({})", g.spell_info[aff.specific].name)
    send_to_char(g, ch, " None@n" if not found else "@n")
    send_to_char(g, ch, "\n@GSpecial     @W:@w {}", flag_names(obj.bitvector))
    send_to_char(g, ch, "\n@c---------------------------------------------------------------@n\n")


def _shopping_buy(g: GameWorld, arg: str, ch: char_data, keeper: char_data, shop: shop_data) -> None:
    goldamt = bought = 0
    last_obj: obj_data | None = None
    money = char_adm_flagged(ch, admin_flag.money)

    if not _is_ok(g, keeper, ch, shop):
        return
    if shop.lastsort < char_get_carry_items(keeper):
        _sort_keeper_objs(g, keeper, shop)

    buynum, arg = _transaction_amt(arg)
    if buynum < 0:
        _tell(g, keeper, str_format("{} A negative amount?  Try selling me something.", char_get_name(ch)))
        return
    if not arg or not buynum:
        _tell(g, keeper, str_format("{} What do you want to buy?", char_get_name(ch)))
        return
    obj = _get_purchase_obj(g, ch, arg, keeper, shop, True)
    if obj is None:
        return

    if _buy_price(g, obj, shop, keeper, ch) > char_get_gold(ch) and not money:
        _tell(g, keeper, npc_message(shop.missing_cash2, char_get_name(ch)))
        if shop.temper1 == 0:
            acmd("do_action")(g, keeper, char_get_name(ch), g.cmd_puke, 0)
        elif shop.temper1 == 1:
            acmd("do_echo")(g, keeper, "smokes on his joint.", g.cmd_emote, SCMD_EMOTE)
        return
    if char_get_carry_items(ch) + 1 > char_can_carry_n(ch):
        send_to_char(g, ch, "{}: You can't carry any more items.\r\n", fname(obj_get_name(obj)))
        return
    if char_get_carry_weight(ch) + obj_get_weight(obj) > getMaxCarryWeight(g, ch):
        send_to_char(g, ch, "{}: You can't carry that much weight.\r\n", fname(obj_get_name(obj)))
        return
    while (
        obj is not None
        and (char_get_gold(ch) >= _buy_price(g, obj, shop, keeper, ch) or money)
        and char_get_carry_items(ch) < char_can_carry_n(ch)
        and bought < buynum
        and char_get_carry_weight(ch) + obj_get_weight(obj) <= getMaxCarryWeight(g, ch)
    ):
        bought += 1
        # Test if producing shop !
        if shop_producing(g, obj, shop):
            obj = nn(read_object(g, nn(obj.item_number)))  # a product has a prototype
            add_unique_id(g, obj)
        else:
            obj_from_char(g, obj)
            shop.lastsort -= 1
        obj_to_char(g, obj, ch)
        if obj_extra_flagged(obj, extra_flag.mature):
            obj_set_value(obj, VAL_MAXMATURE, 6)

        charged = _buy_price(g, obj, shop, keeper, ch)
        goldamt += charged
        if not money:
            char_set_gold(ch, char_get_gold(ch) - charged)
        else:
            text = str_format(
                "IMM PURCHASE: {} has purchased {} for free.", char_get_name(ch), obj_get_short_description(obj)
            )
            send_to_imm(g, text)
            log_imm_action(g, text)

        last_obj = obj
        obj = _get_purchase_obj(g, ch, arg, keeper, shop, False)
        if not _same_obj(obj, last_obj):
            break

    if bought < buynum:
        if obj is None or not _same_obj(last_obj, obj):
            buf = str_format("{} I only have {:d} to sell you.", char_get_name(ch), bought)
        elif char_get_gold(ch) < _buy_price(g, obj, shop, keeper, ch):
            buf = str_format("{} You can only afford {:d}.", char_get_name(ch), bought)
        elif char_get_carry_items(ch) >= char_can_carry_n(ch):
            buf = str_format("{} You can only hold {:d}.", char_get_name(ch), bought)
        elif char_get_carry_weight(ch) + obj_get_weight(obj) > getMaxCarryWeight(g, ch):
            buf = str_format("{} You can only carry {:d}.", char_get_name(ch), bought)
        else:
            buf = str_format("{} Something screwy only gave you {:d}.", char_get_name(ch), bought)
        _tell(g, keeper, buf)
    if not money:
        char_set_gold(keeper, char_get_gold(keeper) + goldamt)

    tempstr = _times_message(first_obj(g, ch.carrying), "", bought)
    act(g, str_format("$n buys {}.", tempstr), False, ch, obj, None, act_target(act_to.room))
    _tell(g, keeper, npc_message(shop.message_buy, char_get_name(ch), goldamt))
    send_to_char(g, ch, "You now have {}.\r\n", tempstr)

    if shop.bitvector.test(shop_flag.bank_money) and char_get_gold(keeper) > MAX_OUTSIDE_BANK:
        shop.bankAccount += char_get_gold(keeper) - MAX_OUTSIDE_BANK
        char_set_gold(keeper, MAX_OUTSIDE_BANK)


def _get_selling_obj(
    g: GameWorld, ch: char_data, t: search_target, keeper: char_data, shop: shop_data, msg: bool
) -> obj_data | None:
    t.number = None  # the C++ hands no count, so the name's "2." is read (once) each time
    obj = get_obj_in_list_vis(g, ch, t, ch.carrying)
    if obj is None:
        if msg:
            _tell(g, keeper, npc_message(shop.no_such_item2, char_get_name(ch)))
        return None
    result = _trade_with(g, obj, shop)
    if result == OBJECT_OK:
        return obj
    if not msg:
        return None
    if result == OBJECT_NOVAL:
        buf = str_format("{} You've got to be kidding, that thing is worthless!", char_get_name(ch))
    elif result == OBJECT_NOTOK:
        buf = npc_message(shop.do_not_buy, char_get_name(ch))
    elif result == OBJECT_DEAD:
        buf = str_format("{} {}", char_get_name(ch), MSG_NO_USED_WANDSTAFF)
    else:
        mud_log("SYSERR: Illegal return value of {:d} from trade_with() ({})", result, "shop.cpp")
        buf = str_format("{} An error has occurred.", char_get_name(ch))
    _tell(g, keeper, buf)
    return None


def _slide_obj(g: GameWorld, obj: obj_data, keeper: char_data, shop: shop_data) -> obj_data | None:
    """This function is a slight hack! To make sure that duplicate items are only listed once on the "list", this
    function groups "identical" objects together on the shopkeeper's inventory list. -JF"""
    if shop.lastsort < char_get_carry_items(keeper):
        _sort_keeper_objs(g, keeper, shop)

    # Extract the object if it is identical to one produced
    if shop_producing(g, obj, shop):
        produced = nn(obj.item_number)  # a product has a prototype
        extract_obj(g, obj)
        return obj_proto_of(g, produced)
    shop.lastsort += 1
    # it goes just after the first copy of it, to keep them together, or first if there is none
    copy = next((o for o in char_inventory(g, keeper) if _same_obj(obj, o)), None)
    obj_to_char(g, obj, keeper)
    if copy is not None:
        keeper.carrying.place_after(obj.id, copy.id)
    return obj


def _sort_keeper_objs(g: GameWorld, keeper: char_data, shop: shop_data) -> None:
    taken: list[obj_data] = []
    while shop.lastsort < char_get_carry_items(keeper):
        temp = nn(first_obj(g, keeper.carrying))
        obj_from_char(g, temp)
        taken.append(temp)

    # the last one taken first
    while taken:
        temp = taken.pop()
        if shop_producing(g, temp, shop) and get_obj_in_list_num(g, nn(temp.item_number), keeper.carrying) is None:
            obj_to_char(g, temp, keeper)
            shop.lastsort += 1
        else:
            _slide_obj(g, temp, keeper, shop)


def _shopping_sell(g: GameWorld, arg: str, ch: char_data, keeper: char_data, shop: shop_data) -> None:
    sold = goldamt = 0

    if not _is_ok(g, keeper, ch, shop):
        return
    sellnum, arg = _transaction_amt(arg)
    if sellnum < 0:
        _tell(g, keeper, str_format("{} A negative amount?  Try buying something.", char_get_name(ch)))
        return
    if not arg or not sellnum:
        _tell(g, keeper, str_format("{} What do you want to sell??", char_get_name(ch)))
        return
    name, _ = take_arg(arg)
    t = search_target(name)
    obj = _get_selling_obj(g, ch, t, keeper, shop, True)
    if obj is None:
        return

    if obj_get_type_flag(obj) == ITEM_PLANT and obj_get_value(obj, VAL_WATERLEVEL) <= -10:
        _tell(g, keeper, str_format("{} That thing is dead!", char_get_name(ch)))
        return
    if not _is_ok_obj(g, keeper, ch, obj, shop):
        return
    if char_get_gold(keeper) + shop.bankAccount < _sell_price(g, obj, shop, keeper, ch):
        _tell(g, keeper, npc_message(shop.missing_cash1, char_get_name(ch)))
        return
    while (
        obj is not None
        and char_get_gold(keeper) + shop.bankAccount >= _sell_price(g, obj, shop, keeper, ch)
        and sold < sellnum
    ):
        charged = _sell_price(g, obj, shop, keeper, ch)
        goldamt += charged
        char_set_gold(keeper, char_get_gold(keeper) - charged)
        sold += 1
        obj_from_char(g, obj)
        _slide_obj(g, obj, keeper, shop)  # Seems we don't use return value.
        obj = _get_selling_obj(g, ch, t, keeper, shop, False)

    if sold < sellnum:
        if obj is None:
            buf = str_format("{} You only have {:d} of those.", char_get_name(ch), sold)
        elif char_get_gold(keeper) + shop.bankAccount < _sell_price(g, obj, shop, keeper, ch):
            buf = str_format("{} I can only afford to buy {:d} of those.", char_get_name(ch), sold)
        else:
            buf = str_format("{} Something really screwy made me buy {:d}.", char_get_name(ch), sold)
        _tell(g, keeper, buf)
    act(
        g,
        str_format("$n sells something to {}.\r\n", char_get_name(keeper)),
        False,
        ch,
        obj,
        None,
        act_target(act_to.room),
    )
    _tell(g, keeper, npc_message(shop.message_sell, char_get_name(ch), goldamt))

    send_to_char(g, ch, "The shopkeeper gives you {} zenni.\r\n", add_commas(goldamt))
    if char_get_gold(ch) + goldamt > char_gold_carry(ch):
        goldamt = (char_get_gold(ch) + goldamt) - char_gold_carry(ch)
        char_set_gold(ch, char_gold_carry(ch))
        char_set_bank_gold(ch, char_get_bank_gold(ch) + goldamt)
        send_to_char(g, ch, "You couldn't hold all of the money. The rest was deposited for you.\r\n")
    else:
        char_set_gold(ch, char_get_gold(ch) + goldamt)

    if char_get_gold(keeper) < MIN_OUTSIDE_BANK:
        goldamt = min(MAX_OUTSIDE_BANK - char_get_gold(keeper), shop.bankAccount)
        shop.bankAccount -= goldamt
        char_set_gold(keeper, char_get_gold(keeper) + goldamt)


def _shopping_value(g: GameWorld, arg: str, ch: char_data, keeper: char_data, shop: shop_data) -> None:
    if not _is_ok(g, keeper, ch, shop):
        return
    if not arg:
        _tell(g, keeper, str_format("{} What do you want me to evaluate??", char_get_name(ch)))
        return
    name, _ = take_arg(arg)
    obj = _get_selling_obj(g, ch, search_target(name), keeper, shop, True)
    if obj is None:
        return
    if not _is_ok_obj(g, keeper, ch, obj, shop):
        return
    _tell(
        g,
        keeper,
        str_format("{} I'll give you {:d} zenni for that!", char_get_name(ch), _sell_price(g, obj, shop, keeper, ch)),
    )


def _list_object(
    g: GameWorld, obj: obj_data, cnt: int, aindex: int, shop: shop_data, keeper: char_data, ch: char_data
) -> str:
    quantity = "Unlimited" if shop_producing(g, obj, shop) else str_format("{:d}", cnt)
    if obj_get_type_flag(obj) in (ITEM_WAND, ITEM_STAFF):
        itemname = str_format(
            "{}{}",
            obj_get_short_description(obj),
            " (partially used)"
            if obj_get_value(obj, VAL_WAND_CHARGES) < obj_get_value(obj, VAL_WAND_MAXCHARGES)
            else "",
        )
    else:
        itemname = obj_get_short_description(obj)
    if obj_extra_flagged(obj, extra_flag.broken):
        itemname += " [broken]"
    itemname = CAP(itemname)

    displevel = obj_get_level(obj)
    if obj_get_type_flag(obj) == ITEM_WEAPON and obj_extra_flagged(obj, extra_flag.custom):
        displevel = 20
    return str_format(
        " {:>2d})  {:>9} {} {:>3d} {:>13}\r\n",
        aindex,
        quantity,
        printf_width(itemname, count_color_chars(until_nul(itemname)) + 36, True),
        displevel,
        add_commas(_buy_price(g, obj, shop, keeper, ch)),
    )


def _shopping_list(g: GameWorld, arg: str, ch: char_data, keeper: char_data, shop: shop_data) -> None:
    last_obj: obj_data | None = None
    cnt = lindex = 0  # cnt is the number of that particular object available
    found = False

    if not _is_ok(g, keeper, ch, shop):
        return
    if shop.lastsort < char_get_carry_items(keeper):
        _sort_keeper_objs(g, keeper, shop)

    name, _ = take_arg(arg)
    buf = " ##   Available   Item                             Min. Lvl       Cost\r\n----------------------------------------------------------------------\r\n"
    for obj in char_inventory(g, keeper):
        if not char_can_see_obj(g, ch, obj) or obj_get_cost(obj) <= 0:
            continue
        if last_obj is None:
            last_obj = obj
            cnt = 1
        elif _same_obj(last_obj, obj):
            cnt += 1
        else:
            lindex += 1
            if not name or isname(name, obj_get_name(last_obj)):
                buf += _list_object(g, last_obj, cnt, lindex, shop, keeper, ch)
                found = True
            cnt = 1
            last_obj = obj
    lindex += 1
    if last_obj is None:  # we actually have nothing in our list for sale, period
        send_to_char(g, ch, "Currently, there is nothing for sale.\r\n")
    elif name and not found:  # nothing the char was looking for was found
        send_to_char(g, ch, "Presently, none of those are for sale.\r\n")
    else:
        if not name or isname(name, obj_get_name(last_obj)):  # show last obj
            buf += _list_object(g, last_obj, cnt, lindex, shop, keeper, ch)
        buf += str_format("@W[@wYour Zenni@D: @Y{}@W]", add_commas(char_get_gold(ch)))
        send_to_char(g, ch, buf)


def ok_shop_room(g: GameWorld, shop: shop_data, room: room_vnum | None) -> bool:
    return room in shop.in_room


def shop_command(g: GameWorld, ch: char_data, keeper: char_data, shop: shop_data, cmd: int, argument: str) -> bool:
    """What shop_keeper() does with a command once the keeper is found awake in the shop: whether it took it."""
    command = g.complete_cmd_info[cmd].command
    if command == "steal":
        if not shop.bitvector.test(shop_flag.allow_steal):
            argm = str_format("$N shouts '{}'", MSG_NO_STEAL_HERE)
            act(g, argm, False, ch, None, keeper, act_target(act_to.actor))
            act(g, argm, False, ch, None, keeper, act_target(act_to.room))
            acmd("do_action")(g, keeper, char_get_name(ch), g.cmd_slap, 0)
            return True
        return False
    actions = {
        "buy": _shopping_buy,
        "sell": _shopping_sell,
        "value": _shopping_value,
        "list": _shopping_list,
        "appraise": _shopping_app,
    }
    shopping = actions.get(command)
    if shopping is None:
        return False
    shopping(g, argument, ch, keeper, shop)  # buying and selling take the amount off the line's front
    return True


def assign_the_shopkeepers(g: GameWorld) -> None:
    """Each shop's keeper runs shop_keeper, the shop keeping any procedure the keeper had; and the commands the keepers
    use are found."""
    from dbat.systems.spec_procs import shop_keeper

    g.cmd_say = find_command(g, "say")
    g.cmd_tell = find_command(g, "tell")
    g.cmd_emote = find_command(g, "emote")
    g.cmd_slap = find_command(g, "slap")
    g.cmd_puke = find_command(g, "puke")

    for shop in g.shops.all():
        if shop.keeper is None:
            continue
        index = mob_index_of(g, shop.keeper)
        assert index is not None  # the loader drops a keeper with no prototype
        # Having the shop's func be shop_keeper would cause infinite recursion.
        if index.func is not None and index.func is not shop_keeper:
            shop.func = index.func
        index.func = shop_keeper


def find_command(g: GameWorld, command: str) -> int:
    """(command.cpp) The place of the command of that name in the table, or -1."""
    for cmd, info in enumerate(g.complete_cmd_info):
        if info.command == "\n":
            break
        if info.command == command:
            return cmd
    return -1


def _customer_string(g: GameWorld, shop: shop_data, detailed: bool) -> str:
    buf = ""
    for sindex in range(NUM_TRADER_NAMES):
        flag = nn(flag_from_index(trade_flag, sindex))
        if detailed:
            if not _trade_flagged(shop, flag):
                buf += str_format(", {}", trade_letters[sindex])
        else:
            buf += "_" if _trade_flagged(shop, flag) else trade_letters[sindex][:1]
    return buf


def _list_all_shops(g: GameWorld, ch: char_data) -> None:
    buf = " ##   Virtual   Where    Keeper    Buy   Sell   Customers\r\n---------------------------------------------------------\r\n"
    for number, shop in enumerate(g.shops.all(), 1):
        buf1 = (
            "<NONE>"
            if shop.keeper is None
            else str_format("{:>6d}", raw_or_none(nn(mob_index_of(g, shop.keeper)).vnum))
        )
        buf += str_format(
            "{:>3d}   {:>6d}   {:>6d}    {}   {:>3.2f}   {:>3.2f}    {}\r\n",
            number,
            raw_or_none(shop.vnum),
            shop.in_room[0].value if shop.in_room else -1,
            buf1,
            float32(shop.profit_sell),
            float32(shop.profit_buy),
            _customer_string(g, shop, False),
        )
    send_to_char(g, ch, buf)


def _wrapped(g: GameWorld, ch: char_data, items: list[str], column: int) -> bool:
    """Each item, with ", " between, wrapped at 78 columns (from 12); False if one couldn't be sent."""
    for sindex, buf1 in enumerate(items):
        if sindex:
            send_to_char(g, ch, ", ")
            column += 2
        linelen = len(buf1)
        # Implementing word-wrapping: assumes screen-size == 80
        if linelen + column >= 78 and column >= 20:
            send_to_char(g, ch, "\r\n            ")
            column = 12  # 12 is to line up with the label printed first, and spaces above.
        if not send_to_char(g, ch, buf1):
            return False
        column += linelen
    return True


def _list_detailed_shop(g: GameWorld, ch: char_data, shop: shop_data) -> None:
    place = 0  # shown as its number, as it was when shops were kept in an array
    for other in g.shops.all():
        place += 1
        if other is shop:
            break
    send_to_char(g, ch, "Vnum:       [{:>5d}], Rnum: [{:>5d}]\r\n", raw_or_none(shop.vnum), place)

    send_to_char(g, ch, "Rooms:      ")
    rooms = [
        str_format("{} (#{:d})", room_get_name(g, temp), raw_or_none(temp))
        if room_of(g, temp) is not None
        else str_format("<UNKNOWN> (#{:d})", raw_or_none(temp))
        for temp in shop.in_room
    ]
    if not _wrapped(g, ch, rooms, 12):
        return
    if not rooms:
        send_to_char(g, ch, "Rooms:      None!")

    send_to_char(g, ch, "\r\nShopkeeper: ")
    if shop.keeper is not None:
        send_to_char(
            g,
            ch,
            "{} (#{:d}), Special Function: {}\r\n",
            char_get_name(nn(mob_proto_of(g, shop.keeper))),
            raw_or_none(nn(mob_index_of(g, shop.keeper)).vnum),
            "YES" if shop.func is not None else "NO",
        )
        k = next((i for i in each_char(g) if i.nr == shop.keeper), None)  # get_char_num()
        if k is not None:
            send_to_char(
                g,
                ch,
                "Coins:      [{:>9d}], Bank: [{:>9d}] (Total: {:d})\r\n",
                char_get_gold(k),
                shop.bankAccount,
                char_get_gold(k) + shop.bankAccount,
            )
    else:
        send_to_char(g, ch, "<NONE>\r\n")

    customers = _customer_string(g, shop, True)
    send_to_char(g, ch, "Customers:  {}\r\n", customers or "None")

    send_to_char(g, ch, "Produces:   ")
    products = [
        str_format(
            "{} (#{:d})", obj_get_short_description(nn(obj_proto_of(g, p))), raw_or_none(nn(obj_index_of(g, p)).vnum)
        )
        for p in shop.producing
    ]
    if not _wrapped(g, ch, products, 12):
        return
    if not products:
        send_to_char(g, ch, "Produces:   Nothing!")

    send_to_char(g, ch, "\r\nBuys:       ")
    buys = [str_format("{} (#{:d}) [{}]", item_types[b.type], b.type, b.keywords or "all") for b in shop.type]
    if not _wrapped(g, ch, buys, 12):
        return
    if not buys:
        send_to_char(g, ch, "Buys:       Nothing!")

    send_to_char(
        g,
        ch,
        "\r\nBuy at:     [{:>4.2f}], Sell at: [{:>4.2f}], Open: [{:d}-{:d}, {:d}-{:d}]\r\n",
        float32(shop.profit_sell),
        float32(shop.profit_buy),
        shop.open1,
        shop.close1,
        shop.open2,
        shop.close2,
    )
    send_to_char(g, ch, "Bits:       {}\r\n", flag_mask_names(shop.bitvector))


def show_shops(g: GameWorld, ch: char_data, arg: str) -> None:
    """The list of shops, or one in detail: by its number, or "." for the one here."""
    if not arg:
        _list_all_shops(g, ch)
        return
    if arg == ".":
        shop = next((s for s in g.shops.all() if ok_shop_room(g, s, ch.in_room)), None)
        if shop is None:
            send_to_char(g, ch, "This isn't a shop!\r\n")
            return
    elif is_number(arg):
        n = parse_int(arg)  # the shop's place in the list
        shop = next((s for i, s in enumerate(g.shops.all(), 1) if i == n), None)
    else:
        shop = None
    if shop is None:
        send_to_char(g, ch, "Illegal shop number.\r\n")
        return
    _list_detailed_shop(g, ch, shop)


def count_shops(g: GameWorld, range_: vnum_range) -> int:
    return sum(1 for shop in g.shops.all() if range_.holds(shop.vnum))

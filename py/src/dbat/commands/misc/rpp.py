"""RPP rewards, store and preferences, as libs/dbat/src/commands/misc/rpp.cpp ("practically an act.other.c part
two"): preference, instill, arena, and the RPP store and extra feature that rpp offers."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dataclasses import dataclass

from dbat.commands.cmdargs import find_carried, reject
from dbat.commands.command import ported
from dbat.commands.informative.look import look_at_room
from dbat.consts import (
    CON_PLAYING,
    PREFERENCE_H2H,
    PREFERENCE_KI,
    PREFERENCE_THROWING,
    PREFERENCE_WEAPON,
    SEX_FEMALE,
    SEX_MALE,
    SKILL_THROW,
    act_to,
    extra_flag,
    pref_flag,
)
from dbat.db.players.pfile import save_char
from dbat.entities.accessors import (
    char_get_carry_items,
    char_get_carry_weight,
    char_get_desc,
    char_get_feature,
    char_get_idnum,
    char_get_in_room,
    char_get_preference,
    char_get_rbank,
    char_get_rp,
    char_get_sex,
    char_set_arenawatch,
    char_set_feature,
    char_set_preference,
    char_set_rbank,
    char_set_rp,
    obj_set_size,
    obj_set_weight,
)
from dbat.entities.character_utils import (
    char_can_carry_n,
    char_get_level,
    char_get_name,
    char_get_skills_base,
    char_get_user,
    char_in_arena,
    char_is_npc,
    char_prf_flagged,
    char_prf_set,
    char_set_skills_base,
    getMaxCarryWeight,
    send_to_char,
    send_to_imm,
)
from dbat.entities.iterate import each_desc
from dbat.entities.object_utils import obj_extra_flagged, obj_extra_set, wearable_obj
from dbat.entities.objects import read_object
from dbat.entities.relocate import obj_to_char
from dbat.net.accounts import save_account
from dbat.net.messages import act, act_target, arena_watch
from dbat.structs import GameWorld, char_data, obj_vnum, room_vnum
from dbat.systems.races import get_size
from dbat.systems.search import search_target
from dbat.util.args import take_arg
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log
from dbat.util.stringutils import parse_int, str_eq_nocase
lazy from dbat.entities.extract import extract_obj

__all__ = ["disp_rpp_store", "do_arena", "do_instill", "do_preference", "handle_rpp_store", "rpp_feature"]

_INSTILL_SYNTAX = "Syntax: instill (token) (target)\r\n"


@dataclass(frozen=True, slots=True)
class _specialization:
    """The specializations a player may choose, once"""

    name: str
    preference: int
    chosen: str


_SPECIALIZATIONS = (
    _specialization(
        "throw",
        PREFERENCE_THROWING,
        "You will now favor throwing weapons as fighting specialization. You're sure to nail it.\r\n",
    ),
    _specialization(
        "hand", PREFERENCE_H2H, "You will now favor your body as your fighting specialization. Your body is ready.\r\n"
    ),
    _specialization(
        "ki",
        PREFERENCE_KI,
        "You will now favor your ki energy as your fighting specialization. I expect more than a few smoldering craters.\r\n",
    ),
    _specialization(
        "weapon",
        PREFERENCE_WEAPON,
        "You will now favor your weapons as your fighting specialization. Let the blood fly!\r\n",
    ),
)


@dataclass(frozen=True, slots=True)
class _rpp_item:
    """What the RPP item store sells, by choice number"""

    cost: int
    weight: int  # that must still fit in ch's carrying
    count: int  # items, likewise
    min_level: int
    first: int  # the vnums handed over, first to last...
    last: int
    doubled: int | None  # ...two of each from this one on, if any
    heavy: int  # the item's weight set to this; 0: as it is
    bank_wording: bool  # quirk: the receipt says the RPP came from the Bank
    crowded_receipt: bool  # quirk: carrying too many items sends the receipt instead


_RPP_STORE = (
    _rpp_item(20, 26, 13, 50, 1110, 1119, 1117, 0, False, False),  # Stardust Equipment Set
    _rpp_item(5, 2, 1, 40, 1120, 1120, None, 0, True, False),  # Platinum Masamune
    _rpp_item(5, 2, 1, 40, 1121, 1121, None, 0, False, False),  # Obsidian Dirk
    _rpp_item(5, 2, 1, 40, 1122, 1122, None, 0, False, False),  # Emerald Javelin
    _rpp_item(5, 2, 1, 40, 1123, 1123, None, 0, False, True),  # Ivory Cane
    _rpp_item(5, 2, 1, 40, 1124, 1124, None, 0, False, False),  # Hyper X65 Cannon
    _rpp_item(5, 2, 1, 40, 1125, 1125, None, 0, False, False),  # Jagged Rock
    _rpp_item(8, 10000000, 1, 0, 1126, 1126, None, 10000000, False, False),  # Kachin Mountain
    _rpp_item(15, 2, 1, 0, 1127, 1127, None, 0, False, False),  # Spar Booster
)


def _receipt(g: GameWorld, ch: char_data, item: _rpp_item) -> None:
    if item.bank_wording:
        send_to_char(g, ch, "@R{:d}@W RPP from your Bank paid for your selection. Enjoy!@n\r\n", item.cost)
    else:
        send_to_char(g, ch, "@R{:d}@W RPP paid for your selection. Enjoy!@n\r\n", item.cost)


def _hand_over(g: GameWorld, ch: char_data, vnum: obj_vnum, heavy: int) -> None:
    obj = nn(read_object(g, vnum))
    if heavy:
        obj_set_weight(obj, heavy)
    obj_to_char(g, obj, ch)
    obj_set_size(obj, get_size(ch))


@ported("do_preference")
def do_preference(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch):
        return

    arg, _ = take_arg(argument)
    if not arg:
        send_to_char(g, ch, "Syntax: preference (throw | weapon | hand | ki)\r\n")
        return
    if char_get_preference(ch) > 0:
        send_to_char(g, ch, "You've already chosen a specialization. No going back.\r\n")
        return

    found = next((s for s in _SPECIALIZATIONS if str_eq_nocase(arg, s.name)), None)
    if found is None:
        send_to_char(g, ch, "Syntax: preference (throw | weapon | hand | ki)\r\n")
        return
    send_to_char(g, ch, found.chosen)
    char_set_preference(ch, found.preference)
    if found.preference != PREFERENCE_THROWING:
        return
    # Throwers get better at it
    if char_get_skills_base(ch, SKILL_THROW) <= 90:
        char_set_skills_base(ch, SKILL_THROW, char_get_skills_base(ch, SKILL_THROW) + 10)
    elif char_get_skills_base(ch, SKILL_THROW) < 100:
        char_set_skills_base(ch, SKILL_THROW, 100)


def rpp_feature(g: GameWorld, ch: char_data, arg: str) -> None:
    cost = 2

    if not arg:
        send_to_char(
            g,
            ch,
            "Syntax: rpp 13 (description)\nExample: rpp 13 a large red scar on his face\nDisplayed to others: He has a large red scar on his face.\r\n",
        )
        return
    if len(arg) > 60:
        send_to_char(g, ch, "Please limit it to 60 characters.\r\n")
        return
    if cost > char_get_rbank(ch):
        send_to_char(g, ch, "You do not have enough RPP in your Bank for that!\r\n")
        return

    change = bool(char_get_feature(ch))
    sex = "She" if char_get_sex(ch) == SEX_FEMALE else "He" if char_get_sex(ch) == SEX_MALE else "It"
    line = str_format("...{} has {}.", sex, arg)
    char_set_rbank(ch, char_get_rbank(ch) - cost)
    send_to_char(g, ch, "@R{:d}@W RPP paid for your selection. Enjoy!@n\r\n", cost)
    send_to_char(
        g, ch, "You now have the following line underneath you when someone sees you in a room as:\n@C{}@n\r\n", line
    )
    char_set_feature(ch, line)
    if change:
        send_to_imm(
            g,
            str_format(
                "{} has altered their extra description. Make sure the reason is legit! If it is then reimb them 2 RPP.\r\n",
                char_get_user(ch),
            ),
        )
        send_to_char(
            g, ch, "The immortals have been notified about this change. It had better have been for a good reason.\r\n"
        )
    mud_log("{} RPP Feature: '{}' Check for rule compliance.", char_get_user(ch), line)


@ported("do_instill")
def do_instill(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch):
        return

    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)
    if not arg or not arg2:
        send_to_char(g, ch, _INSTILL_SYNTAX)
        return
    token = find_carried(g, ch, search_target(arg), _INSTILL_SYNTAX)
    if reject(token, g, ch):
        return
    obj = find_carried(g, ch, search_target(arg2), _INSTILL_SYNTAX)
    if reject(obj, g, ch):
        return

    if not obj_extra_flagged(token, extra_flag.token):
        send_to_char(g, ch, "That is not a token.\r\n")
        return
    if obj_extra_flagged(token, extra_flag.forged):
        send_to_char(g, ch, "That token is a forgery!\r\n")
        return
    if not wearable_obj(obj):
        send_to_char(g, ch, "You can only instill tokens into equipment.\r\n")
        return
    if not obj_extra_flagged(obj, extra_flag.slot1) and not obj_extra_flagged(obj, extra_flag.slot2):
        send_to_char(g, ch, "That piece of equipment does not have any slots.\r\n")
        return
    if obj_extra_flagged(obj, extra_flag.slots_filled):
        send_to_char(g, ch, "That piece of equipment has already had its token slots filled. This can not be reversed.")
        return

    affects = obj.affected
    stat = token.affected[0].location
    same = next((a for a in affects if a.location == stat), None)
    empty = next((a for a in affects if a.location == 0), None)
    if same is None and empty is None:
        send_to_char(g, ch, "This already has as many different stats as it can hold.\r\n")
        return

    act(
        g,
        "@GYou instill the token into @g$p@G. It glows @ggreen@G for a moment before returning to normal. The token disappears with the glow.@n",
        True,
        ch,
        obj,
        None,
        act_target(act_to.actor),
    )
    act(
        g,
        "@g$n@G instills a token into @g$p@G. It glows @ggreen@G for a moment before returning to normal. The token disappears with the glow.@n",
        True,
        ch,
        obj,
        None,
        act_target(act_to.room),
    )
    raise_ = token.affected[0].modifier
    extract_obj(g, token)

    if obj_extra_flagged(obj, extra_flag.slot1):
        obj_extra_set(obj, extra_flag.slots_filled, True)
    elif not obj_extra_flagged(obj, extra_flag.slot_one):
        obj_extra_set(obj, extra_flag.slot_one, True)
    else:
        obj_extra_set(obj, extra_flag.slots_filled, True)

    # Raise the stat where the equipment already has it, or add it in the first empty place
    if same is not None:
        same.modifier += raise_
    else:
        assert empty is not None
        empty.location = stat
        empty.modifier = raise_


@ported("do_arena")
def do_arena(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if char_in_arena(g, ch):
        send_to_char(g, ch, "You are too busy competing to be a spectator.\r\n")
        return
    if not arg:
        send_to_char(
            g,
            ch,
            "Syntax: arena (fighter number of participant)\r\n        arena look\r\n        arena scan\r\n        arena stop\r\n",
        )
        return
    if str_eq_nocase(arg, "stop"):
        send_to_char(g, ch, "You stop viewing what's going on in the arena.\r\n")
        char_prf_set(g, ch, pref_flag.arenawatch, False)
        char_set_arenawatch(ch, -1)
        return
    if char_get_in_room(ch) != room_vnum(17875):
        send_to_char(g, ch, "You are not close enough to the arena floor to see it.\r\n")
        return

    if str_eq_nocase(arg, "look"):
        if not char_prf_flagged(g, ch, pref_flag.arenawatch):
            send_to_char(g, ch, "You are not even watching anyone in the arena.\r\n")
            return
        if arena_watch(g, ch) is not None:
            look_at_room(g, arena_watch(g, ch), ch, 0)
        return

    if str_eq_nocase(arg, "scan"):
        found = False
        send_to_char(g, ch, "@D---@CFighters in the arena@D---@n\r\n")
        for d in each_desc(g):
            if d.connected != CON_PLAYING or d.character is None or not char_in_arena(g, d.character):
                continue
            act(
                g,
                str_format("@YFighter Number@D: @w{:d}, $N.@n", char_get_idnum(d.character)),
                True,
                ch,
                None,
                d.character,
                act_target(act_to.actor),
            )
            found = True
        if not found:
            send_to_char(g, ch, "@wNone.@n\r\n")
        return

    num = parse_int(arg)
    if num < 0:
        send_to_char(g, ch, "That is not a valid fighter number\r\n")
        return
    fighting = any(
        d.connected == CON_PLAYING
        and d.character is not None
        and char_get_idnum(d.character) == num
        and char_in_arena(g, d.character)
        for d in each_desc(g)
    )
    if not fighting:
        send_to_char(g, ch, "A fighter with such a number was not found in the arena.\r\n")
        return
    act(
        g,
        "@wYou start watching the action surrounding that particular fighter in the arena.@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.actor),
    )
    act(g, "@C$n@w starts watching the action in the arena.@n", True, ch, None, None, act_target(act_to.room))
    char_prf_set(g, ch, pref_flag.arenawatch, True)
    char_set_arenawatch(ch, num)


def disp_rpp_store(g: GameWorld, ch: char_data) -> None:
    """This handles displaying the rpp item store to a player."""
    send_to_char(g, ch, "@m                        RPP Item Store@n\n")
    send_to_char(g, ch, "@D~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~@n\n")
    send_to_char(g, ch, "@GItem Name                      @gRPP Cost        @cChoice Number   @yMin Lvl@n\n")
    send_to_char(g, ch, "@WStardust Equipment Set         @D[@Y20@D]            @D[ @C1@D]            @w50@n\n")
    send_to_char(g, ch, "@WPlatinum Masamune (Sword Skill)@D[@Y 5@D]            @D[ @C2@D]            @w40@n\n")
    send_to_char(g, ch, "@WObsidian Dirk (Dagger Skill)   @D[@Y 5@D]            @D[ @C3@D]            @w40@n\n")
    send_to_char(g, ch, "@WEmerald Javelin (Spear Skill)  @D[@Y 5@D]            @D[ @C4@D]            @w40@n\n")
    send_to_char(g, ch, "@WIvory Cane (Club Skill)        @D[@Y 5@D]            @D[ @C5@D]            @w40@n\n")
    send_to_char(g, ch, "@WHyper X65 Cannon (Gun Skill)   @D[@Y 5@D]            @D[ @C6@D]            @w40@n\n")
    send_to_char(g, ch, "@WJagged Rock (Brawl skill)      @D[@Y 5@D]            @D[ @C7@D]            @w40@n\n")
    send_to_char(g, ch, "@WKachin Mountain                @D[@Y 8@D]            @D[ @C8@D]@n\n")
    send_to_char(g, ch, "@WSpar Booster                   @D[@Y15@D]            @D[ @C9@D]@n\n")
    send_to_char(g, ch, "@D~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~@n\n")
    send_to_char(g, ch, "@wSyntax: rpp 12 (choice number)@n\r\n")


def handle_rpp_store(g: GameWorld, ch: char_data, choice: int) -> None:
    """This handles buying an item from the rpp item store."""
    if choice < 1 or choice > len(_RPP_STORE):
        send_to_char(g, ch, "That is not a selection option!\r\n")
        return
    item = _RPP_STORE[choice - 1]

    if char_get_rp(ch) < item.cost:
        send_to_char(g, ch, "You do not have enough RPP to afford that option.\r\n")
        return
    if char_get_carry_weight(ch) + item.weight > getMaxCarryWeight(g, ch):
        send_to_char(g, ch, "You can not carry that much weight at this moment.\r\n")
        return
    if char_get_carry_items(ch) + item.count > char_can_carry_n(ch):
        if item.crowded_receipt:
            send_to_char(g, ch, "@R{:d}@W RPP from your Bank paid for your selection. Enjoy!@n\r\n", item.cost)
        else:
            send_to_char(g, ch, "You have too many items on you to carry anymore at this moment.\r\n")
        return
    if char_get_level(ch) < item.min_level:
        send_to_char(g, ch, "You are below the minimum level to equip it.\r\n")
        return

    for v in range(item.first, item.last + 1):
        _hand_over(g, ch, obj_vnum(v), item.heavy)
        if item.doubled is not None and v >= item.doubled:
            _hand_over(g, ch, obj_vnum(v), item.heavy)
    char_set_rp(ch, char_get_rp(ch) - item.cost)
    d = char_get_desc(ch)
    assert d is not None
    d.acct.rpp = char_get_rp(ch)
    save_account(d)
    save_char(g, ch)
    _receipt(g, ch, item)
    send_to_imm(g, str_format("RPP Purchase: {} {:d}", char_get_name(ch), item.cost))

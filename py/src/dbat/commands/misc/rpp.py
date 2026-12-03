"""RPP rewards, store and preferences, as libs/dbat/src/commands/misc/rpp.cpp ("practically an act.other.c part
two"): preference, instill, arena, and the RPP store and extra feature that rpp offers."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dataclasses import dataclass

from dbat.commands.base import Command, Name
from dbat.commands.informative.look import look_at_room
from dbat.consts import (
    MAX_OBJ_AFFECT,
    Apply,
    ConnectionState,
    ExtraFlag,
    FightPreference,
    Position,
    PrefFlag,
    Sex,
    act_to,
)
from dbat.db.players.pfile import save_char
from dbat.entities import Character
from dbat.entities.character_utils import (
    send_to_imm,
)
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.objects import read_object
from dbat.net.accounts import save_account
from dbat.net.messages import act, act_target, arena_watch
from dbat.skills import Skill
from dbat.structs import GameWorld, obj_vnum, room_vnum
from dbat.systems.races import get_size
from dbat.systems.search import search_target
from dbat.util.args import take_arg
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log
from dbat.util.stringutils import parse_int, str_eq_nocase

__all__ = ["CmdArena", "CmdInstill", "CmdPreference", "disp_rpp_store", "handle_rpp_store", "rpp_feature"]

_INSTILL_SYNTAX = "Syntax: instill (token) (target)\r\n"


@dataclass(frozen=True, slots=True)
class _specialization:
    """The specializations a player may choose, once"""

    name: str
    preference: FightPreference
    chosen: str


_SPECIALIZATIONS = (
    _specialization(
        "throw",
        FightPreference.THROWING,
        "You will now favor throwing weapons as fighting specialization. You're sure to nail it.\r\n",
    ),
    _specialization(
        "hand",
        FightPreference.HAND_TO_HAND,
        "You will now favor your body as your fighting specialization. Your body is ready.\r\n",
    ),
    _specialization(
        "ki",
        FightPreference.KI,
        "You will now favor your ki energy as your fighting specialization. I expect more than a few smoldering craters.\r\n",
    ),
    _specialization(
        "weapon",
        FightPreference.WEAPON,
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


def _receipt(g: GameWorld, ch: Character, item: _rpp_item) -> None:
    if item.bank_wording:
        ch.send("@R{:d}@W RPP from your Bank paid for your selection. Enjoy!@n\r\n", item.cost)
    else:
        ch.send("@R{:d}@W RPP paid for your selection. Enjoy!@n\r\n", item.cost)


def _hand_over(g: GameWorld, ch: Character, vnum: obj_vnum, heavy: int) -> None:
    obj = nn(read_object(g, vnum))
    if heavy:
        obj.weight = heavy
    ch.inventory.add(obj)
    obj.size = get_size(ch)


class CmdPreference(Command):
    names = (Name("preference", "preferenc"),)
    priority = 10

    def execute(self) -> None:
        ch, argument = self.ch, self.args
        if ch.is_npc():
            return

        arg, _ = take_arg(argument)
        if not arg:
            ch.send("Syntax: preference (throw | weapon | hand | ki)\r\n")
            return
        if ch.preference is not None:
            ch.send("You've already chosen a specialization. No going back.\r\n")
            return

        found = next((s for s in _SPECIALIZATIONS if str_eq_nocase(arg, s.name)), None)
        if found is None:
            ch.send("Syntax: preference (throw | weapon | hand | ki)\r\n")
            return
        ch.send(found.chosen)
        ch.preference = found.preference
        if found.preference != FightPreference.THROWING:
            return
        # Throwers get better at it
        if ch.skill_base(Skill.THROW) <= 90:
            ch.set_skill_base(Skill.THROW, ch.skill_base(Skill.THROW) + 10)
        elif ch.skill_base(Skill.THROW) < 100:
            ch.set_skill_base(Skill.THROW, 100)


def rpp_feature(g: GameWorld, ch: Character, arg: str) -> None:
    cost = 2

    if not arg:
        ch.send(
            "Syntax: rpp 13 (description)\nExample: rpp 13 a large red scar on his face\nDisplayed to others: He has a large red scar on his face.\r\n"
        )
        return
    if len(arg) > 60:
        ch.send("Please limit it to 60 characters.\r\n")
        return
    if cost > ch.rbank:
        ch.send("You do not have enough RPP in your Bank for that!\r\n")
        return

    change = bool(ch.feature)
    sex = "She" if ch.sex == Sex.FEMALE else "He" if ch.sex == Sex.MALE else "It"
    line = str_format("...{} has {}.", sex, arg)
    ch.rbank = ch.rbank - cost
    ch.send("@R{:d}@W RPP paid for your selection. Enjoy!@n\r\n", cost)
    ch.send("You now have the following line underneath you when someone sees you in a room as:\n@C{}@n\r\n", line)
    ch.feature = line
    if change:
        send_to_imm(
            g,
            str_format(
                "{} has altered their extra description. Make sure the reason is legit! If it is then reimb them 2 RPP.\r\n",
                ch.account_name(),
            ),
        )
        ch.send("The immortals have been notified about this change. It had better have been for a good reason.\r\n")
    mud_log("{} RPP Feature: '{}' Check for rule compliance.", ch.account_name(), line)


class CmdInstill(Command):
    names = (Name("instill", "instil"),)
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if ch.is_npc():
            return

        arg, rest = take_arg(argument)
        arg2, rest = take_arg(rest)
        if not arg or not arg2:
            ch.send(_INSTILL_SYNTAX)
            return
        token = self.find_carried(search_target(arg), _INSTILL_SYNTAX)
        if self.reject(token):
            return
        obj = self.find_carried(search_target(arg2), _INSTILL_SYNTAX)
        if self.reject(obj):
            return

        if not has_flag(token, ExtraFlag.TOKEN):
            ch.send("That is not a token.\r\n")
            return
        if has_flag(token, ExtraFlag.FORGED):
            ch.send("That token is a forgery!\r\n")
            return
        if not obj.is_wearable():
            ch.send("You can only instill tokens into equipment.\r\n")
            return
        if not has_flag(obj, ExtraFlag.SLOT1) and not has_flag(obj, ExtraFlag.SLOT2):
            ch.send("That piece of equipment does not have any slots.\r\n")
            return
        if has_flag(obj, ExtraFlag.SLOTS_FILLED):
            ch.send("That piece of equipment has already had its token slots filled. This can not be reversed.")
            return

        stat = token.affect_at(0).location
        places = range(MAX_OBJ_AFFECT)
        same = next((i for i in places if obj.affect_at(i).location is stat), None)
        empty = next((i for i in places if obj.affect_at(i).location is Apply.NONE), None)
        if same is None and empty is None:
            ch.send("This already has as many different stats as it can hold.\r\n")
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
        raise_ = token.affect_at(0).modifier
        token.extract()

        if has_flag(obj, ExtraFlag.SLOT1):
            set_flag(obj, ExtraFlag.SLOTS_FILLED, True)
        elif not has_flag(obj, ExtraFlag.SLOT_ONE):
            set_flag(obj, ExtraFlag.SLOT_ONE, True)
        else:
            set_flag(obj, ExtraFlag.SLOTS_FILLED, True)

        # Raise the stat where the equipment already has it, or add it in the first empty place
        if same is not None:
            obj.set_affect(same, stat, obj.affect_at(same).modifier + raise_)
        else:
            assert empty is not None
            obj.set_affect(empty, stat, raise_)


class CmdArena(Command):
    names = (Name("arena", "aren"),)
    min_position = Position.RESTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if ch.in_arena():
            ch.send("You are too busy competing to be a spectator.\r\n")
            return
        if not arg:
            ch.send(
                "Syntax: arena (fighter number of participant)\r\n        arena look\r\n        arena scan\r\n        arena stop\r\n"
            )
            return
        if str_eq_nocase(arg, "stop"):
            ch.send("You stop viewing what's going on in the arena.\r\n")
            set_flag(ch, PrefFlag.ARENAWATCH, False)
            ch.arenawatch = -1
            return
        if ch.in_room != room_vnum(17875):
            ch.send("You are not close enough to the arena floor to see it.\r\n")
            return

        if str_eq_nocase(arg, "look"):
            if not has_flag(ch, PrefFlag.ARENAWATCH):
                ch.send("You are not even watching anyone in the arena.\r\n")
                return
            if arena_watch(g, ch) is not None:
                look_at_room(g, arena_watch(g, ch), ch, 0)
            return

        if str_eq_nocase(arg, "scan"):
            found = False
            ch.send("@D---@CFighters in the arena@D---@n\r\n")
            for d in g.each_connection():
                if d.connected != ConnectionState.PLAYING or d.character is None or not d.character.in_arena():
                    continue
                act(
                    g,
                    str_format("@YFighter Number@D: @w{:d}, $N.@n", d.character.idnum),
                    True,
                    ch,
                    None,
                    d.character,
                    act_target(act_to.actor),
                )
                found = True
            if not found:
                ch.send("@wNone.@n\r\n")
            return

        num = parse_int(arg)
        if num < 0:
            ch.send("That is not a valid fighter number\r\n")
            return
        fighting = any(
            d.connected == ConnectionState.PLAYING
            and d.character is not None
            and d.character.idnum == num
            and d.character.in_arena()
            for d in g.each_connection()
        )
        if not fighting:
            ch.send("A fighter with such a number was not found in the arena.\r\n")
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
        set_flag(ch, PrefFlag.ARENAWATCH, True)
        ch.arenawatch = num


def disp_rpp_store(g: GameWorld, ch: Character) -> None:
    """This handles displaying the rpp item store to a player."""
    ch.send("@m                        RPP Item Store@n\n")
    ch.send("@D~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~@n\n")
    ch.send("@GItem Name                      @gRPP Cost        @cChoice Number   @yMin Lvl@n\n")
    ch.send("@WStardust Equipment Set         @D[@Y20@D]            @D[ @C1@D]            @w50@n\n")
    ch.send("@WPlatinum Masamune (Sword Skill)@D[@Y 5@D]            @D[ @C2@D]            @w40@n\n")
    ch.send("@WObsidian Dirk (Dagger Skill)   @D[@Y 5@D]            @D[ @C3@D]            @w40@n\n")
    ch.send("@WEmerald Javelin (Spear Skill)  @D[@Y 5@D]            @D[ @C4@D]            @w40@n\n")
    ch.send("@WIvory Cane (Club Skill)        @D[@Y 5@D]            @D[ @C5@D]            @w40@n\n")
    ch.send("@WHyper X65 Cannon (Gun Skill)   @D[@Y 5@D]            @D[ @C6@D]            @w40@n\n")
    ch.send("@WJagged Rock (Brawl skill)      @D[@Y 5@D]            @D[ @C7@D]            @w40@n\n")
    ch.send("@WKachin Mountain                @D[@Y 8@D]            @D[ @C8@D]@n\n")
    ch.send("@WSpar Booster                   @D[@Y15@D]            @D[ @C9@D]@n\n")
    ch.send("@D~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~@n\n")
    ch.send("@wSyntax: rpp 12 (choice number)@n\r\n")


def handle_rpp_store(g: GameWorld, ch: Character, choice: int) -> None:
    """This handles buying an item from the rpp item store."""
    if choice < 1 or choice > len(_RPP_STORE):
        ch.send("That is not a selection option!\r\n")
        return
    item = _RPP_STORE[choice - 1]

    if ch.rp < item.cost:
        ch.send("You do not have enough RPP to afford that option.\r\n")
        return
    if ch.carry_weight + item.weight > ch.maximum_carry_weight():
        ch.send("You can not carry that much weight at this moment.\r\n")
        return
    if ch.carry_items + item.count > ch.maximum_carried_items():
        if item.crowded_receipt:
            ch.send("@R{:d}@W RPP from your Bank paid for your selection. Enjoy!@n\r\n", item.cost)
        else:
            ch.send("You have too many items on you to carry anymore at this moment.\r\n")
        return
    if ch.total_level() < item.min_level:
        ch.send("You are below the minimum level to equip it.\r\n")
        return

    for v in range(item.first, item.last + 1):
        _hand_over(g, ch, obj_vnum(v), item.heavy)
        if item.doubled is not None and v >= item.doubled:
            _hand_over(g, ch, obj_vnum(v), item.heavy)
    ch.rp = ch.rp - item.cost
    d = ch.desc
    assert d is not None
    d.acct.rpp = ch.rp
    save_account(d)
    save_char(g, ch)
    _receipt(g, ch, item)
    send_to_imm(g, str_format("RPP Purchase: {} {:d}", ch.display_name(), item.cost))

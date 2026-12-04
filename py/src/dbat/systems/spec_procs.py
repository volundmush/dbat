"""Special procedures, as libs/dbat/src/systems/spec_procs.cpp (and mail.cpp's postmaster, shop.cpp's shop_keeper
and guild.cpp's guild).

The boot assigns them to rooms, mobs and objects (spec_assign); each takes (g, ch, me, cmd, argument) and says
whether it took the command.
"""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Final

from dbat.commands.base import Match, cmd_is
from dbat.consts import (
    AdminFlag,
    AdminLevel,
    AffFlag,
    ConnectionState,
    ExtraFlag,
    FindFlag,
    LogLevel,
    PlayerFlag,
    PrefFlag,
    RoomFlag,
    WearSlot,
    act_to,
)
from dbat.entities import Object
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.room_utils import room_of
from dbat.races import Race
from dbat.structs import id_list, mob_vnum, obj_vnum, player_special_data, room_vnum
from dbat.util.args import take_arg
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log, mudlog
from dbat.util.rng import rand_number
from dbat.util.stringutils import add_commas, parse_int, str_eq_nocase
lazy from dbat.commands.objects import CmdDrop
lazy from dbat.db.etc.auction import auc_save
lazy from dbat.db.players.accounts import rIntro
lazy from dbat.db.players.pfile import load_char, save_char
lazy from dbat.entities.characters import clear_char, read_mobile
lazy from dbat.entities.game_world import game_now
lazy from dbat.entities.iterate import first_obj, room_contents, room_people
lazy from dbat.entities.objects import obj_get_vnum
lazy from dbat.entities.relocate import char_to_room, obj_to_room
lazy from dbat.entities.room_utils import (
    room_contents_slot,
    room_get_gravity,
    room_set_gravity,
)
lazy from dbat.net.messages import act, act_target, send_to_room
lazy from dbat.systems.local_limits import gain_exp
lazy from dbat.systems.search import get_char_room, get_obj_in_list_vis, get_player_vis, search_target

if TYPE_CHECKING:
    from dbat.entities import Character
    from dbat.structs import GameWorld

__all__ = [
    "SPECIAL",
    "auction",
    "augmenter",
    "bank",
    "check_mob_in_room",
    "dump",
    "expire_auction_lots",
    "gravity",
    "guild",
    "healtank",
    "npc_steal",
    "num_players_in_room",
    "pet_shops",
    "postmaster",
    "shop_keeper",
]

# SPECIAL(name): bool name(GameWorld *g, Character *ch, void *me, int cmd, std::string_view argument)
type SPECIAL = Callable[[GameWorld, Character, object, Match | None, str], bool]


# ********************************************************************
# *  Special procedures for mobiles                                  *
# ********************************************************************


def dump(g: GameWorld, ch: Character, me: object, cmd: Match | None, argument: str) -> bool:
    while (k := first_obj(g, room_contents_slot(g, ch.in_room) or id_list())) is not None:
        act(g, "$p vanishes in a puff of smoke!", False, None, k, None, act_target(act_to.room))
        k.extract()

    if not cmd_is(cmd, "drop"):
        return False

    CmdDrop.run(ch, argument, cmd)

    value = 0
    while (k := first_obj(g, room_contents_slot(g, ch.in_room) or id_list())) is not None:
        act(g, "$p vanishes in a puff of smoke!", False, None, k, None, act_target(act_to.room))
        value += max(1, min(50, k.cost // 10))
        k.extract()

    if value:
        ch.send("You are awarded for outstanding performance.\r\n")
        act(g, "$n has been awarded for being a good citizen.", True, ch, None, None, act_target(act_to.room))
        if ch.total_level() < 3:
            gain_exp(g, ch, value)
        else:
            ch.gold = ch.gold + value
    return True


# ********************************************************************
# *  General special procedures for mobiles                          *
# ********************************************************************


def num_players_in_room(g: GameWorld, room: room_vnum | None) -> int:
    num_players = 0
    for i in g.each_connection():
        if i.connected != ConnectionState.PLAYING:
            continue
        if i.character is None:
            continue
        if room_of(g, i.character.in_room) is None:
            continue
        if i.character.in_room != room:
            continue
        if i.character.admlevel >= AdminLevel.IMMORTAL and has_flag(i.character, PrefFlag.NOHASSLE):
            continue  # Ignore Imms
        num_players += 1
    return num_players


def check_mob_in_room(g: GameWorld, mob: mob_vnum, room: room_vnum | None) -> bool:
    found = False
    for i in g.each_character():
        if i.mob_vnum() == mob and i.in_room == room:
            found = True
    return found


def _pet_price(pet: Character) -> int:
    return pet.total_level() * 300


def pet_shops(g: GameWorld, ch: Character, me: object, cmd: Match | None, argument: str) -> bool:
    # The pets wait in the room after this one.
    here = ch.in_room
    following = g.rooms.after(here if here is not None else room_vnum(-1))  # nowhere, as -1: before every room
    pet_room = following.number if following is not None else None

    if cmd_is(cmd, "list"):
        ch.send("Available pets are:\r\n")
        for tch in room_people(g, pet_room):
            # No, you can't have the Implementor as a pet if he's in there.
            if not tch.is_npc():
                continue
            ch.send("{:>8d} - {}\r\n", _pet_price(tch), tch.display_name())
        return True
    if cmd_is(cmd, "buy"):
        which, rest = take_arg(argument)
        pet_name, rest = take_arg(rest)

        pet = get_char_room(g, search_target(which), pet_room)
        if pet is None or not pet.is_npc():
            ch.send("There is no such pet!\r\n")
            return True
        if ch.gold < _pet_price(pet):
            ch.send("You don't have enough zenni!\r\n")
            return True
        ch.gold = ch.gold - _pet_price(pet)

        nr = pet.nr
        pet = nn(read_mobile(g, nr if nr is not None else mob_vnum(-1)))  # none reads no mob, as -1 did
        pet.exp = 0
        set_flag(pet, AffFlag.CHARM, True)

        if pet_name:
            pet.name = str_format("{} {}", pet.name, pet_name)
            pet.description = str_format("{}A small sign on a chain around the neck says 'My name is {}'\r\n",
                                           pet.description, pet_name)  # fmt: skip
        char_to_room(g, pet, ch.in_room)
        pet.follow(ch)
        pet.master_id = ch.idnum

        # Be certain that pets can't get/carry/use/wield/wear items
        pet.carry_weight = 1000
        pet.carry_items = 100

        ch.send("May you enjoy your pet.\r\n")
        act(g, "$n buys $N as a pet.", False, ch, None, pet, act_target(act_to.room))
        return True

    # All commands except list and buy
    return False


def _plural(n: int) -> str:
    return "s" if n > 1 else ""


def _scouter_news(g: GameWorld, ch: Character, text: str) -> None:
    """text to everyone else playing who wears a scouter."""
    for d in g.each_connection():
        if d.connected != ConnectionState.PLAYING or nn(d.character).is_npc():
            continue
        if d.character is ch:
            continue
        if nn(d.character).equipment[WearSlot.EYE] is not None:
            nn(d.character).send(text)


AUCTION_ROOM: Final = room_vnum(80)
AUCTION_TIME: Final = 604800  # how long a lot stays up


def expire_auction_lots(g: GameWorld) -> None:
    """The lots whose time is up are gone."""
    for obj in list(room_contents(g, AUCTION_ROOM)):
        if obj.aucter > 0 and obj.aucTime + AUCTION_TIME <= game_now(g):
            set_flag(room_of(g, AUCTION_ROOM), RoomFlag.HOUSE_CRASH, False)
            obj.extract()


def auction(g: GameWorld, ch: Character, me: object, cmd: Match | None, argument: str) -> bool:
    found = False
    auct_room = AUCTION_ROOM

    if cmd_is(cmd, "cancel"):
        for obj in room_contents(g, auct_room):
            if obj.aucter != ch.id:
                continue
            found = True

            if obj.curBidder != -1 and obj.aucTime + 518400 > game_now(g):
                ch.send("Unable to cancel. Someone has already bid on it and their bid license hasn't expired.\r\n")  # fmt: skip
                remain = (obj.aucTime + 518400) - game_now(g)
                day = remain % 604800 // 86400
                hour = remain % 86400 // 3600
                minu = remain % 3600 // 60
                ch.send("Time Till License Expiration: {:d} day{}, {:d} hour{}, {:d} minute{}.\r\n", day, _plural(day), hour, _plural(hour), minu, _plural(minu))  # fmt: skip
                continue

            ch.send("@wYou cancel the auction of {}@w and it is returned to you.@n\r\n", obj.short_description)  # fmt: skip
            _scouter_news(g, ch, str_format("@RScouter Auction News@D: @GThe auction of @w{}@G has been canceled.\r\n",
                                            obj.short_description))  # fmt: skip
            obj.leave()
            ch.inventory.add(obj)
            auc_save(g)

        if not found:
            ch.send("There are no items being auctioned by you.\r\n")
        return True

    if cmd_is(cmd, "pickup"):
        founded = False
        for obj in room_contents(g, auct_room):
            if obj.curBidder != ch.id:
                continue
            found = True

            if obj.aucter <= 0:
                continue
            if obj.bid > ch.gold:
                ch.send("Unable to purchase {}, you don't have enough money on hand.\r\n", obj.short_description)  # fmt: skip
                continue
            if obj.aucTime + 86400 > game_now(g):
                remain = (obj.aucTime + 86400) - game_now(g)
                hour = remain % 86400 // 3600
                minu = remain % 3600 // 60
                ch.send("Unable to purchase {}, minimum time to bid is 24 hours. {:d} hour{} and {:d} minute{} remain.\r\n", obj.short_description, hour, _plural(hour), minu, _plural(minu))  # fmt: skip
                continue

            ch.gold = ch.gold - obj.bid
            obj.leave()
            ch.inventory.add(obj)
            ch.send("You pay {} zenni and receive the item.\r\n", add_commas(obj.bid))
            auc_save(g)

            for d in g.each_connection():
                if d.connected != ConnectionState.PLAYING or nn(d.character).is_npc():
                    continue
                other = nn(d.character)
                if other is ch:
                    continue
                if other.idnum == obj.aucter:
                    founded = True
                    other.bank_gold = other.bank_gold + obj.bid
                    if other.equipment[WearSlot.EYE] is not None:
                        other.send("@RScouter Auction News@D: @GSomeone has purchased your @w{}@G and you had the money put in your bank account.\r\n", obj.short_description)  # fmt: skip
                elif other.equipment[WearSlot.EYE] is not None:
                    other.send("@RScouter Auction News@D: @GSomeone has purchased the @w{}@G that was on auction.\r\n", obj.short_description)  # fmt: skip

            if not founded:
                vict = Character(g)
                clear_char(vict)
                vict.player_specials = player_special_data()
                player_i = load_char(g, obj.auctname, vict)
                if player_i <= -1:
                    vict.free()
                    continue
                vict.bank_gold = vict.bank_gold + obj.bid
                vict.pfilepos = player_i
                save_char(g, vict)
                vict.free()

        if not found:
            ch.send("There are no items that you have bid on.\r\n")
        return True

    if cmd_is(cmd, "auction"):
        arg, rest = take_arg(argument)
        arg2, rest = take_arg(rest)

        if not arg or not arg2:
            ch.send("Auction what item and for how much?\r\n")
            return True

        value = parse_int(arg2)

        obj2 = get_obj_in_list_vis(g, ch, search_target(arg), ch.carrying)
        if obj2 is None:
            ch.send("You don't have that item to auction.\r\n")
            return True
        if value <= 999:
            ch.send("Do not auction anything for less than 1,000 zenni.\r\n")
            return True
        if has_flag(obj2, ExtraFlag.BROKEN):
            act(g, "$P is broken and we will not accept it.", False, ch, None, obj2, act_target(act_to.actor))
            return True
        if has_flag(obj2, ExtraFlag.NODONATE):
            act(g, "$P is junk and we will not accept it.", False, ch, None, obj2, act_target(act_to.actor))
            return True

        obj2.bid = value
        obj2.startbid = 0
        obj2.aucter = 0
        obj2.aucTime = 0

        obj2.bid = value
        obj2.startbid = obj2.bid
        obj2.aucter = ch.id
        obj2.auctname = ch.display_name()
        obj2.aucTime = game_now(g)
        obj2.curBidder = -1
        obj2.leave()
        obj_to_room(g, obj2, auct_room)
        auc_save(g)
        ch.send("You place {} on auction for {} zenni.\r\n", obj2.short_description, add_commas(obj2.bid))  # fmt: skip
        mud_log(str_format("AUCTION: {} places {} on auction for {}", ch.display_name(),
                           obj2.short_description, add_commas(obj2.bid)))  # fmt: skip
        _scouter_news(g, ch, str_format(
            "@RScouter Auction News@D: @GThe item, @w{}@G, has been placed on auction for @Y{}@G zenni.@n\r\n",
            obj2.short_description, add_commas(obj2.bid)))  # fmt: skip
        return True

    # All commands except list and buy
    return False


# ********************************************************************
# *  Special procedures for objects                                  *
# ********************************************************************


def _last_in_room(g: GameWorld, ch: Character, vnum: int) -> Object | None:
    """The last object of that vnum lying in ch's room."""
    found: Object | None = None
    for i in room_contents(g, ch.in_room):
        if obj_get_vnum(g, i) == obj_vnum(vnum):
            found = i
    return found


_HTANK_HELP = "@WHealing Tank Commands:\r\nhtank [ enter | exit | check ]@n"


def healtank(g: GameWorld, ch: Character, me: object, cmd: Match | None, argument: str) -> bool:
    arg, _ = take_arg(argument)
    htank = _last_in_room(g, ch, 65)

    if not cmd_is(cmd, "htank"):
        return False
    if htank is None:
        return False
    if not arg:
        ch.send(_HTANK_HELP)
        return True

    if str_eq_nocase("enter", arg):
        if has_flag(ch, PlayerFlag.HEALT):
            ch.send("You are already inside a healing tank!\r\n")
            return True
        master = ch.master
        if master is not None and master is not ch:
            ch.send("You can't enter it while following someone!\r\n")
            return True
        if ch.race is Race.ANDROID:
            ch.send("A healing tank will have no effect on you.\r\n")
            return True
        if htank.healcharge <= 0:
            ch.send("That healing tank needs to recharge, wait a while.\r\n")
            return True
        if has_flag(htank, ExtraFlag.BROKEN):
            ch.send("It is broken! You will need to fix it yourself or wait for someone else to fix it.\r\n")  # fmt: skip
            return True
        if ch.sits is not None:
            ch.send("You are already on something.\r\n")
            return True
        if htank.sitting is not None:
            ch.send("Someone else is already inside that healing tank!\r\n")
            return True
        ch.charge = 0
        set_flag(ch, PlayerFlag.CHARGE, False)
        ch.chargeto = 0
        ch.barrier = 0
        act(g, "@wYou step inside the healing tank and put on its breathing mask. A water like solution pours over your body until the tank is full.@n",
            True, ch, None, None, act_target(act_to.actor))  # fmt: skip
        act(g, "@C$n@w steps inside the healing tank and puts on its breathing mask. A water like solution pours over $s body until the tank is full.@n",
            True, ch, None, None, act_target(act_to.room))  # fmt: skip
        set_flag(ch, PlayerFlag.HEALT, True)
        ch.sits = htank
        htank.sitting = ch
        return True
    if str_eq_nocase("exit", arg):
        if not has_flag(ch, PlayerFlag.HEALT):
            ch.send("You are not inside a healing tank.\r\n")
            return True
        act(
            g,
            "@wThe healing tank drains and you exit it shortly after.",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(g, "@C$n@w exits the healing tank after letting it drain.@n", True, ch, None, None,
            act_target(act_to.room))  # fmt: skip
        set_flag(ch, PlayerFlag.HEALT, False)
        htank.sitting = None
        ch.sits = None
        return True
    if str_eq_nocase("check", arg):
        charge = htank.healcharge
        if 0 < charge < 20:
            ch.send("The healing tank has {:d} bars of energy displayed on its meter.\r\n", charge)
        elif charge <= 0:
            ch.send("The healing tank has no energy displayed on its meter.\r\n")
        else:
            ch.send("The healing tank has full energy shown on its meter.\r\n")
        return True
    ch.send(_HTANK_HELP)
    return True


# augment's stats: (the words for it, its field, the message when it's at 100)
_AUGMENTS = (
    (("strength", "str"), "str", "Your strength is already as high as it can possibly go.\r\n"),
    (("intelligence", "int"), "intel", "Your intelligence is already as high as it can possibly go.\r\n"),
    (("constitution", "con"), "con", "Your constitution is already as high as it can possibly go.\r\n"),
    (("speed", "spe"), "cha", "Your speed is already as high as it can possibly go.\r\n"),
    (("agility", "agi"), "dex", "Your agility is already as high as it can possibly go.\r\n"),
    (("wisdom", "wis"), "wis",
     "Your wisdom how somehow been measured is already as high as it can possibly go.\r\n"),
)  # fmt: skip


def augmenter(g: GameWorld, ch: Character, me: object, cmd: Match | None, argument: str) -> bool:
    """This controls stat augmenter functions."""
    arg, _ = take_arg(argument)

    if not cmd_is(cmd, "augment"):  # They are not using the right command, ignore them.
        return False

    r = ch.real_abils
    if not arg:
        ch.send("@D                        -----@WBody Augmentations@D-----@n\r\n")
        for label, field in (("@RStrength    ", "str"), ("@BIntelligence", "intel"), ("@CWisdom      ", "wis"),
                             ("@GConstitution", "con"), ("@mAgility     ", "dex"), ("@YSpeed       ", "cha")):  # fmt: skip
            stat = getattr(r, field)
            ch.send(label + "@y: @WCurrently measured at @w{:d}@W, cost to augment @Y{}@W.@n\r\n", stat, add_commas(stat * 1200))  # fmt: skip
        ch.send("\r\n")
        return True

    for words, field, capped in _AUGMENTS:
        if not (str_eq_nocase(words[0], arg) or str_eq_nocase(words[1], arg)):
            continue
        stat = getattr(r, field)
        cost = stat * 1200
        if stat >= 100:
            ch.send(capped)
        elif ch.gold < cost:
            ch.send("You can not afford the price!\r\n")
        else:  # They can augment it!
            act(g, "@WThe machine's arm moves out and quickly augments your body with microscopic attachments.@n",
                True, ch, None, None, act_target(act_to.actor))  # fmt: skip
            act(g, "@WThe Augmenter 9001 moves its arm over to @C$n@W and quickly operates on $s body.@n", True, ch,
                None, None, act_target(act_to.room))  # fmt: skip
            setattr(r, field, getattr(r, field) + 1)
            ch.gold = ch.gold - cost
            save_char(g, ch)
        return True
    ch.send("Syntax: augment [str | con | int | wis | agi | spe]\r\n")
    return True


_GRAVITY_HELP = ("@WGravity Commands:@n\r\n",
                 "@Wgravity [ 0 | N | 10 | 20 | 30 | 40 | 50 | 100 | 200 ]\r\n          [  300 | 400 | 500 | 1,000 | 5,000 | 10,000  ]@n\r\n")  # fmt: skip

# the settings past ten times, and how each is said
_GRAVITIES = ((20, "twenty"), (30, "thirty"), (40, "fourty"), (50, "fifty"), (100, "one hundred"),
              (200, "two hundred"), (300, "three hundred"), (400, "four hundred"), (500, "five hundred"),
              (1000, "one thousand"), (5000, "five thousand"), (10000, "ten thousand"))  # fmt: skip

_GRAVITY_HUM = "It hums for a moment\r\nbefore you feel the pressure on your body change.\r\n"
_GRAVITY_ROOM = "@W$n@w pushes some buttons on the gravity generator, and you feel a change in pressure on your body.@n"


def _gravity_set(g: GameWorld, ch: Character, obj: Object, how: str, gravity: int, weight: int, aura: bool) -> None:
    ch.send("You punch in " + how + " gravity on the generator. " + _GRAVITY_HUM)
    act(g, _GRAVITY_ROOM, True, ch, None, None, act_target(act_to.room))
    room = ch.in_room
    if aura and has_flag(room_of(g, room), RoomFlag.AURA):
        set_flag(room_of(g, room), RoomFlag.AURA, False)
        send_to_room(g, room, "The increased gravity forces the aura to disappear.\r\n")
    room_set_gravity(g, room, gravity)
    obj.weight = weight


def gravity(g: GameWorld, ch: Character, me: object, cmd: Match | None, argument: str) -> bool:
    """This controls gravity generator functions."""
    arg, _ = take_arg(argument)
    found = _last_in_room(g, ch, 11)
    if not (cmd_is(cmd, "gravity") or cmd_is(cmd, "generator")):
        return False
    if not arg:
        for line in _GRAVITY_HELP:
            ch.send(line)
        return True
    obj = nn(found)
    if has_flag(obj, ExtraFlag.BROKEN):
        ch.send("It's broken!\r\n")
        return True

    room = ch.in_room
    heavy_world = has_flag(room_of(g, room), RoomFlag.VEGETA) or has_flag(room_of(g, room), RoomFlag.GRAVITYX10)
    if str_eq_nocase("N", arg) or str_eq_nocase("n", arg) or str_eq_nocase("0", arg):
        if obj.weight == 0:
            ch.send("The gravity generator is already set to that.\r\n")
            return True
        _gravity_set(g, ch, obj, "normal", 10 if heavy_world else 0, 0, False)
        return True
    if str_eq_nocase("10", arg):
        if obj.weight == 10:
            ch.send("The gravity generator is already set to that.\r\n")
            return True
        if room_get_gravity(g, room) == 10 and heavy_world:
            ch.send("The gravity around you is already at that.\r\n")
            return True
        if heavy_world:
            _gravity_set(g, ch, obj, "normal", 10, 0, True)
        else:
            _gravity_set(g, ch, obj, "ten times", 10, 10, False)
        return True
    for setting, said in _GRAVITIES:
        if str_eq_nocase(str(setting), arg):
            if obj.weight == setting:
                ch.send("The gravity generator is already set to that.\r\n")
                return True
            _gravity_set(g, ch, obj, said + " times", setting, setting, True)
            return True
    ch.send("That is not a proper command for this device.\r\n")
    for line in _GRAVITY_HELP:
        ch.send(line)
    return True


def bank(g: GameWorld, ch: Character, me: object, cmd: Match | None, argument: str) -> bool:
    num = 0
    obj = _last_in_room(g, ch, 3034)  # an ATM here, if any: this also runs for a carried cashcard
    broken = obj is not None and has_flag(obj, ExtraFlag.BROKEN)

    if cmd_is(cmd, "balance"):
        if broken:
            ch.send("The ATM is broken!\r\n")
            return True
        if ch.bank_gold > 0:
            ch.send("Your current balance is {:d} zenni.\r\n", ch.bank_gold)
        else:
            ch.send("You currently have no money deposited.\r\n")
        return True

    if cmd_is(cmd, "wire"):
        arg, rest = take_arg(argument)
        arg2, rest = take_arg(rest)
        if broken:
            ch.send("The ATM is broken!\r\n")
            return True
        amount = parse_int(arg)
        if amount <= 0:
            ch.send("How much do you want to transfer?\r\n")
            return True
        fee = amount + amount // 100
        if ch.bank_gold < fee:
            ch.send("You don't have that much zenni in the bank (plus 1{} charge)!\r\n", "%")
            return True
        if not arg2:
            ch.send("You want to transfer it to who?!\r\n")
            return True
        vict = get_player_vis(g, ch, search_target(arg2), FindFlag.CHAR_WORLD)
        if vict is None:
            vict = Character(g)
            clear_char(vict)
            vict.player_specials = player_special_data()
            name = rIntro(ch, arg2)
            player_i = load_char(g, name, vict)
            if player_i <= -1:
                vict.free()
                ch.send("That person doesn't exist.\r\n")
                return True
            d = nn(ch.desc)
            if not d.acct.user:
                ch.send("There is an error. Report to Iovan.")
                return True
            if any(str_eq_nocase(vict.display_name(), slot) for slot in d.acct.slots):
                ch.send("You can not transfer money to your own offline characters...")
                vict.free()
                return True
            vict.bank_gold = vict.bank_gold + amount
            ch.bank_gold = ch.bank_gold - fee
            vict.pfilepos = player_i
            mudlog(g, LogLevel.NORMAL, max(AdminLevel.IMPLEMENTOR, ch.invis_level), True,
                   "EXCHANGE: {} gave {} zenni to user {}", ch.display_name(), add_commas(amount),
                   vict.display_name())  # fmt: skip
            save_char(g, vict)
            vict.free()
        else:
            vict.bank_gold = vict.bank_gold + amount
            ch.bank_gold = ch.bank_gold - fee
            vict.send("@WYou have just had @Y{}@W zenni wired into your bank account.@n\r\n", add_commas(amount))  # fmt: skip
        ch.send("You transfer {} zenni to them.\r\n", add_commas(amount))
        act(g, "$n makes a bank transaction.", True, ch, None, None, act_target(act_to.room))
        return True

    if cmd_is(cmd, "deposit"):
        if broken:
            ch.send("The ATM is broken!\r\n")
            return True
        amount = parse_int(argument)
        if amount <= 0:
            ch.send("How much do you want to deposit?\r\n")
            return True
        if ch.gold < amount:
            ch.send("You don't have that much zenni!\r\n")
            return True
        ch.gold = ch.gold - amount
        ch.bank_gold = ch.bank_gold + amount
        ch.send("You deposit {:d} zenni.\r\n", amount)
        act(g, "$n makes a bank transaction.", True, ch, None, None, act_target(act_to.room))
        return True

    if cmd_is(cmd, "withdraw"):
        if broken:
            ch.send("The ATM is broken!\r\n")
            return True
        amount = parse_int(argument)
        if amount <= 0:
            ch.send("How much do you want to withdraw?\r\n")
            return True
        if ch.bank_gold < amount:
            ch.send("You don't have that much zenni!\r\n")
            return True
        if ch.bank_gold - (amount + (1 + amount // 100)) < 0:
            amount = amount + amount // 100 if amount >= 100 else amount + 1
            ch.send("You need at least {} in the bank with the 1 percent withdraw fee.\r\n", add_commas(amount))  # fmt: skip
            return True
        if ch.gold + amount > ch.maximum_gold():
            ch.send("You can only carry {} zenni, you left the rest.\r\n", add_commas(ch.maximum_gold()))
            diff = (ch.gold + amount) - ch.maximum_gold()
            ch.gold = ch.maximum_gold()
            amount -= diff
            if amount >= 100:
                num = amount // 100
                ch.bank_gold = ch.bank_gold - (amount + num)
            else:
                ch.bank_gold = ch.bank_gold - (amount + 1)
            ch.send("You withdraw {} zenni,  and pay {} in withdraw fees.\r\n.\r\n", add_commas(amount), add_commas(num))  # fmt: skip
            act(g, "$n makes a bank transaction.", True, ch, None, None, act_target(act_to.room))
            return True
        ch.gold = ch.gold + amount
        if amount >= 100:
            num = amount // 100
            ch.bank_gold = ch.bank_gold - (amount + num)
        else:
            ch.bank_gold = ch.bank_gold - (amount + 1)
        ch.send("You withdraw {} zenni, and pay {} in withdraw fees.\r\n", add_commas(amount), add_commas(num))  # fmt: skip
        act(g, "$n makes a bank transaction.", True, ch, None, None, act_target(act_to.room))
        return True
    return False


def postmaster(g: GameWorld, ch: Character, me: object, cmd: Match | None, argument: str) -> bool:
    """(mail.cpp) The postmaster: mail, check, receive (dbat.db.mail does them)."""
    from dbat.db.mail import postmaster as _postmaster

    return _postmaster(g, ch, me, cmd, argument)


def shop_keeper(g: GameWorld, ch: Character, me: object, cmd: Match | None, argument: str) -> bool:
    """(shop.cpp) A shopkeeper's commands: buying, selling, valuing, listing, appraising, and stealing (systems.shop
    does them)."""
    from dbat.entities import Character as _char_data

    keeper = me
    assert isinstance(keeper, _char_data)
    shop = next((s for s in g.shops.all() if s.keeper == keeper.nr), None)
    if shop is None:
        return False
    if shop.func is not None and shop.func(g, ch, me, cmd, argument):  # type: ignore[operator] (secondary function)
        return True
    if keeper is ch:
        if cmd:
            shop.lastsort = 0  # Safety in case "drop all"
        return False
    if ch.in_room not in shop.in_room:  # ok_shop_room()
        return False
    if not keeper.is_awake():
        return False
    from dbat.systems.shop import shop_command  # shop assigns this as the keepers' procedure

    return shop_command(g, ch, keeper, shop, cmd, argument)


def guild(g: GameWorld, ch: Character, me: object, cmd: Match | None, argument: str) -> bool:
    """(guild.cpp) A guildmaster's commands: practice, gain, forget, study, grand (systems.guild does them)."""
    from dbat.entities import Character as _char_data

    keeper = me
    assert isinstance(keeper, _char_data)
    guild_nr = next((gd for gd in g.guilds.all() if gd.gm == keeper.nr), None)
    if guild_nr is None:
        return False
    if guild_nr.func is not None and guild_nr.func(g, ch, me, cmd, argument):  # type: ignore[operator]
        return True  # the mob's own special
    # Is the GM able to train?
    if not keeper.is_awake():
        return False
    from dbat.systems.guild import guild_command  # guild assigns this as the masters' procedure

    return guild_command(g, ch, keeper, guild_nr, cmd, argument)


def npc_steal(g: GameWorld, ch: Character, victim: Character) -> None:
    if victim.is_npc():
        return
    if ch.is_npc():
        return
    if has_flag(victim, AdminFlag.NOSTEAL):
        return
    if not ch.can_see(victim):
        return

    if victim.is_awake() and rand_number(g, 0, ch.total_level()) == 0:
        act(g, "You discover that $n has $s hands in your wallet.", False, ch, None, victim, act_target(act_to.vict))
        act(g, "$n tries to steal zenni from $N.", True, ch, None, victim, act_target(act_to.notvict))
    else:
        # Steal some gold coins
        gold = victim.gold * rand_number(g, 1, 10) // 100
        if gold > 0:
            ch.gold = ch.gold + gold
            victim.gold = victim.gold - gold

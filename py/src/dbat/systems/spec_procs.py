"""Special procedures, as libs/dbat/src/systems/spec_procs.cpp (and mail.cpp's postmaster, shop.cpp's shop_keeper
and guild.cpp's guild).

The boot assigns them to rooms, mobs and objects (spec_assign); each takes (g, ch, me, cmd, argument) and says
whether it took the command.
"""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from dbat.consts import (
    ADMLVL_IMMORT,
    ADMLVL_IMPL,
    CON_PLAYING,
    LOG_NRM,
    SCMD_DROP,
    WEAR_EYE,
    act_to,
    admin_flag,
    aff_flag,
    extra_flag,
    find_flag,
    player_flag,
    pref_flag,
    room_flag,
)
from dbat.structs import id_list, mob_vnum, obj_data, obj_vnum, player_special_data, room_vnum
from dbat.util.args import take_arg
from dbat.util.cint import cdiv, cmod, int32, nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log, mudlog
from dbat.util.rng import rand_number
from dbat.util.stringutils import add_commas, parse_int, str_eq_nocase
lazy from dbat.commands.act_item import do_drop
lazy from dbat.db.etc.auction import auc_save
lazy from dbat.db.players.accounts import rIntro
lazy from dbat.db.players.pfile import load_char, save_char
lazy from dbat.entities.accessors import (
    char_get_admlevel,
    char_get_alias,
    char_get_bank_gold,
    char_get_ddesc,
    char_get_desc,
    char_get_equipment,
    char_get_gold,
    char_get_id,
    char_get_idnum,
    char_get_in_room,
    char_get_inventory,
    char_get_invis_level,
    char_get_master,
    char_get_nr,
    char_get_sits,
    char_set_alias,
    char_set_bank_gold,
    char_set_barrier,
    char_set_carry_items,
    char_set_carry_weight,
    char_set_charge,
    char_set_chargeto,
    char_set_ddesc,
    char_set_exp,
    char_set_gold,
    char_set_master_id,
    char_set_pfilepos,
    char_set_sits,
    obj_get_aucter,
    obj_get_aucTime,
    obj_get_auctname,
    obj_get_bid,
    obj_get_cost,
    obj_get_curBidder,
    obj_get_healcharge,
    obj_get_short_description,
    obj_get_sitting,
    obj_get_weight,
    obj_set_aucter,
    obj_set_aucTime,
    obj_set_auctname,
    obj_set_bid,
    obj_set_curBidder,
    obj_set_sitting,
    obj_set_startbid,
    obj_set_weight,
)
lazy from dbat.entities.character_utils import (
    add_follower,
    char_adm_flagged,
    char_aff_set,
    char_can_see,
    char_get_level,
    char_get_mob_vnum,
    char_get_name,
    char_gold_carry,
    char_is_android,
    char_is_awake,
    char_is_npc,
    char_plr_flagged,
    char_plr_set,
    char_prf_flagged,
    send_to_char,
)
lazy from dbat.entities.characters import clear_char, read_mobile
lazy from dbat.entities.extract import extract_obj, free_char
lazy from dbat.entities.game_world import game_now
lazy from dbat.entities.iterate import each_char, each_desc, first_obj, room_contents, room_people
lazy from dbat.entities.object_utils import obj_extra_flagged
lazy from dbat.entities.objects import obj_get_vnum
lazy from dbat.entities.relocate import char_to_room, obj_from_char, obj_from_room, obj_to_char, obj_to_room
lazy from dbat.entities.room_utils import (
    room_contents_slot,
    room_flagged,
    room_get_gravity,
    room_of,
    room_set_flag,
    room_set_gravity,
)
lazy from dbat.net.messages import act, act_target, send_to_room
lazy from dbat.systems.local_limits import gain_exp
lazy from dbat.systems.search import get_char_room, get_obj_in_list_vis, get_player_vis, search_target

if TYPE_CHECKING:
    from dbat.structs import GameWorld, char_data

__all__ = [
    "SPECIAL",
    "auction",
    "augmenter",
    "bank",
    "check_mob_in_room",
    "dump",
    "gravity",
    "guild",
    "healtank",
    "npc_steal",
    "num_players_in_room",
    "pet_shops",
    "postmaster",
    "shop_keeper",
]

# SPECIAL(name): bool name(GameWorld *g, char_data *ch, void *me, int cmd, std::string_view argument)
type SPECIAL = Callable[[GameWorld, char_data, object, int, str], bool]


def _cmd_is(g: GameWorld, cmd: int, name: str) -> bool:
    """The C++'s CMD_IS()."""
    return g.complete_cmd_info[cmd].command == name


# ********************************************************************
# *  Special procedures for mobiles                                  *
# ********************************************************************


def dump(g: GameWorld, ch: char_data, me: object, cmd: int, argument: str) -> bool:
    while (k := first_obj(g, room_contents_slot(g, char_get_in_room(ch)) or id_list())) is not None:
        act(g, "$p vanishes in a puff of smoke!", False, None, k, None, act_target(act_to.room))
        extract_obj(g, k)

    if not _cmd_is(g, cmd, "drop"):
        return False

    do_drop(g, ch, argument, cmd, SCMD_DROP)

    value = 0
    while (k := first_obj(g, room_contents_slot(g, char_get_in_room(ch)) or id_list())) is not None:
        act(g, "$p vanishes in a puff of smoke!", False, None, k, None, act_target(act_to.room))
        value += max(1, min(50, cdiv(obj_get_cost(k), 10)))
        extract_obj(g, k)

    if value:
        send_to_char(g, ch, "You are awarded for outstanding performance.\r\n")
        act(g, "$n has been awarded for being a good citizen.", True, ch, None, None, act_target(act_to.room))
        if char_get_level(ch) < 3:
            gain_exp(g, ch, value)
        else:
            char_set_gold(ch, char_get_gold(ch) + value)
    return True


# ********************************************************************
# *  General special procedures for mobiles                          *
# ********************************************************************


def num_players_in_room(g: GameWorld, room: room_vnum | None) -> int:
    num_players = 0
    for i in each_desc(g):
        if i.connected != CON_PLAYING:
            continue
        if i.character is None:
            continue
        if room_of(g, char_get_in_room(i.character)) is None:
            continue
        if char_get_in_room(i.character) != room:
            continue
        if char_get_admlevel(i.character) >= ADMLVL_IMMORT and char_prf_flagged(g, i.character, pref_flag.nohassle):
            continue  # Ignore Imms
        num_players += 1
    return num_players


def check_mob_in_room(g: GameWorld, mob: mob_vnum, room: room_vnum | None) -> bool:
    found = False
    for i in each_char(g):
        if char_get_mob_vnum(g, i) == mob and char_get_in_room(i) == room:
            found = True
    return found


def _pet_price(pet: char_data) -> int:
    return char_get_level(pet) * 300


def pet_shops(g: GameWorld, ch: char_data, me: object, cmd: int, argument: str) -> bool:
    # The pets wait in the room after this one.
    here = char_get_in_room(ch)
    following = g.rooms.after(here if here is not None else room_vnum(-1))  # nowhere, as -1: before every room
    pet_room = following.number if following is not None else None

    if _cmd_is(g, cmd, "list"):
        send_to_char(g, ch, "Available pets are:\r\n")
        for tch in room_people(g, pet_room):
            # No, you can't have the Implementor as a pet if he's in there.
            if not char_is_npc(tch):
                continue
            send_to_char(g, ch, "{:>8d} - {}\r\n", _pet_price(tch), char_get_name(tch))
        return True
    if _cmd_is(g, cmd, "buy"):
        which, rest = take_arg(argument)
        pet_name, rest = take_arg(rest)

        pet = get_char_room(g, search_target(which), pet_room)
        if pet is None or not char_is_npc(pet):
            send_to_char(g, ch, "There is no such pet!\r\n")
            return True
        if char_get_gold(ch) < _pet_price(pet):
            send_to_char(g, ch, "You don't have enough zenni!\r\n")
            return True
        char_set_gold(ch, char_get_gold(ch) - _pet_price(pet))

        nr = char_get_nr(pet)
        pet = nn(read_mobile(g, nr if nr is not None else mob_vnum(-1)))  # none reads no mob, as -1 did
        char_set_exp(pet, 0)
        char_aff_set(pet, aff_flag.charm, True)

        if pet_name:
            char_set_alias(pet, str_format("{} {}", char_get_alias(pet), pet_name))
            char_set_ddesc(pet, str_format("{}A small sign on a chain around the neck says 'My name is {}'\r\n",
                                           char_get_ddesc(pet), pet_name))  # fmt: skip
        char_to_room(g, pet, char_get_in_room(ch))
        add_follower(g, pet, ch)
        char_set_master_id(pet, char_get_idnum(ch))

        # Be certain that pets can't get/carry/use/wield/wear items
        char_set_carry_weight(pet, 1000)
        char_set_carry_items(pet, 100)

        send_to_char(g, ch, "May you enjoy your pet.\r\n")
        act(g, "$n buys $N as a pet.", False, ch, None, pet, act_target(act_to.room))
        return True

    # All commands except list and buy
    return False


def _plural(n: int) -> str:
    return "s" if n > 1 else ""


def _scouter_news(g: GameWorld, ch: char_data, text: str) -> None:
    """text to everyone else playing who wears a scouter."""
    for d in each_desc(g):
        if d.connected != CON_PLAYING or char_is_npc(nn(d.character)):
            continue
        if d.character is ch:
            continue
        if char_get_equipment(nn(d.character), WEAR_EYE) is not None:
            send_to_char(g, nn(d.character), text)


def auction(g: GameWorld, ch: char_data, me: object, cmd: int, argument: str) -> bool:
    found = False
    auct_room = room_vnum(80)  # Gross.

    if _cmd_is(g, cmd, "cancel"):
        for obj in room_contents(g, auct_room):
            if obj_get_aucter(obj) != char_get_id(ch):
                continue
            found = True

            if obj_get_curBidder(obj) != -1 and obj_get_aucTime(obj) + 518400 > game_now(g):
                send_to_char(g, ch, "Unable to cancel. Someone has already bid on it and their bid license hasn't expired.\r\n")  # fmt: skip
                remain = (obj_get_aucTime(obj) + 518400) - game_now(g)
                day = int32(cdiv(cmod(remain, 604800), 86400))
                hour = int32(cdiv(cmod(remain, 86400), 3600))
                minu = int32(cdiv(cmod(remain, 3600), 60))
                send_to_char(g, ch, "Time Till License Expiration: {:d} day{}, {:d} hour{}, {:d} minute{}.\r\n", day,
                             _plural(day), hour, _plural(hour), minu, _plural(minu))  # fmt: skip
                continue

            send_to_char(g, ch, "@wYou cancel the auction of {}@w and it is returned to you.@n\r\n",
                         obj_get_short_description(obj))  # fmt: skip
            _scouter_news(g, ch, str_format("@RScouter Auction News@D: @GThe auction of @w{}@G has been canceled.\r\n",
                                            obj_get_short_description(obj)))  # fmt: skip
            obj_from_room(g, obj)
            obj_to_char(g, obj, ch)
            auc_save(g)

        if not found:
            send_to_char(g, ch, "There are no items being auctioned by you.\r\n")
        return True

    if _cmd_is(g, cmd, "pickup"):
        founded = False
        for obj in room_contents(g, auct_room):
            if obj_get_curBidder(obj) != char_get_id(ch):
                continue
            found = True

            if obj_get_aucter(obj) <= 0:
                continue
            if obj_get_bid(obj) > char_get_gold(ch):
                send_to_char(g, ch, "Unable to purchase {}, you don't have enough money on hand.\r\n",
                             obj_get_short_description(obj))  # fmt: skip
                continue
            if obj_get_aucTime(obj) + 86400 > game_now(g):
                remain = (obj_get_aucTime(obj) + 86400) - game_now(g)
                hour = int32(cdiv(cmod(remain, 86400), 3600))
                minu = int32(cdiv(cmod(remain, 3600), 60))
                send_to_char(g, ch, "Unable to purchase {}, minimum time to bid is 24 hours. {:d} hour{} and {:d} minute{} remain.\r\n",
                             obj_get_short_description(obj), hour, _plural(hour), minu, _plural(minu))  # fmt: skip
                continue

            char_set_gold(ch, char_get_gold(ch) - obj_get_bid(obj))
            obj_from_room(g, obj)
            obj_to_char(g, obj, ch)
            send_to_char(g, ch, "You pay {} zenni and receive the item.\r\n", add_commas(obj_get_bid(obj)))
            auc_save(g)

            for d in each_desc(g):
                if d.connected != CON_PLAYING or char_is_npc(nn(d.character)):
                    continue
                other = nn(d.character)
                if other is ch:
                    continue
                if char_get_idnum(other) == obj_get_aucter(obj):
                    founded = True
                    char_set_bank_gold(other, char_get_bank_gold(other) + obj_get_bid(obj))
                    if char_get_equipment(other, WEAR_EYE) is not None:
                        send_to_char(g, other, "@RScouter Auction News@D: @GSomeone has purchased your @w{}@G and you had the money put in your bank account.\r\n",
                                     obj_get_short_description(obj))  # fmt: skip
                elif char_get_equipment(other, WEAR_EYE) is not None:
                    send_to_char(g, other, "@RScouter Auction News@D: @GSomeone has purchased the @w{}@G that was on auction.\r\n",
                                 obj_get_short_description(obj))  # fmt: skip

            if not founded:
                vict = char_data()
                clear_char(vict)
                vict.player_specials = player_special_data()
                player_i = load_char(g, obj_get_auctname(obj), vict)
                if player_i <= -1:
                    free_char(g, vict)
                    continue
                char_set_bank_gold(vict, char_get_bank_gold(vict) + obj_get_bid(obj))
                char_set_pfilepos(vict, player_i)
                save_char(g, vict)
                free_char(g, vict)

        if not found:
            send_to_char(g, ch, "There are no items that you have bid on.\r\n")
        return True

    if _cmd_is(g, cmd, "auction"):
        arg, rest = take_arg(argument)
        arg2, rest = take_arg(rest)

        if not arg or not arg2:
            send_to_char(g, ch, "Auction what item and for how much?\r\n")
            return True

        value = parse_int(arg2)

        obj2 = get_obj_in_list_vis(g, ch, search_target(arg), char_get_inventory(ch))
        if obj2 is None:
            send_to_char(g, ch, "You don't have that item to auction.\r\n")
            return True
        if value <= 999:
            send_to_char(g, ch, "Do not auction anything for less than 1,000 zenni.\r\n")
            return True
        if obj_extra_flagged(obj2, extra_flag.broken):
            act(g, "$P is broken and we will not accept it.", False, ch, None, obj2, act_target(act_to.actor))
            return True
        if obj_extra_flagged(obj2, extra_flag.nodonate):
            act(g, "$P is junk and we will not accept it.", False, ch, None, obj2, act_target(act_to.actor))
            return True

        obj_set_bid(obj2, value)
        obj_set_startbid(obj2, 0)
        obj_set_aucter(obj2, 0)
        obj_set_aucTime(obj2, 0)

        obj_set_bid(obj2, value)
        obj_set_startbid(obj2, obj_get_bid(obj2))
        obj_set_aucter(obj2, char_get_id(ch))
        obj_set_auctname(obj2, char_get_name(ch))
        obj_set_aucTime(obj2, game_now(g))
        obj_set_curBidder(obj2, -1)
        obj_from_char(g, obj2)
        obj_to_room(g, obj2, auct_room)
        auc_save(g)
        send_to_char(g, ch, "You place {} on auction for {} zenni.\r\n", obj_get_short_description(obj2),
                     add_commas(obj_get_bid(obj2)))  # fmt: skip
        mud_log(str_format("AUCTION: {} places {} on auction for {}", char_get_name(ch),
                           obj_get_short_description(obj2), add_commas(obj_get_bid(obj2))))  # fmt: skip
        _scouter_news(g, ch, str_format(
            "@RScouter Auction News@D: @GThe item, @w{}@G, has been placed on auction for @Y{}@G zenni.@n\r\n",
            obj_get_short_description(obj2), add_commas(obj_get_bid(obj2))))  # fmt: skip
        return True

    # All commands except list and buy
    return False


# ********************************************************************
# *  Special procedures for objects                                  *
# ********************************************************************


def _last_in_room(g: GameWorld, ch: char_data, vnum: int) -> obj_data | None:
    """The last object of that vnum lying in ch's room."""
    found: obj_data | None = None
    for i in room_contents(g, char_get_in_room(ch)):
        if obj_get_vnum(g, i) == obj_vnum(vnum):
            found = i
    return found


_HTANK_HELP = "@WHealing Tank Commands:\r\nhtank [ enter | exit | check ]@n"


def healtank(g: GameWorld, ch: char_data, me: object, cmd: int, argument: str) -> bool:
    arg, _ = take_arg(argument)
    htank = _last_in_room(g, ch, 65)

    if not _cmd_is(g, cmd, "htank"):
        return False
    if htank is None:
        return False
    if not arg:
        send_to_char(g, ch, _HTANK_HELP)
        return True

    if str_eq_nocase("enter", arg):
        if char_plr_flagged(ch, player_flag.healt):
            send_to_char(g, ch, "You are already inside a healing tank!\r\n")
            return True
        master = char_get_master(g, ch)
        if master is not None and master is not ch:
            send_to_char(g, ch, "You can't enter it while following someone!\r\n")
            return True
        if char_is_android(ch):
            send_to_char(g, ch, "A healing tank will have no effect on you.\r\n")
            return True
        if obj_get_healcharge(htank) <= 0:
            send_to_char(g, ch, "That healing tank needs to recharge, wait a while.\r\n")
            return True
        if obj_extra_flagged(htank, extra_flag.broken):
            send_to_char(g, ch, "It is broken! You will need to fix it yourself or wait for someone else to fix it.\r\n")  # fmt: skip
            return True
        if char_get_sits(g, ch) is not None:
            send_to_char(g, ch, "You are already on something.\r\n")
            return True
        if obj_get_sitting(g, htank) is not None:
            send_to_char(g, ch, "Someone else is already inside that healing tank!\r\n")
            return True
        char_set_charge(ch, 0)
        char_plr_set(ch, player_flag.charge, False)
        char_set_chargeto(ch, 0)
        char_set_barrier(ch, 0)
        act(g, "@wYou step inside the healing tank and put on its breathing mask. A water like solution pours over your body until the tank is full.@n",
            True, ch, None, None, act_target(act_to.actor))  # fmt: skip
        act(g, "@C$n@w steps inside the healing tank and puts on its breathing mask. A water like solution pours over $s body until the tank is full.@n",
            True, ch, None, None, act_target(act_to.room))  # fmt: skip
        char_plr_set(ch, player_flag.healt, True)
        char_set_sits(ch, htank)
        obj_set_sitting(htank, ch)
        return True
    if str_eq_nocase("exit", arg):
        if not char_plr_flagged(ch, player_flag.healt):
            send_to_char(g, ch, "You are not inside a healing tank.\r\n")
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
        char_plr_set(ch, player_flag.healt, False)
        obj_set_sitting(htank, None)
        char_set_sits(ch, None)
        return True
    if str_eq_nocase("check", arg):
        charge = obj_get_healcharge(htank)
        if 0 < charge < 20:
            send_to_char(g, ch, "The healing tank has {:d} bars of energy displayed on its meter.\r\n", charge)
        elif charge <= 0:
            send_to_char(g, ch, "The healing tank has no energy displayed on its meter.\r\n")
        else:
            send_to_char(g, ch, "The healing tank has full energy shown on its meter.\r\n")
        return True
    send_to_char(g, ch, _HTANK_HELP)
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


def augmenter(g: GameWorld, ch: char_data, me: object, cmd: int, argument: str) -> bool:
    """This controls stat augmenter functions."""
    arg, _ = take_arg(argument)

    if not _cmd_is(g, cmd, "augment"):  # They are not using the right command, ignore them.
        return False

    r = ch.real_abils
    if not arg:
        send_to_char(g, ch, "@D                        -----@WBody Augmentations@D-----@n\r\n")
        for label, field in (("@RStrength    ", "str"), ("@BIntelligence", "intel"), ("@CWisdom      ", "wis"),
                             ("@GConstitution", "con"), ("@mAgility     ", "dex"), ("@YSpeed       ", "cha")):  # fmt: skip
            stat = getattr(r, field)
            send_to_char(g, ch, label + "@y: @WCurrently measured at @w{:d}@W, cost to augment @Y{}@W.@n\r\n", stat,
                         add_commas(int32(stat * 1200)))  # fmt: skip
        send_to_char(g, ch, "\r\n")
        return True

    for words, field, capped in _AUGMENTS:
        if not (str_eq_nocase(words[0], arg) or str_eq_nocase(words[1], arg)):
            continue
        stat = getattr(r, field)
        cost = int32(stat * 1200)
        if stat >= 100:
            send_to_char(g, ch, capped)
        elif char_get_gold(ch) < cost:
            send_to_char(g, ch, "You can not afford the price!\r\n")
        else:  # They can augment it!
            act(g, "@WThe machine's arm moves out and quickly augments your body with microscopic attachments.@n",
                True, ch, None, None, act_target(act_to.actor))  # fmt: skip
            act(g, "@WThe Augmenter 9001 moves its arm over to @C$n@W and quickly operates on $s body.@n", True, ch,
                None, None, act_target(act_to.room))  # fmt: skip
            setattr(r, field, getattr(r, field) + 1)
            char_set_gold(ch, char_get_gold(ch) - cost)
            save_char(g, ch)
        return True
    send_to_char(g, ch, "Syntax: augment [str | con | int | wis | agi | spe]\r\n")
    return True


_GRAVITY_HELP = ("@WGravity Commands:@n\r\n",
                 "@Wgravity [ 0 | N | 10 | 20 | 30 | 40 | 50 | 100 | 200 ]\r\n          [  300 | 400 | 500 | 1,000 | 5,000 | 10,000  ]@n\r\n")  # fmt: skip

# the settings past ten times, and how each is said
_GRAVITIES = ((20, "twenty"), (30, "thirty"), (40, "fourty"), (50, "fifty"), (100, "one hundred"),
              (200, "two hundred"), (300, "three hundred"), (400, "four hundred"), (500, "five hundred"),
              (1000, "one thousand"), (5000, "five thousand"), (10000, "ten thousand"))  # fmt: skip

_GRAVITY_HUM = "It hums for a moment\r\nbefore you feel the pressure on your body change.\r\n"
_GRAVITY_ROOM = "@W$n@w pushes some buttons on the gravity generator, and you feel a change in pressure on your body.@n"


def _gravity_set(g: GameWorld, ch: char_data, obj: obj_data, how: str, gravity: int, weight: int, aura: bool) -> None:
    send_to_char(g, ch, "You punch in " + how + " gravity on the generator. " + _GRAVITY_HUM)
    act(g, _GRAVITY_ROOM, True, ch, None, None, act_target(act_to.room))
    room = char_get_in_room(ch)
    if aura and room_flagged(g, room, room_flag.aura):
        room_set_flag(g, room, room_flag.aura, False)
        send_to_room(g, room, "The increased gravity forces the aura to disappear.\r\n")
    room_set_gravity(g, room, gravity)
    obj_set_weight(obj, weight)


def gravity(g: GameWorld, ch: char_data, me: object, cmd: int, argument: str) -> bool:
    """This controls gravity generator functions."""
    arg, _ = take_arg(argument)
    found = _last_in_room(g, ch, 11)
    if not (_cmd_is(g, cmd, "gravity") or _cmd_is(g, cmd, "generator")):
        return False
    if not arg:
        for line in _GRAVITY_HELP:
            send_to_char(g, ch, line)
        return True
    obj = nn(found)
    if obj_extra_flagged(obj, extra_flag.broken):
        send_to_char(g, ch, "It's broken!\r\n")
        return True

    room = char_get_in_room(ch)
    heavy_world = room_flagged(g, room, room_flag.vegeta) or room_flagged(g, room, room_flag.gravityx10)
    if str_eq_nocase("N", arg) or str_eq_nocase("n", arg) or str_eq_nocase("0", arg):
        if obj_get_weight(obj) == 0:
            send_to_char(g, ch, "The gravity generator is already set to that.\r\n")
            return True
        _gravity_set(g, ch, obj, "normal", 10 if heavy_world else 0, 0, False)
        return True
    if str_eq_nocase("10", arg):
        if obj_get_weight(obj) == 10:
            send_to_char(g, ch, "The gravity generator is already set to that.\r\n")
            return True
        if room_get_gravity(g, room) == 10 and heavy_world:
            send_to_char(g, ch, "The gravity around you is already at that.\r\n")
            return True
        if heavy_world:
            _gravity_set(g, ch, obj, "normal", 10, 0, True)
        else:
            _gravity_set(g, ch, obj, "ten times", 10, 10, False)
        return True
    for setting, said in _GRAVITIES:
        if str_eq_nocase(str(setting), arg):
            if obj_get_weight(obj) == setting:
                send_to_char(g, ch, "The gravity generator is already set to that.\r\n")
                return True
            _gravity_set(g, ch, obj, said + " times", setting, setting, True)
            return True
    send_to_char(g, ch, "That is not a proper command for this device.\r\n")
    for line in _GRAVITY_HELP:
        send_to_char(g, ch, line)
    return True


def bank(g: GameWorld, ch: char_data, me: object, cmd: int, argument: str) -> bool:
    num = 0
    obj = _last_in_room(g, ch, 3034)  # an ATM here, if any: this also runs for a carried cashcard
    broken = obj is not None and obj_extra_flagged(obj, extra_flag.broken)

    if _cmd_is(g, cmd, "balance"):
        if broken:
            send_to_char(g, ch, "The ATM is broken!\r\n")
            return True
        if char_get_bank_gold(ch) > 0:
            send_to_char(g, ch, "Your current balance is {:d} zenni.\r\n", char_get_bank_gold(ch))
        else:
            send_to_char(g, ch, "You currently have no money deposited.\r\n")
        return True

    if _cmd_is(g, cmd, "wire"):
        arg, rest = take_arg(argument)
        arg2, rest = take_arg(rest)
        if broken:
            send_to_char(g, ch, "The ATM is broken!\r\n")
            return True
        amount = parse_int(arg)
        if amount <= 0:
            send_to_char(g, ch, "How much do you want to transfer?\r\n")
            return True
        fee = int32(amount + cdiv(amount, 100))
        if char_get_bank_gold(ch) < fee:
            send_to_char(g, ch, "You don't have that much zenni in the bank (plus 1{} charge)!\r\n", "%")
            return True
        if not arg2:
            send_to_char(g, ch, "You want to transfer it to who?!\r\n")
            return True
        vict = get_player_vis(g, ch, search_target(arg2), find_flag.char_world)
        if vict is None:
            vict = char_data()
            clear_char(vict)
            vict.player_specials = player_special_data()
            name = rIntro(ch, arg2)
            player_i = load_char(g, name, vict)
            if player_i <= -1:
                free_char(g, vict)
                send_to_char(g, ch, "That person doesn't exist.\r\n")
                return True
            d = nn(char_get_desc(ch))
            if not d.acct.user:
                send_to_char(g, ch, "There is an error. Report to Iovan.")
                return True
            if any(str_eq_nocase(char_get_name(vict), slot) for slot in d.acct.slots):
                send_to_char(g, ch, "You can not transfer money to your own offline characters...")
                free_char(g, vict)
                return True
            char_set_bank_gold(vict, char_get_bank_gold(vict) + amount)
            char_set_bank_gold(ch, char_get_bank_gold(ch) - fee)
            char_set_pfilepos(vict, player_i)
            mudlog(g, LOG_NRM, max(ADMLVL_IMPL, char_get_invis_level(g, ch)), True,
                   "EXCHANGE: {} gave {} zenni to user {}", char_get_name(ch), add_commas(amount),
                   char_get_name(vict))  # fmt: skip
            save_char(g, vict)
            free_char(g, vict)
        else:
            char_set_bank_gold(vict, char_get_bank_gold(vict) + amount)
            char_set_bank_gold(ch, char_get_bank_gold(ch) - fee)
            send_to_char(g, vict, "@WYou have just had @Y{}@W zenni wired into your bank account.@n\r\n",
                         add_commas(amount))  # fmt: skip
        send_to_char(g, ch, "You transfer {} zenni to them.\r\n", add_commas(amount))
        act(g, "$n makes a bank transaction.", True, ch, None, None, act_target(act_to.room))
        return True

    if _cmd_is(g, cmd, "deposit"):
        if broken:
            send_to_char(g, ch, "The ATM is broken!\r\n")
            return True
        amount = parse_int(argument)
        if amount <= 0:
            send_to_char(g, ch, "How much do you want to deposit?\r\n")
            return True
        if char_get_gold(ch) < amount:
            send_to_char(g, ch, "You don't have that much zenni!\r\n")
            return True
        char_set_gold(ch, char_get_gold(ch) - amount)
        char_set_bank_gold(ch, char_get_bank_gold(ch) + amount)
        send_to_char(g, ch, "You deposit {:d} zenni.\r\n", amount)
        act(g, "$n makes a bank transaction.", True, ch, None, None, act_target(act_to.room))
        return True

    if _cmd_is(g, cmd, "withdraw"):
        if broken:
            send_to_char(g, ch, "The ATM is broken!\r\n")
            return True
        amount = parse_int(argument)
        if amount <= 0:
            send_to_char(g, ch, "How much do you want to withdraw?\r\n")
            return True
        if char_get_bank_gold(ch) < amount:
            send_to_char(g, ch, "You don't have that much zenni!\r\n")
            return True
        if char_get_bank_gold(ch) - int32(amount + (1 + cdiv(amount, 100))) < 0:
            amount = int32(amount + cdiv(amount, 100)) if amount >= 100 else amount + 1
            send_to_char(g, ch, "You need at least {} in the bank with the 1 percent withdraw fee.\r\n",
                         add_commas(amount))  # fmt: skip
            return True
        if char_get_gold(ch) + amount > char_gold_carry(ch):
            send_to_char(g, ch, "You can only carry {} zenni, you left the rest.\r\n", add_commas(char_gold_carry(ch)))
            diff = int32((char_get_gold(ch) + amount) - char_gold_carry(ch))
            char_set_gold(ch, char_gold_carry(ch))
            amount -= diff
            if amount >= 100:
                num = cdiv(amount, 100)
                char_set_bank_gold(ch, char_get_bank_gold(ch) - (amount + num))
            else:
                char_set_bank_gold(ch, char_get_bank_gold(ch) - (amount + 1))
            send_to_char(g, ch, "You withdraw {} zenni,  and pay {} in withdraw fees.\r\n.\r\n", add_commas(amount),
                         add_commas(num))  # fmt: skip
            act(g, "$n makes a bank transaction.", True, ch, None, None, act_target(act_to.room))
            return True
        char_set_gold(ch, char_get_gold(ch) + amount)
        if amount >= 100:
            num = cdiv(amount, 100)
            char_set_bank_gold(ch, char_get_bank_gold(ch) - (amount + num))
        else:
            char_set_bank_gold(ch, char_get_bank_gold(ch) - (amount + 1))
        send_to_char(g, ch, "You withdraw {} zenni, and pay {} in withdraw fees.\r\n", add_commas(amount),
                     add_commas(num))  # fmt: skip
        act(g, "$n makes a bank transaction.", True, ch, None, None, act_target(act_to.room))
        return True
    return False


def postmaster(g: GameWorld, ch: char_data, me: object, cmd: int, argument: str) -> bool:
    """(mail.cpp) The postmaster: mail, check, receive (dbat.db.mail does them)."""
    from dbat.db.mail import postmaster as _postmaster

    return _postmaster(g, ch, me, cmd, argument)


def shop_keeper(g: GameWorld, ch: char_data, me: object, cmd: int, argument: str) -> bool:
    """(shop.cpp) A shopkeeper's commands: buying, selling, valuing, listing, appraising, and stealing (systems.shop
    does them)."""
    from dbat.entities.character_utils import char_is_awake
    from dbat.structs import char_data as _char_data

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
    if not char_is_awake(keeper):
        return False
    from dbat.systems.shop import shop_command  # shop assigns this as the keepers' procedure

    return shop_command(g, ch, keeper, shop, cmd, argument)


def guild(g: GameWorld, ch: char_data, me: object, cmd: int, argument: str) -> bool:
    """(guild.cpp) A guildmaster's commands: practice, gain, forget, study, grand (systems.guild does them)."""
    from dbat.entities.character_utils import char_is_awake
    from dbat.structs import char_data as _char_data

    keeper = me
    assert isinstance(keeper, _char_data)
    guild_nr = next((gd for gd in g.guilds.all() if gd.gm == keeper.nr), None)
    if guild_nr is None:
        return False
    if guild_nr.func is not None and guild_nr.func(g, ch, me, cmd, argument):  # type: ignore[operator]
        return True  # the mob's own special
    # Is the GM able to train?
    if not char_is_awake(keeper):
        return False
    from dbat.systems.guild import guild_command  # guild assigns this as the masters' procedure

    return guild_command(g, ch, keeper, guild_nr, cmd, argument)


def npc_steal(g: GameWorld, ch: char_data, victim: char_data) -> None:
    if char_is_npc(victim):
        return
    if char_is_npc(ch):
        return
    if char_adm_flagged(victim, admin_flag.nosteal):
        return
    if not char_can_see(g, ch, victim):
        return

    if char_is_awake(victim) and rand_number(g, 0, char_get_level(ch)) == 0:
        act(g, "You discover that $n has $s hands in your wallet.", False, ch, None, victim, act_target(act_to.vict))
        act(g, "$n tries to steal zenni from $N.", True, ch, None, victim, act_target(act_to.notvict))
    else:
        # Steal some gold coins
        gold = int32(cdiv(int32(char_get_gold(victim) * rand_number(g, 1, 10)), 100))
        if gold > 0:
            char_set_gold(ch, char_get_gold(ch) + gold)
            char_set_gold(victim, char_get_gold(victim) - gold)

"""Logging in and entering the game, as libs/dbat/src/net/nanny.cpp: the account and character menus a session goes
through before it plays (each registered as its state's menu, net/menus.py), and entering the game. (Character
creation's menus are chargen's.)"""

from __future__ import annotations

from enum import Enum, auto

from dbat.commands.informative.look import look_at_room
from dbat.consts import (
    EXDSCR_LENGTH,
    MAX_ACCOUNT_SLOTS,
    MAX_INPUT_LENGTH,
    MAX_NAME_LENGTH,
    MAX_PWD_LENGTH,
    AdminLevel,
    AffFlag,
    Ban,
    Condition,
    ConnectionState,
    Limb,
    LogLevel,
    Mutation,
    PindexFlag,
    PlayerFlag,
    PrefFlag,
    StringAdd,
    WearSlot,
    act_to,
    selfdelete_fastwipe,
)
from dbat.dg.registry import register_character
from dbat.dg.scripts import delete_saved
from dbat.entities import Character
from dbat.entities.characters import clear_char, desc_is_playing
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.relocate import char_to_room
from dbat.net.menus import find_menu, menu
from dbat.net.messages import act, act_target
from dbat.olc.improved_edit import send_editor_help
from dbat.races import Race
from dbat.skills import Skill
from dbat.storage.players import (
    account_exists,
    create_customs,
    create_intros,
    create_senses,
    delete_aliases,
    intro_known,
    load_player,
    locked_out,
    read_aliases,
    read_customs,
    read_variables,
    save_player,
    sensed,
)
from dbat.storage.rent import delete_backup, delete_rent_file, load_rent
from dbat.structs import ChargenDraft, GameWorld, player_special_data
from dbat.systems.bans import Valid_Name, isbanned
from dbat.systems.boards import board_login_notices
from dbat.systems.broadcast import send_to_scouter, send_to_sense
from dbat.systems.class_ import do_start
from dbat.systems.mail import has_mail
from dbat.systems.player_index import remove_player
from dbat.systems.races import race_rpp_refund, racial_body_parts
from dbat.systems.weather import oozaru_revert, oozaru_transform, star_phase
from dbat.util.args import is_fill_word, is_reserved_word, skip_spaces
from dbat.util.asserts import nn
from dbat.util.cscan import c_atol
from dbat.util.formatting import str_format
from dbat.util.log import mud_log, mudlog
from dbat.util.rng import rand_number
from dbat.util.stringutils import CAP, add_commas, search_replace, str_eq_nocase
from dbat.vnum import room_vnum
lazy from dbat.commands.wizard.world import CmdReturn
lazy from dbat.dg import events
lazy from dbat.net.session import GameSession
lazy from dbat.olc.context_help import context_help
lazy from dbat.olc.editor import Editor
lazy from dbat.olc.text_editor import TextEditor, TextSlot

__all__ = ["enter_player_game", "parse_line", "show_account_menu"]


def start_room(ch: Character) -> room_vnum:
    g = ch.world
    load_room = ch.load_room
    rooms = g.config_info.room_nums
    # If char was saved with NOWHERE, or the room is gone...
    if g.room(load_room) is None:
        load_room = rooms.immort_start_room if ch.admlevel else rooms.mortal_start_room
    if has_flag(ch, PlayerFlag.FROZEN):
        load_room = rooms.frozen_start_room
    if g.room(load_room) is None:  # a builder deleted the start room
        load_room = room_vnum(0)  # The Void
    assert load_room is not None
    return load_room


def place_player(d: GameSession) -> int:
    g = d.world
    ch = d.character
    assert ch is not None
    # We have to place the character in a room before equipping them or equip_char() will gripe about the person in
    # NOWHERE.
    load_room = start_room(ch)
    # registered first, as rooms and inventories list their members by id
    ch.id = ch.idnum
    register_character(ch)
    char_to_room(ch, load_room)
    load_result = load_rent(ch)
    assert ch.player_specials is not None
    ch.player_specials.host = d.host
    read_variables(ch)
    for check in g.each_character():
        if (
            check.master is None
            and check.is_npc()
            and check.master_id == ch.idnum
            and has_flag(check, AffFlag.CHARM)
            and not check.would_follow_in_circle(ch)
        ):
            check.follow(ch)
    save_player(ch)
    return load_result


_REGROWN = (
    (PlayerFlag.RARM, Limb.RIGHT_ARM),
    (PlayerFlag.LARM, Limb.LEFT_ARM),
    (PlayerFlag.LLEG, Limb.LEFT_LEG),
    (PlayerFlag.RLEG, Limb.RIGHT_LEG),
)


def reset_session_state(ch: Character) -> None:
    """What doesn't last from one session to the next: healed limbs, combat and transient states."""
    for flag, limb in _REGROWN:
        if has_flag(ch, flag):
            ch.set_limb(limb, 100)
            set_flag(ch, flag, False)
    ch.combine = None
    ch.sleeptime = 8
    ch.foodr = 2
    ch.altitude = 1 if has_flag(ch, AffFlag.FLYING) else 0
    for aff in (AffFlag.POSITION, AffFlag.SANCTUARY, AffFlag.ZANZOKEN):
        if has_flag(ch, aff):
            set_flag(ch, aff, False)
    if has_flag(ch, PlayerFlag.KNOCKED):
        set_flag(ch, PlayerFlag.KNOCKED, False)
    if ch.race is Race.ANDROID and not has_flag(ch, AffFlag.INFRAVISION):
        set_flag(ch, AffFlag.INFRAVISION, True)
    ch.absorbing = None
    ch.absorbby = None
    ch.sits = None
    ch.blocked = None
    ch.blocks = None
    ch.overf = False
    ch.spam = 0
    ch.rage_meter = 0
    if not ch.affected and has_flag(ch, AffFlag.HEALGLOW):
        set_flag(ch, AffFlag.HEALGLOW, False)
    ch.speedboost = int(ch.situational_speed() * 0.5) if has_flag(ch, AffFlag.HAYASA) else 0
    if ch.trp < ch.rp:
        ch.trp = ch.rp
    if ch.race is Race.NAMEK and ch.condition(Condition.HUNGER) >= 0:
        ch.set_condition(Condition.HUNGER, -1)
    if has_flag(ch, PlayerFlag.HEALT):
        set_flag(ch, PlayerFlag.HEALT, False)


def apply_race(ch: Character) -> None:
    """What the race brings with it: the moon's and the stars' forms, and the skills it starts with."""
    g = ch.world
    if ch.moon_ok():
        oozaru_transform(ch)
    else:
        oozaru_revert(ch)
    if ch.race is Race.HOSHIJIN:
        day = g.time_info.day
        star_phase(g, ch, 1 if day <= 14 else 2 if day <= 21 else 0)

    if ch.race is Race.ICER and not ch.skill(Skill.TAILWHIP):
        ch.set_skill_base(Skill.TAILWHIP, rand_number(g, 20, 30))
    elif ch.race is not Race.ICER and ch.skill(Skill.TAILWHIP):
        ch.set_skill_base(Skill.TAILWHIP, 0)
    if ch.has_mutation(Mutation.INNATE_TELEPATHY) and not ch.skill(Skill.TELEPATHY):
        ch.set_skill_base(Skill.TELEPATHY, 50)
    if ch.has_genome(Race.KAI) and not ch.skill(Skill.TELEPATHY) and not ch.skill(Skill.FOCUS):
        ch.set_skill_base(Skill.TELEPATHY, 30)
        ch.set_skill_base(Skill.FOCUS, 30)


def enter_player_game(d: GameSession) -> int:
    """d's character into the game: placed, their objects and variables loaded; load_rent()'s result."""
    ch = d.character
    assert ch is not None
    ch.reset()
    read_aliases(ch)
    racial_body_parts(ch)
    if has_flag(ch, PlayerFlag.INVSTART):
        ch.invis_level = ch.total_level()

    load_result = place_player(d)
    if not d.account.customfile:
        create_customs(d)
        d.account.save()
    reset_session_state(ch)

    if intro_known(ch, ch) == 2:
        create_intros(ch)
    if sensed(ch, ch) == 2:
        create_senses(ch)
    if ch.admlevel >= AdminLevel.IMMORTAL:
        d.account.level = 1
    ch.rp = d.account.rpp
    ch.rbank = d.account.rbank

    apply_race(ch)
    ch.combo = None
    return load_result


MAX_EMAIL_LENGTH = 64  # as typed; stored with each @ as <AT>, read back into 100 bytes


def _first_char(s: str) -> str:
    """The C++'s first_char(): s's first character, or "\\0" for nothing."""
    return s[:1] or "\0"


def _update_player_count(g: GameWorld) -> int:
    """Recounts the players online (above level 3) and updates the all-time record. Returns the record as it stood
    before the count raised it."""
    count = 0
    oldcount = g.HIGHPCOUNT
    for kd in g.each_connection():
        if kd.character is None:
            continue
        if not kd.character.is_npc() and kd.character.total_level() > 3:
            count += 1
        if count > g.PCOUNT:
            g.PCOUNT = count
        if g.PCOUNT >= g.HIGHPCOUNT:
            oldcount = g.HIGHPCOUNT
            g.HIGHPCOUNT = g.PCOUNT
            g.PCOUNTDATE = g.now()
    return oldcount


def _pay_player_count_rewards(g: GameWorld, oldcount: int) -> None:
    """RPP rewards for a player count near, at, or above the record."""
    if g.HIGHPCOUNT - 4 <= g.PCOUNT < g.HIGHPCOUNT:
        _payout(g, 0)
    if g.PCOUNT == g.HIGHPCOUNT:
        _payout(g, 1)
    if oldcount < g.PCOUNT:
        _payout(g, 2)


def _parse_name(typed: str) -> str | None:
    """The name typed, leading spaces passed over, if it's one or more letters and nothing else."""
    typed = typed.lstrip(" \t\n\v\f\r")
    if not typed or not all(("a" <= c <= "z") or ("A" <= c <= "Z") for c in typed):
        return None
    return typed


# ---- Notices at login -------------------------------------------------


def _pay_login_interest(ch: Character, reconnecting: bool) -> None:
    """Interest owed since the last payout, for one to three days. Reconnecting pays the bank's own rate; entering from
    the menu pays 2% (at most 7,500 a day), and says so even when that's nothing. (quirk: two rates)"""
    g = ch.world
    if g.LASTINTEREST == 0 or ch.lastint >= g.LASTINTEREST:
        return
    diff = g.LASTINTEREST - ch.lastint
    days = max(1, min(3, diff // 86400))
    ch.lastint = g.LASTINTEREST
    if reconnecting:
        per_day = ch.bank_interest()
        if not per_day:
            return
    else:
        if ch.bank_gold <= 0:
            return
        per_day = min(7500, ch.bank_gold // 100 * 2)
    total = per_day * days
    ch.bank_gold = ch.bank_gold + total
    ch.send(
        "Interest happened while you were away, {:d} times.\r\n@cBank Interest@D: @Y{}@n\r\n", days, add_commas(total)
    )


def _login_notices(d: GameSession, reconnecting: bool) -> None:
    """Mail, the boards, the news and interest."""
    g = d.world
    ch = nn(d.character)
    if has_mail(g, ch.idnum):
        if reconnecting:
            d.send("You have mail waiting.\r\n")
        else:
            ch.send("\r\nYou have mail waiting.\r\n")
    board_login_notices(ch)
    if ch.lastpl < g.NEWSUPDATE:
        ch.send(
            "\r\n@GThe NEWS file has been updated, type 'news {:d}' to see the latest entry or 'news list' to see"
            " available entries.@n\r\n",
            g.LASTNEWS,
        )
    _pay_login_interest(ch, reconnecting)


# ---- Logging in to a character already in the game -------------------


class _Takeover(Enum):
    """How a session takes over a body already in the game."""

    NONE = auto()
    RECONNECT = auto()  # one left with no connection
    USURP = auto()  # one another connection is playing
    UNSWITCH = auto()  # an immortal's own body, which another connection had switched away from


def _close_other_connections(d: GameSession) -> tuple[Character | None, _Takeover]:
    """Disconnects every other connection controlling the character d logs in as, and returns the body d should take,
    if any (an immortal's that was switched away from, or one in use), and how."""
    g = d.world
    target: Character | None = None
    how = _Takeover.NONE
    id_ = nn(d.character).idnum
    for k in g.each_connection():
        if k is d:
            continue
        if k.original is not None and k.original.idnum == id_:
            # Original descriptor was switched, booting it and restoring normal body control.
            d.send("\r\nMultiple login detected -- disconnecting.\r\n")
            k.state = ConnectionState.CLOSE
            if target is None:
                target = k.original
                how = _Takeover.UNSWITCH
            if k.character is not None:
                k.character.desc = None
            k.character = None
            k.original = None
        elif k.character is not None and k.character.idnum == id_ and k.original is not None:
            # Character taking over their own body, while an immortal was switched to it.
            CmdReturn.run(k.character)
        elif k.character is not None and k.character.idnum == id_:
            # Character taking over their own body.
            if target is None and k.state == ConnectionState.PLAYING:
                k.send("\r\nThis body has been usurped!\r\n")
                if k.snoop_by is not None:
                    k.snoop_by.snooping = d
                    d.snoop_by = k.snoop_by
                    k.snoop_by = None
                target = k.character
                how = _Takeover.USURP
            k.character.desc = None
            k.character = None
            k.original = None
            k.send("\r\nMultiple login detected -- disconnecting.\r\n")
            k.state = ConnectionState.CLOSE
    return target, how


def _sweep_linkless_bodies(
    g: GameWorld, id_: int, target: Character | None, how: _Takeover
) -> tuple[Character | None, _Takeover]:
    """Of the character's bodies left with no connection, keeps the first as the target if there's none yet, and
    extracts the rest (theoretically there are none)."""
    for ch in g.each_character():
        if ch.is_npc() or ch.idnum != id_ or ch.desc is not None or ch is target:
            continue
        if target is None:
            target = ch
            how = _Takeover.RECONNECT
            continue
        # we've found a duplicate - blow him away, dumping his eq in limbo.
        if ch.in_room is not None:
            ch.leave()
        char_to_room(ch, room_vnum(1))
        ch.extract()
    return target, how


def _reconnected(d: GameSession) -> None:
    g = d.world
    ch = nn(d.character)
    d.send("Reconnecting.\r\n")
    _pay_player_count_rewards(g, _update_player_count(g))
    ch.time.logon = g.now()
    act("$n has reconnected.", True, ch, None, None, act_target(act_to.room))
    mudlog(
        g,
        LogLevel.NORMAL,
        max(AdminLevel.MORTAL, ch.invis_level),
        True,
        "{} [{}] has reconnected.",
        ch.display_name(),
        d.host,
    )
    ch.rp = d.account.rpp
    _login_notices(d, True)


def _usurped(d: GameSession) -> None:
    g = d.world
    ch = nn(d.character)
    d.send("You take over your own body, already in use!\r\n")
    act(
        "$n suddenly keels over in pain, surrounded by a white aura...\r\n"
        "$n's body has been taken over by a new spirit!",
        True,
        ch,
        None,
        None,
        act_target(act_to.room),
    )
    ch.rp = d.account.rpp
    mudlog(
        g,
        LogLevel.NORMAL,
        max(AdminLevel.IMMORTAL, ch.invis_level),
        True,
        "{} has re-logged in ... disconnecting old socket.",
        ch.display_name(),
    )


def _unswitched(d: GameSession) -> None:
    g = d.world
    ch = nn(d.character)
    d.send("Reconnecting to unswitched char.")
    mudlog(
        g,
        LogLevel.NORMAL,
        max(AdminLevel.IMMORTAL, ch.invis_level),
        True,
        "{} [{}] has reconnected.",
        ch.display_name(),
        d.host,
    )


def _perform_dupe_check(d: GameSession) -> bool:
    """Disconnects anyone else in the character d has logged in as. If its body is in the game, d takes it over and is
    playing: True. Otherwise False, and logging in goes on."""
    g = d.world
    target, how = _close_other_connections(d)
    target, how = _sweep_linkless_bodies(g, nn(d.character).idnum, target, how)
    if target is None:
        return False
    nn(d.character).free()  # get rid of the old char
    d.character = target
    target.desc = d
    d.original = None
    target.timer = 0
    set_flag(target, PlayerFlag.MAILING, False)
    set_flag(target, PlayerFlag.WRITING, False)
    set_flag(target, AffFlag.GROUP, False)
    d.state = ConnectionState.PLAYING
    if how is _Takeover.RECONNECT:
        _reconnected(d)
    elif how is _Takeover.USURP:
        _usurped(d)
    elif how is _Takeover.UNSWITCH:
        _unswitched(d)
    return True


def _room_or_void(g: GameWorld, vnum: room_vnum | None) -> room_vnum:
    return nn(vnum) if g.room(vnum) is not None else room_vnum(0)


_PAYOUT_WHY = (
    "@D[@G+ 1 RPP@D] @cA total logon count within 4 of the highest has been achieved.@n\r\n",
    "@D[@G+ 2 RPP@D] @cThe total logon count has tied with the highest ever.@n\r\n",
    "@D[@G+ 3 RPP@D] @cA new logon count record has been achieved!@n\r\n",
)


def _payout(g: GameWorld, num: int) -> None:
    """RPP for everyone playing (not staff) not yet paid for this payout: 1 for a player count within 4 of the record,
    2 for tying it, 3 for a new one. A payout lasts a day, unless a better one comes."""
    if g.LASTPAYOUT == 0 or num > g.LASTPAYTYPE or g.now() >= g.LASTPAYOUT:
        g.LASTPAYOUT = g.now() + 86400
        g.LASTPAYTYPE = num
    rpp = min(num, 2) + 1
    for k in g.each_connection():
        ch = k.character
        if desc_is_playing(k) and ch is not None and ch.admlevel < AdminLevel.IMMORTAL and ch.rewtime < g.LASTPAYOUT:
            k.account.rpp += rpp
            ch.rp = k.account.rpp
            ch.trp = ch.trp + rpp
            k.account.save()
            ch.send(_PAYOUT_WHY[rpp - 1])
            ch.rewtime = g.LASTPAYOUT


def _acceptable_name(g: GameWorld, typed: str) -> str | None:
    """A character name: letters only, 2 to MAX_NAME_LENGTH of them, allowed, and not a fill or reserved word."""
    name = _parse_name(typed)
    if name is None:
        return None
    ok = (
        2 <= len(name) <= MAX_NAME_LENGTH
        and Valid_Name(g, name)
        and not is_fill_word(name)
        and not is_reserved_word(name)
    )
    return name if ok else ""


def _character_missing(d: GameSession) -> None:
    """The account's slot names a character with no player file: empty it."""
    d.account.empty_slots_named(d.loading)
    d.loading = ""
    d.account.save()
    d.enter(ConnectionState.UMENU)
    d.send("Character missing. Emptying slot.\r\n")


def _new_character(d: GameSession) -> Character:
    g = d.world
    ch = Character(g)
    clear_char(ch)
    ch.player_specials = player_special_data()
    ch.desc = d
    d.character = ch
    return ch


def _start_new_character(d: GameSession, name: str) -> None:
    """A new character in the empty slot chosen: on to creation."""
    g = d.world
    # Check for multiple creations of a character.
    if not Valid_Name(g, name):
        d.send("Invalid name, please try another.\r\nName: ")
        return
    ch = nn(d.character)
    ch.name = CAP(name)
    ch.rp = d.account.rpp
    d.account.slots[d.new_slot - 1] = ch.name
    d.account.save()
    d.chargen = ChargenDraft()
    d.enter(ConnectionState.QRACE)


def _remake_deleted_character(d: GameSession, name: str) -> None:
    """A deleted character's name: its old files go, so the new character doesn't get its equipment, and creation
    starts over."""
    g = d.world
    player_i = g.player_index(name)
    if player_i >= 0:
        remove_player(g, player_i)
    # We get a false positive from the original deleted character.
    nn(d.character).free()
    d.character = None  # Valid_Name looks at every connection's character
    # Check for multiple creations...
    if not Valid_Name(g, name):
        d.send("@YInvalid name@n, please try @Canother.@n\r\nName: ")
        return
    ch = _new_character(d)
    ch.name = CAP(name)
    # no place in the player index: the old one's emptied, and finishing creation makes a new one
    set_flag(ch, PrefFlag.COLOR, True)
    ch.rp = d.account.rpp
    d.chargen = ChargenDraft()
    d.enter(ConnectionState.QRACE)


def _log_in_character(d: GameSession) -> None:
    """An existing character loaded: refused for the site or the wizlock, put into its body if that's in the game, or
    on to the menu."""
    g = d.world
    ch = nn(d.character)
    # undo it just in case they are set
    set_flag(ch, PlayerFlag.WRITING, False)
    set_flag(ch, PlayerFlag.MAILING, False)
    set_flag(ch, PlayerFlag.CRYO, False)
    set_flag(ch, AffFlag.GROUP, False)
    if isbanned(g, d.host) == Ban.SELECT and not has_flag(ch, PlayerFlag.SITEOK):
        d.send("Sorry, this char has not been cleared for login from your site!\r\n")
        mudlog(
            g,
            LogLevel.NORMAL,
            AdminLevel.GOD,
            True,
            "Connection attempt for {} denied from {}",
            ch.display_name(),
            d.host,
        )
        d.state = ConnectionState.CLOSE
        return
    if ch.total_level() < g.circle_restrict < 101:
        d.enter(ConnectionState.UMENU)
        d.send("The game is temporarily restricted to at least {:d} level.\r\n", g.circle_restrict)
        mudlog(
            g,
            LogLevel.NORMAL,
            AdminLevel.GOD,
            True,
            "Request for character load denied for {} [{}] (wizlock)",
            ch.display_name(),
            d.host,
        )
        return
    # check and make sure no other copies of this player are logged in
    if _perform_dupe_check(d):
        return
    d.idle_ticks = 0
    d.send("\r\n{}\r\n{}", g.motd, g.config_info.operation.MENU)
    ch.rp = d.account.rpp
    d.state = ConnectionState.MENU


@menu(ConnectionState.GET_NAME)
def _character_name(d: GameSession, arg: str) -> None:
    """The name of a new character for an empty slot, or (after Return) the character in the slot chosen."""
    g = d.world
    if d.character is not None:
        d.character.free()
        d.character = None
    ch = _new_character(d)
    set_flag(ch, PrefFlag.COLOR, True)
    if d.new_slot > 0:
        if not arg:
            d.send("Enter name: ")
            return
        d.loading = arg
    tmp_name = _acceptable_name(g, d.loading)
    if not tmp_name:
        d.send("Invalid name, please try another.\r\nName: ")
        return
    player_i = load_player(tmp_name, ch)
    if player_i < 0:
        if d.new_slot <= 0:
            _character_missing(d)
        else:  # player unknown -- make new character
            _start_new_character(d, tmp_name)
        return
    if d.new_slot > 0:
        d.enter(ConnectionState.UMENU)
        d.send("That character is already taken.\r\n")
        d.new_slot = 0
        return
    ch.pfilepos = player_i
    if has_flag(ch, PlayerFlag.DELETED):
        _remake_deleted_character(d, tmp_name)
    else:
        _log_in_character(d)


@menu(ConnectionState.CONFIRM_NAME)
def _confirm_name(d: GameSession, arg: str) -> None:
    """Is that the new character's name? (quirk: nothing enters this state, Q7)"""
    g = d.world
    ch = nn(d.character)
    if _first_char(arg).upper() == "Y":
        if isbanned(g, d.host) >= Ban.NEW:
            mudlog(
                g,
                LogLevel.NORMAL,
                AdminLevel.GOD,
                True,
                "Request for new char {} denied from [{}] (siteban)",
                ch.name,
                d.host,
            )
            d.send("Sorry, new characters are not allowed from your site!\r\n")
            d.state = ConnectionState.CLOSE
            return
        if g.circle_restrict:
            d.send("Sorry, new players can't be created at the moment.\r\n")
            mudlog(
                g,
                LogLevel.NORMAL,
                AdminLevel.GOD,
                True,
                "Request for new char {} denied from [{}] (wizlock)",
                ch.name,
                d.host,
            )
            d.state = ConnectionState.CLOSE
            return
        d.idle_ticks = 0
        d.send("@MNew character.@n\r\nGive me a @gpassword@n for @C{}@n: ", ch.name)
        d.state = ConnectionState.NEW_PASSWORD
    elif _first_char(arg) in ("n", "N"):
        d.send("Okay, what IS it, then? ")
        ch.name = ""
        d.state = ConnectionState.GET_NAME
    else:
        d.send("Please type Yes or No: ")


@menu(ConnectionState.GET_USER)
def _account_name(d: GameSession, typed: str) -> None:
    """The account's name: an existing account's, or a new one's."""
    g = d.world
    if isbanned(g, d.host) is not Ban.NONE:
        d.send("You have been banned. Have a nice day.\r\n")
        d.state = ConnectionState.CLOSE
        return
    if not typed:
        d.send("Enter your desired username or the username you have already made.\nUsername?\r\n")
        return
    if str_eq_nocase(typed, "index"):
        d.send("Try again, username?\r\n")
        return
    arg = CAP(typed)
    if not Valid_Name(g, arg):
        d.send("Invalid name. Username?\r\n")
        return
    if not all(("a" <= c <= "z") or ("A" <= c <= "Z") for c in arg):
        d.send("Letters only: no spaces, numbers or punctuation. Username?\r\n")
        return
    if len(arg) < 3:
        d.send("Name must at least be 3 characters long, username?\r\n")
        return
    if len(arg) > 10:
        d.send("Name must be at most 10 characters long, username?\r\n")
        return
    if not account_exists(arg):
        if g.circle_restrict == 101:
            d.send("The mud is locked for mortals at this time.\r\n")
            d.send("Please check: www.advent-truth.com/forum for further details.\r\n")
            g.send_to_imm(str_format("{} rejected by wizlock", arg))
            d.state = ConnectionState.CLOSE
        else:
            d.account.user = arg
            _ask_account_name_confirmed(d, "you")  # quirk: "you" (Q12)
            d.state = ConnectionState.USER_CONF
    elif g.circle_restrict == 101:
        d.account.user = arg
        d.account.load(d.account.user)
        if d.account.level == 0:
            d.send("The mud is locked for mortals at this time.\r\n")
            g.send_to_imm(str_format("{} rejected by wizlock", d.account.user))
            d.state = ConnectionState.CLOSE
        else:
            d.send("Password: \r\n")
            g.send_to_imm(str_format("Username, {}, logging in.", arg))
            d.state = ConnectionState.PASSWORD
    else:
        d.account.load(arg)
        d.send("Password: \r\n")
        g.send_to_imm(str_format("Username, {}, logging in.", arg))
        d.state = ConnectionState.PASSWORD


@menu(ConnectionState.USER_CONF)
def _confirm_account_name(d: GameSession, arg: str) -> None:
    """Is that the new account's name?"""
    g = d.world
    if str_eq_nocase(arg, "yes") or str_eq_nocase(arg, "y"):
        d.send("User Account, {}, created.\r\nEnter Email:\n", d.account.user)
        d.send("Remember your email must be valid and matching the example given.\n")
        d.send("[Example: iovan@@advent-truth.com]\n")
        g.send_to_imm(str_format("Username, {}, creating.", CAP(d.account.user)))
        d.state = ConnectionState.GET_EMAIL
    elif str_eq_nocase(arg, "no") or str_eq_nocase(arg, "n"):
        d.account.user = "Empty"
        d.send("Enter Username: \n")
        d.state = ConnectionState.GET_USER
    else:
        _ask_account_name_confirmed(d, "your" if not arg else "you")  # quirk: "you" but for an empty line (Q12)


def _ask_account_name_confirmed(d: GameSession, your: str) -> None:
    d.send("You want {} user name to be, {}?\r\n", your, d.account.user)
    d.send("Yes or no: \n")


def _fits_user_file(value: str, max_length: int) -> bool:
    """Whether value can go in the account file as it is: not a comment line, short enough, and one word."""
    return not value.startswith("*") and len(value) <= max_length and " " not in value and "\t" not in value


@menu(ConnectionState.GET_EMAIL)
def _email(d: GameSession, arg: str) -> None:
    """A new account's email, or a new email for this one (or M for the menu)."""
    existing = account_exists(d.account.user)
    if not arg:
        d.send("Email, or M for menu?\r\n" if existing else "Email?\r\n")
    elif existing and str_eq_nocase(arg, "M"):
        d.enter(ConnectionState.UMENU)
    elif ".com" not in arg and ".net" not in arg and ".org" not in arg:
        d.send("Improper email format missing '.com' or '.net' or '.org'. Email?\r\n")
    elif not _fits_user_file(arg, MAX_EMAIL_LENGTH):
        text = "Emails can be at most {:d} characters, with no spaces, and can't start with '*'. Email?\r\n"
        d.send(text, MAX_EMAIL_LENGTH)
    else:
        d.account.email = search_replace(arg, "@", "<AT>")
        if existing:
            d.account.save()
            d.enter(ConnectionState.UMENU)
        else:
            d.send("Your email is: {}\n", d.account.email)
            d.send("Password: \r\n")
            d.state = ConnectionState.NEW_PASSWORD


@menu(ConnectionState.NEW_PASSWORD)
def _new_password(d: GameSession, arg: str) -> None:
    """A new account's password, or a new password for this one (or M for the menu)."""
    existing = account_exists(d.account.user)
    or_menu = ", or M for menu" if existing else ""
    if not arg:
        d.send("Password{}?\r\n", or_menu)
    elif existing and str_eq_nocase(arg, "M"):
        d.enter(ConnectionState.UMENU)
    elif len(arg) > MAX_PWD_LENGTH:
        d.send("Password is too long. Password{}?\r\n", or_menu)
    elif not _fits_user_file(arg, MAX_PWD_LENGTH):
        d.send("Passwords can't contain spaces or start with '*'. Password{}?\r\n", or_menu)
    else:
        d.send("Your password and user account have been fully saved.\r\n")
        d.account.password = arg
        if existing:
            d.account.save()
        elif d.account.create():
            create_customs(d)
        d.enter(ConnectionState.UMENU)


@menu(ConnectionState.PASSWORD)
def _password(d: GameSession, arg: str) -> None:
    """The account's password, or Return for another account."""
    g = d.world
    if not arg:
        d.send("Enter Password or Return:\r\n")
        d.send("(Return will ask for a different username)\r\n")
        return
    if str_eq_nocase("return", arg):
        d.account.user = "Empty"
        d.send("Username?\r\n")
        d.state = ConnectionState.GET_USER
        return
    if str_eq_nocase(d.account.password, arg):
        for k in g.each_connection():
            if k is d or not k.account.user or not d.account.user:
                continue
            if str_eq_nocase(k.account.user, d.account.user):
                k.state = ConnectionState.DISCONNECT if k.state == ConnectionState.PLAYING else ConnectionState.CLOSE
                k.send("Your account has been usurped by someone who knows its password!@n")
        d.enter(ConnectionState.UMENU)
        return
    g.send_to_imm(str_format("Username, {}, password failure!", CAP(d.account.user)))
    mud_log("{} BAD PASSWORD from [{}]", CAP(d.account.user), d.host)
    d.bad_passwords += 1
    if d.bad_passwords >= g.config_info.operation.max_bad_pws:
        d.send("Too many wrong passwords. Disconnecting.\r\n")
        mudlog(
            g,
            LogLevel.NORMAL,
            AdminLevel.GOD,
            True,
            "Disconnecting [{}] after {:d} wrong passwords (last tried for {}).",
            d.host,
            d.bad_passwords,
            CAP(d.account.user),
        )
        d.state = ConnectionState.CLOSE
        return
    d.send("Password is wrong. Password or Return?\r\n")
    d.send("(Return will ask for a different username)\r\n")


def show_account_menu(d: GameSession) -> None:
    """The account menu: the account, its character slots, and the options."""
    a = d.account
    d.send("                 @RUser Menu@n\n")
    d.send("@D=============================================@n\r\n")
    d.send("@D|@gUser Account  @D: @w{:<27}@D|@n\n", a.user)
    d.send("@D|@gEmail Address @D: @w{:<27}@D|@n\n", a.email)
    d.send("@D|@gMax Characters@D: @w{:<27d}@D|@n\n", a.total)
    d.send("@D|@gRP Points     @D: @w{:<27d}@D|@n\n", a.rpp)
    d.send("@D=============================================@n\r\n\r\n")
    d.send("      @D[@y----@YSelect A Character Slot@y----@D]@n\n")
    for n in range(1, MAX_ACCOUNT_SLOTS + 1):
        if n <= 3 or a.total >= n:
            d.send("                @B(@W{:d}@B) @C{}@n\n", n, a.slots[n - 1])
    d.send("\n")
    d.send("      @D[@y---- @YSelect Another Option @y----@D]@n\n")
    d.send("                @B(@WB@B) @CBuy New C. Slot @D(@R15 RPP@D)@n\n")
    d.send("                @B(@WC@B) @CUser's Customs\n")
    d.send("                @B(@WD@B) @RDelete User@n\n")
    d.send("                @B(@WE@B) @CEmail@n\n")
    d.send("                @B(@WP@B) @CNew Password@n\n")
    d.send("                @B(@WQ@B) @CQuit@n\n")
    d.send("\r\nMake your choice: \n")


def _buy_slot(d: GameSession) -> None:
    """Account menu B: a fourth or fifth character slot for 15 RPP."""
    if d.account.total not in (3, 4):
        show_account_menu(d)
        d.send("You can't have more than 5 character slots.\n")
    elif d.account.rpp < 15:
        show_account_menu(d)
        d.send("You need at least 15 RPP to purchase a new character slot.\n")
    else:
        d.account.rpp -= 15
        d.account.total += 1
        d.account.save()
        show_account_menu(d)
        d.send("New slot purchased, -15 RPP.\n")


def _choose_slot(d: GameSession, n: int) -> None:
    """Account menu 1-5: create a character in an empty slot, or load the one in it."""
    if n < 1 or n > MAX_ACCOUNT_SLOTS:
        show_account_menu(d)
        d.send("That is not an option.\n")
        return
    if n > 3 and d.account.total < n:
        show_account_menu(d)
        d.send("You only have {:d} character slots avaialable!\r\n", d.account.total)
        return
    name = d.account.slots[n - 1]
    if str_eq_nocase(name, "Empty"):
        d.send("Enter New Character Name: \n")
        d.new_slot = n
        d.state = ConnectionState.GET_NAME
    elif locked_out(name) and d.account.level <= 0:
        d.send("That character has been locked out for rule violations. Play another character.\n")
    else:
        d.send("Loading character, {}.\r\n***Press Return***\n", name)
        d.loading = name
        d.new_slot = 0
        d.state = ConnectionState.GET_NAME


def _option_quit(d: GameSession) -> None:
    d.send("Thanks for visiting!\n")
    d.state = ConnectionState.CLOSE


def _option_password(d: GameSession) -> None:
    d.send("Enter New Password, or M for menu::\n")
    d.state = ConnectionState.NEW_PASSWORD


def _option_customs(d: GameSession) -> None:
    d.send("\n")
    if (customs := read_customs(d.account.user, False)) is not None:
        d.send(customs)
    d.send("\r\n@n--Press Enter--\n@n")


def _option_email(d: GameSession) -> None:
    d.send("Enter New Email, or M for menu:\n")
    d.state = ConnectionState.GET_EMAIL


def _option_delete(d: GameSession) -> None:
    d.send("Are you sure you want to delete your user file and all its characters? Yes or no:\n")
    d.state = ConnectionState.DELETE_CONFIRM_1


# The account menu's options other than the slots, each a letter in either case.
_ACCOUNT_OPTIONS = (
    ("Q", _option_quit),
    ("P", _option_password),
    ("C", _option_customs),
    ("E", _option_email),
    ("D", _option_delete),
    ("B", _buy_slot),
)


@menu(ConnectionState.UMENU, prompt=show_account_menu)
def _account_menu(d: GameSession, arg: str) -> None:
    """The account menu: a character slot, or one of the options."""
    if not arg:
        show_account_menu(d)
        return
    for key, choose in _ACCOUNT_OPTIONS:
        if str_eq_nocase(arg, key):
            choose(d)
            return
    _choose_slot(d, c_atol(arg))


@menu(ConnectionState.READ_MOTD)
def _motd_read(d: GameSession, arg: str) -> None:
    """The message of the day read: any line goes on to the menu."""
    g = d.world
    d.send(g.config_info.operation.MENU)
    d.state = ConnectionState.MENU


def _settle_entered_player(ch: Character) -> None:
    """Where a player entering from the menu ends up: if they were put in the Void or room 1, their saved room (the
    Void if it's gone), else room 300; otherwise they look around where they are."""
    g = ch.world
    here = ch.in_room
    low = here is None or here <= room_vnum(1)  # (none counts as below everything, as an empty optional does)
    if low and ch.load_room is not None:
        ch.leave()
        char_to_room(ch, _room_or_void(g, ch.load_room))
    elif low:
        ch.leave()
        char_to_room(ch, _room_or_void(g, room_vnum(300)))
    else:
        look_at_room(ch.in_room, ch, 0)


def _enter_game(d: GameSession) -> None:
    """Menu 1: into the game."""
    g = d.world
    ch = nn(d.character)
    if locked_out(ch.display_name()) and d.account.level <= 0:
        d.send("That character has been locked out for rule violations. Play another character.\n")
        return
    load_result = enter_player_game(d)
    ch.send(g.config_info.operation.WELC_MESSG)
    act("$n has entered the game.", True, ch, None, None, act_target(act_to.room))

    oldcount = _update_player_count(g)
    ch.time.logon = g.now()
    events.greet(ch, None)
    events.greet_remembered(ch)
    d.state = ConnectionState.PLAYING
    _pay_player_count_rewards(g, oldcount)

    if ch.total_level() == 0:
        do_start(ch)
        ch.send(g.config_info.operation.START_MESSG)
    _settle_entered_player(ch)
    _login_notices(d, False)
    if ch.race is not Race.ANDROID:
        send_to_sense(0, "You sense someone appear suddenly", ch)
        blip = str_format(
            "@D[@GBlip@D]@Y {}\r\n@RSomeone has suddenly entered your scouter detection range!@n.",
            add_commas(ch.current_power_level()),
        )
        send_to_scouter(blip, ch, 0, 0)
    if load_result == 2:  # rented items lost
        ch.send(
            "\r\n\007You could not afford your rent!\r\nYour possesions have been donated to the Salvation Army!\r\n"
        )
    d.has_prompt = False
    # We've updated to 3.1 - some bits might be set wrongly:
    set_flag(ch, PrefFlag.BUILDWALK, False)
    if ch.equipment[WearSlot.WIELD] is None and has_flag(ch, PlayerFlag.THANDW):
        set_flag(ch, PlayerFlag.THANDW, False)


def _description_written(d: GameSession, action: StringAdd) -> None:
    """The description written from the main menu (CON_EXDESC): back to the menu."""
    g = d.world
    if action == StringAdd.ABORT:
        d.send("Description aborted.\r\n")
    d.send(g.config_info.operation.MENU)
    d.state = ConnectionState.MENU


@menu(ConnectionState.MENU)
def _main_menu(d: GameSession, arg: str) -> None:
    """The character's menu: enter the game, write a description, the account menu, or delete the character."""
    g = d.world
    c = _first_char(arg)
    ch = nn(d.character)
    if c == "0":
        d.send("Goodbye.\r\n")
        d.state = ConnectionState.CLOSE
    elif c == "1":
        _enter_game(d)
    elif c == "2":
        if ch.description:
            d.send("Current description:\r\n{}", ch.description)
        d.send("Enter the new text you'd like others to see when they look at you.\r\n")
        send_editor_help(d)
        TextEditor.open(
            d,
            TextSlot(ch, "description"),
            EXDSCR_LENGTH,
            restores=True,
            done=lambda action: _description_written(d, action),
            writing=False,
        )
        d.state = ConnectionState.EXDESC
    elif c == "3":
        d.enter(ConnectionState.UMENU)
    elif c == "4":
        d.send(
            "\r\nYOU ARE ABOUT TO DELETE THIS CHARACTER PERMANENTLY.\r\nARE YOU ABSOLUTELY SURE?\r\n\r\n"
            'Please type "yes" to confirm: '
        )
        d.state = ConnectionState.DELETE_CONFIRM_2
    else:
        d.send("\r\nThat's not a menu choice!\r\n{}\r\n{}", g.motd, g.config_info.operation.MENU)


@menu(ConnectionState.DELETE_CONFIRM_1)
def _confirm_account_delete(d: GameSession, arg: str) -> None:
    """Delete the account and all its characters? (quirk: only "yes" or "YES", Q15)"""
    if arg in ("yes", "YES"):
        d.send("Your user and character files have been deleted. Good bye.\n")
        if not d.account.delete(d.world):
            d.send("Error. Your user file doesn't even exist!\n")
        d.state = ConnectionState.CLOSE
    elif arg in ("no", "NO"):
        d.enter(ConnectionState.UMENU)
        d.send("Nothing was deleted. Phew.\n")
    else:
        d.send("Clearly type yes or no. Yes to delete and no to return to the menu.\nYes or no:\n")


def _refund_deleted_character(d: GameSession) -> None:
    """RPP back for a deleted character: 2 for every 10 levels, once past level 19 (past 40 for the races that level
    free that far; none for the restricted races), and the race's own refund past level 1."""
    ch = nn(d.character)
    level = ch.total_level()
    cheap = ch.is_cheap_race()
    if (level > 40) if cheap else (level > 19 and not ch.is_restricted_race()):
        refund = level // 10 * 2
        d.send("@D[@g{:d} RPP refunded to your account for your character's levels.@D]@n\r\n", refund)
        d.account.rpp += refund
    if cheap and level <= 40:
        d.send("@D[@gSince your race doesn't cost RPP to level before 40 you are refunded 0 RPP.@D]@n\r\n")
    refund = race_rpp_refund(ch.race)
    if refund and level > 1:
        d.send("@D[@g{:d} RPP refunded to your account for your {} character.@D]@n\r\n", refund, ch.true_race_name())
        d.account.rpp += refund


@menu(ConnectionState.DELETE_CONFIRM_2)
def _confirm_character_delete(d: GameSession, arg: str) -> None:
    """Delete the character? (quirk: only "yes" or "YES", Q15)"""
    g = d.world
    ch = nn(d.character)
    if arg in ("yes", "YES"):
        if has_flag(ch, PlayerFlag.FROZEN):
            d.send("You try to kill yourself, but the ice stops you.\r\nCharacter not deleted.\r\n\r\n")
            d.state = ConnectionState.CLOSE
            return
        if ch.admlevel < AdminLevel.GREATER_GOD:
            set_flag(ch, PlayerFlag.DELETED, True)
        save_player(ch)
        delete_rent_file(ch.display_name())
        # If the selfdelete_fastwipe flag is set (in config.c), remove all the player's immediately
        if selfdelete_fastwipe:
            player_i = g.player_index(ch.display_name())
            if player_i >= 0:
                g.player_table[player_i].flags = g.player_table[player_i].flags.with_flag(PindexFlag.SELFDELETE, True)
                remove_player(g, player_i)
        delete_aliases(ch.display_name())
        delete_saved(ch.display_name())
        delete_backup(ch)
        d.send("Character '{}' deleted!\r\n", ch.display_name())
        _refund_deleted_character(d)
        mudlog(
            g,
            LogLevel.NORMAL,
            AdminLevel.GOD,
            True,
            "User {} has deleted character {} (lev {:d}).",
            d.account.user,
            ch.display_name(),
            ch.total_level(),
        )
        d.account.empty_slots_named(ch.display_name())
        d.account.save()
        d.enter(ConnectionState.UMENU)
        return
    d.send("\r\nCharacter not deleted.\r\n{}\r\n{}", g.motd, g.config_info.operation.MENU)
    d.state = ConnectionState.MENU


# The editors' states (P7), and the equipment order's menus: context help is answered first
_EDITOR_STATES = (
    ConnectionState.OEDIT,
    ConnectionState.IEDIT,
    ConnectionState.ZEDIT,
    ConnectionState.SEDIT,
    ConnectionState.MEDIT,
    ConnectionState.REDIT,
    ConnectionState.CEDIT,
    ConnectionState.AEDIT,
    ConnectionState.TRIGEDIT,
    ConnectionState.ASSEDIT,
    ConnectionState.GEDIT,
    ConnectionState.HEDIT,
    ConnectionState.HSEDIT,
)


@menu(*_EDITOR_STATES, help=True)
def _editor_line(d: GameSession, arg: str) -> None:
    if isinstance(d.olc, Editor):
        d.olc.parse(arg)


@menu(ConnectionState.PLAYER_OBJECT, help=True)
def _equipment_order_line(d: GameSession, arg: str) -> None:
    if d.order is not None:
        d.order.parse(arg)


def parse_line(d: GameSession, line: str) -> None:
    """Runs a line typed by a session that isn't playing, by its state's menu."""
    # as long as the input buffer it once went through holds, and up to a '\0', where the C string it was ended
    arg = skip_spaces(line)[: MAX_INPUT_LENGTH - 1]
    arg = arg.split("\0", 1)[0]

    if d.character is None:
        _new_character(d)

    found = find_menu(d.state)
    if found is not None:
        if found.help and context_help(d, arg):
            return
        found.parse(d, arg)
        return

    # It's possible, if enough pulses are missed, to kick someone off while they are at the password prompt. We'll just
    # defer to let the game_loop() axe them.
    if d.state == ConnectionState.CLOSE:
        return
    mud_log(
        "SYSERR: Nanny: illegal state of con'ness ({:d}) for '{}'; closing connection.",
        d.state.id,
        d.character.display_name() if d.character is not None else "<unknown>",
    )
    d.state = ConnectionState.DISCONNECT  # Safest to do.

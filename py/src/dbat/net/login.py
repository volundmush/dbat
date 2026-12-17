"""Logging in and entering the game, as libs/dbat/src/net/nanny.cpp: the account and character menus a session goes
through before it plays (each registered as its state's menu, net/menus.py), and entering the game. (Character
creation's menus are chargen's.)"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto

from dbat.commands.informative.look import look_at_room
from dbat.consts import (
    EXDSCR_LENGTH,
    MAX_ACCOUNT_SLOTS,
    MAX_INPUT_LENGTH,
    MAX_NAME_LENGTH,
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
    selfdelete_fastwipe,
)
from dbat.dg.registry import register_character
from dbat.dg.scripts import delete_saved
from dbat.entities import Character
from dbat.entities.character import PlayerSpecials
from dbat.entities.characters import clear_char, desc_is_playing
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.relocate import char_to_room
from dbat.net.account_rules import email_problem, password_problem
from dbat.net.account_service import (
    Refused,
    account_allowed,
    name_problem,
    playable,
    ticket_holder,
)
from dbat.net.accounts import Account, customs_shown, delete_account
from dbat.net.menus import find_menu, menu
from dbat.net.messages import act
from dbat.net.resume import end_resume_tokens, resume_hash
from dbat.net.session import ChargenDraft, History
from dbat.olc.improved_edit import send_editor_help
from dbat.races import Race
from dbat.skills import Skill
from dbat.storage.players import (
    create_intros,
    create_senses,
    delete_aliases,
    intro_known,
    load_player,
    locked_out,
    read_aliases,
    read_variables,
    save_player,
    sensed,
)
from dbat.storage.rent import delete_backup, delete_rent_file, load_rent
from dbat.structs import GameWorld
from dbat.systems.bans import Valid_Name, isbanned
from dbat.systems.boards import board_login_notices
from dbat.systems.broadcast import send_to_scouter, send_to_sense
from dbat.systems.class_ import do_start
from dbat.systems.mail import has_mail
from dbat.systems.player_index import remove_player
from dbat.systems.races import racial_body_parts
from dbat.systems.weather import oozaru_revert, oozaru_transform, star_phase, star_phase_for_day
from dbat.util.args import is_fill_word, is_reserved_word, skip_spaces
from dbat.util.asserts import nn
from dbat.util.log import mud_log, mudlog
from dbat.util.rng import rand_number
from dbat.util.stringutils import CAP, add_commas, parse_int, search_replace
from dbat.vnum import room_vnum
lazy from dbat.commands.wizard.world import CmdReturn
lazy from dbat.dg import events
lazy from dbat.net.session import GameSession
lazy from dbat.olc.context_help import context_help
lazy from dbat.olc.editor import Editor
lazy from dbat.olc.text_editor import TextEditor, TextSlot

__all__ = ["bring_back", "enter_again", "enter_by_ticket", "enter_player_game", "parse_line", "show_account_menu"]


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
        star_phase(g, ch, star_phase_for_day(g.time_info.day))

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
    d.world.accounts.prepare_customs(d.account)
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


def bring_back(d: GameSession, room: room_vnum | None) -> None:
    """d's character, loaded, back in the game where it was (None: where its file says), as if it had never left: after
    a copyover, or a lost connection."""
    ch = nn(d.character)
    load_room = ch.load_room
    if room is not None:
        ch.load_room = room
    enter_player_game(d)
    ch.load_room = load_room
    d.state = ConnectionState.PLAYING
    look_at_room(ch.location, ch, 0)
    if has_flag(ch, AffFlag.HAYASA):
        ch.speedboost = int(ch.situational_speed() * 0.5)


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


def _pay_login_interest(ch: Character) -> None:
    """Interest owed since the last payout, for one to three days, at the bank's rate (as it's paid to those
    online)."""
    g = ch.world
    if g.LASTINTEREST == 0 or ch.lastint >= g.LASTINTEREST:
        return
    diff = g.LASTINTEREST - ch.lastint
    days = max(1, min(3, diff // 86400))
    ch.lastint = g.LASTINTEREST
    per_day = ch.bank_interest()
    if per_day <= 0:
        return
    total = per_day * days
    ch.bank_gold = ch.bank_gold + total
    ch.send(f"Interest happened while you were away, {days} times.\r\n@cBank Interest@D: @Y{add_commas(total)}@n\r\n")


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
            f"\r\n@GThe NEWS file has been updated, type 'news {g.LASTNEWS}' to see the latest entry or 'news list' to "
            "see"
            " available entries.@n\r\n"
        )
    _pay_login_interest(ch)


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
    act("$n has reconnected.", ch)
    mudlog(
        g,
        LogLevel.NORMAL,
        max(AdminLevel.MORTAL, ch.invis_level),
        True,
        f"{ch.display_name()} [{d.host}] has reconnected.",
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
        ch,
    )
    ch.rp = d.account.rpp
    mudlog(
        g,
        LogLevel.NORMAL,
        max(AdminLevel.IMMORTAL, ch.invis_level),
        True,
        f"{ch.display_name()} has re-logged in ... disconnecting old socket.",
    )


def _unswitched(d: GameSession) -> None:
    g = d.world
    ch = nn(d.character)
    d.send("Reconnecting to unswitched char.\r\n")
    mudlog(
        g,
        LogLevel.NORMAL,
        max(AdminLevel.IMMORTAL, ch.invis_level),
        True,
        f"{ch.display_name()} [{d.host}] has reconnected.",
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
            k.save_account()
            ch.send(_PAYOUT_WHY[rpp - 1])
            ch.rewtime = g.LASTPAYOUT


def _acceptable_name(g: GameWorld, typed: str, d: GameSession) -> str | None:
    """A character name: letters only, 2 to MAX_NAME_LENGTH of them, allowed, and not a fill or reserved word."""
    name = _parse_name(typed)
    if name is None:
        return None
    ok = (
        2 <= len(name) <= MAX_NAME_LENGTH
        and Valid_Name(g, name, d)
        and not is_fill_word(name)
        and not is_reserved_word(name)
    )
    return name if ok else ""


def _character_missing(d: GameSession) -> None:
    """The account's slot names a character with no player file: empty it."""
    d.account.empty_slots_named(d.loading)
    d.loading = ""
    d.save_account()
    d.send("Character missing. Emptying slot.\r\n")
    d.enter(ConnectionState.UMENU)


def _new_character(d: GameSession) -> Character:
    g = d.world
    ch = Character(g)
    clear_char(ch)
    ch.player_specials = PlayerSpecials()
    ch.desc = d
    d.character = ch
    return ch


def _new_character_refused(d: GameSession, name: str) -> bool:
    """Whether a new character may not be made: from a site banned for new characters (or more), or while the game is
    wizlocked. If so, it says so and goes back to the account menu."""
    g = d.world
    if isbanned(g, d.host) >= Ban.NEW:
        d.send("Sorry, new characters are not allowed from your site!\r\n")
        why = "siteban"
    elif g.circle_restrict:
        d.send("Sorry, new players can't be created at the moment.\r\n")
        why = "wizlock"
    else:
        return False
    text = f"Request for new char {CAP(name)} denied from [{d.host}] ({why})"
    mudlog(g, LogLevel.NORMAL, AdminLevel.GOD, True, text)
    d.new_slot = 0
    d.enter(ConnectionState.UMENU)
    return True


def _start_new_character(d: GameSession, name: str) -> None:
    """A new character in the empty slot chosen: on to creation."""
    g = d.world
    if _new_character_refused(d, name):
        return
    # Check for multiple creations of a character.
    if not Valid_Name(g, name, d):
        d.send("Invalid name, please try another.\r\nName: ")
        return
    ch = nn(d.character)
    ch.name = CAP(name)
    ch.rp = d.account.rpp
    d.account.slots[d.new_slot - 1] = ch.name
    d.save_account()
    d.chargen = ChargenDraft()
    d.enter(ConnectionState.QRACE)


def _remake_deleted_character(d: GameSession, name: str) -> None:
    """A deleted character's name: its old files go, so the new character doesn't get its equipment, and creation
    starts over."""
    g = d.world
    if _new_character_refused(d, name):
        return
    player_i = g.player_index(name)
    if player_i >= 0:
        remove_player(g, player_i)
    # We get a false positive from the original deleted character.
    nn(d.character).free()
    d.character = None  # Valid_Name looks at every connection's character
    # Check for multiple creations...
    if not Valid_Name(g, name, d):
        d.send("@YInvalid name@n, please try @Canother.@n\r\nName: ")
        return
    ch = _new_character(d)
    ch.name = CAP(name)
    # no place in the player index: the old one's emptied, and finishing creation makes a new one
    set_flag(ch, PrefFlag.COLOR, True)
    ch.rp = d.account.rpp
    d.chargen = ChargenDraft()
    d.enter(ConnectionState.QRACE)


@dataclass(frozen=True, slots=True)
class _Refusal:
    """Why a character may not be played now, and whether whoever asked is sent away for it."""

    text: str
    leaves: bool


def _character_refused(d: GameSession) -> _Refusal | None:
    """Whether the character loaded may not come in, for the site or the wizlock (the staff are told)."""
    g = d.world
    ch = nn(d.character)
    if isbanned(g, d.host) == Ban.SELECT and not has_flag(ch, PlayerFlag.SITEOK):
        refusal = _Refusal("Sorry, this char has not been cleared for login from your site!", True)
        text = f"Connection attempt for {ch.display_name()} denied from {d.host}"
    elif ch.total_level() < g.circle_restrict < 101:
        refusal = _Refusal(f"The game is temporarily restricted to at least {g.circle_restrict} level.", False)
        text = f"Request for character load denied for {ch.display_name()} [{d.host}] (wizlock)"
    else:
        return None
    mudlog(g, LogLevel.NORMAL, AdminLevel.GOD, True, text)
    return refusal


def _end_last_session(ch: Character) -> None:
    """What a player file may say its character was doing is over. (Just in case they are set.)"""
    for flag in (PlayerFlag.WRITING, PlayerFlag.MAILING, PlayerFlag.CRYO, AffFlag.GROUP):
        set_flag(ch, flag, False)


def _log_in_character(d: GameSession) -> None:
    """An existing character loaded: refused for the site or the wizlock, put into its body if that's in the game, or
    on to the menu."""
    g = d.world
    ch = nn(d.character)
    _end_last_session(ch)
    refusal = _character_refused(d)
    if refusal is not None:
        d.send(f"{refusal.text}\r\n")
        if refusal.leaves:
            d.state = ConnectionState.CLOSE
        else:
            d.enter(ConnectionState.UMENU)
        return
    # check and make sure no other copies of this player are logged in
    if _perform_dupe_check(d):
        return
    d.idle_ticks = 0
    d.send(f"\r\n{g.motd}\r\n{g.config_info.operation.MENU}")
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
    tmp_name = _acceptable_name(g, d.loading, d)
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
        d.send("That character is already taken.\r\n")
        d.enter(ConnectionState.UMENU)
        d.new_slot = 0
        return
    ch.pfilepos = player_i
    if has_flag(ch, PlayerFlag.DELETED):
        _remake_deleted_character(d, tmp_name)
    else:
        _log_in_character(d)


@menu(ConnectionState.GET_USER)
def _account_name(d: GameSession, typed: str) -> None:
    """The account's name: an existing account's, or a new one's."""
    g = d.world
    if isbanned(g, d.host) is Ban.ALL:  # (lesser bans are a new character's, or a login's: see _log_in_character)
        d.send("You have been banned. Have a nice day.\r\n")
        d.state = ConnectionState.CLOSE
        return
    if not typed:
        d.send("Enter your desired username or the username you have already made.\nUsername?\r\n")
        return
    if typed.lower() == "index":
        d.send("Try again, username?\r\n")
        return
    arg = CAP(typed)
    if (problem := name_problem(g, arg, d)) is not None:
        d.send(f"{problem} Username?\r\n" if problem.endswith(".") else f"{problem}, username?\r\n")
        return
    d.new_account = False
    found = g.accounts.find(arg)
    if found is None:
        if g.circle_restrict == 101:
            d.send("The mud is locked for mortals at this time.\r\n")
            d.send("Please check: www.advent-truth.com/forum for further details.\r\n")
            g.send_to_imm(f"{arg} rejected by wizlock")
            d.state = ConnectionState.CLOSE
        else:
            d.account.user = arg
            d.new_account = True
            _ask_account_name_confirmed(d)
            d.state = ConnectionState.USER_CONF
    elif g.circle_restrict == 101:
        d.account = found
        if d.account.level == 0:
            d.send("The mud is locked for mortals at this time.\r\n")
            g.send_to_imm(f"{d.account.user} rejected by wizlock")
            d.state = ConnectionState.CLOSE
        else:
            d.send("Password: \r\n")
            g.send_to_imm(f"Username, {arg}, logging in.")
            d.state = ConnectionState.PASSWORD
    else:
        d.account = found
        d.send("Password: \r\n")
        g.send_to_imm(f"Username, {arg}, logging in.")
        d.state = ConnectionState.PASSWORD


@menu(ConnectionState.USER_CONF)
def _confirm_account_name(d: GameSession, arg: str) -> None:
    """Is that the new account's name?"""
    g = d.world
    if arg.lower() == "yes" or arg.lower() == "y":
        d.send(f"User Account, {d.account.user}, created.\r\nEnter Email:\n")
        d.send("Remember your email must be valid and matching the example given.\n")
        d.send("[Example: iovan@@advent-truth.com]\n")
        g.send_to_imm(f"Username, {CAP(d.account.user)}, creating.")
        d.state = ConnectionState.GET_EMAIL
    elif arg.lower() == "no" or arg.lower() == "n":
        d.account.user = "Empty"
        d.send("Enter Username: \n")
        d.state = ConnectionState.GET_USER
    else:
        _ask_account_name_confirmed(d)


def _ask_account_name_confirmed(d: GameSession) -> None:
    d.send(f"You want your user name to be, {d.account.user}?\r\n")
    d.send("Yes or no: \n")


def _name_just_taken(d: GameSession) -> bool:
    """Whether someone else has made the account d is making since it gave the name: then it's asked for another."""
    if not d.new_account or not d.world.accounts.exists(d.account.user):
        return False
    d.account.set_empty()
    d.send("That username has just been taken. Username?\r\n")
    d.state = ConnectionState.GET_USER
    return True


@menu(ConnectionState.GET_EMAIL)
def _email(d: GameSession, arg: str) -> None:
    """A new account's email, or a new email for this one (or M for the menu)."""
    if _name_just_taken(d):
        return
    existing = not d.new_account
    if not arg:
        d.send("Email, or M for menu?\r\n" if existing else "Email?\r\n")
    elif existing and arg.lower() == "m":
        d.enter(ConnectionState.UMENU)
    elif (problem := email_problem(arg)) is not None:
        d.send(f"{problem} Email?\r\n")
    else:
        email = search_replace(arg, "@", "<AT>")
        if existing:
            d.world.accounts.set_email(d.account, email)
            d.enter(ConnectionState.UMENU)
        else:
            d.account.email = email
            d.send(f"Your email is: {d.account.email}\n")
            d.send("Password: \r\n")
            d.state = ConnectionState.NEW_PASSWORD


@menu(ConnectionState.NEW_PASSWORD)
def _new_password(d: GameSession, arg: str) -> None:
    """A new account's password, or a new password for this one (or M for the menu)."""
    if _name_just_taken(d):
        return
    existing = not d.new_account
    or_menu = ", or M for menu" if existing else ""
    if not arg:
        d.send(f"Password{or_menu}?\r\n")
    elif existing and arg.lower() == "m":
        d.enter(ConnectionState.UMENU)
    elif (problem := password_problem(arg)) is not None:
        d.send(f"{problem} Password{or_menu}?\r\n")
    else:
        passwords = d.world.accounts.passwords
        typed = _as_typed(arg)
        d.wait_for(lambda: passwords.kept(typed), lambda kept: _password_chosen(d, kept))


def _as_typed(arg: str) -> str:
    """A password without the second $ that each $ typed is given on its way in (net/input.py)."""
    return arg.replace("$$", "$")


def _password_chosen(d: GameSession, kept: str) -> None:
    """The new password, ready to be kept: the account made, if it's new."""
    if _name_just_taken(d):
        return
    accounts = d.world.accounts
    if not d.new_account:
        accounts.set_password(d.account, kept)
    elif (made := accounts.create(d.account.user, d.account.email, kept)) is not None:
        d.account = made
        d.new_account = False
    else:
        d.send("Your account couldn't be saved. Please try again later.\r\n")
        d.state = ConnectionState.CLOSE
        return
    d.history = History()  # (a password typed ahead of its prompt is in it)
    d.send("Your password and user account have been fully saved.\r\n")
    d.enter(ConnectionState.UMENU)


@menu(ConnectionState.PASSWORD)
def _password(d: GameSession, arg: str) -> None:
    """The account's password, or Return for another account."""
    if not arg:
        d.send("Enter Password or Return:\r\n")
        d.send("(Return will ask for a different username)\r\n")
        return
    if arg.lower() == "return":
        d.account.user = "Empty"
        d.send("Username?\r\n")
        d.state = ConnectionState.GET_USER
        return
    passwords = d.world.accounts.passwords
    typed, kept, any_case = _as_typed(arg), d.account.password, d.account.password_any_case
    d.wait_for(
        lambda: passwords.match(kept, typed, any_case), lambda right: _logged_in(d) if right else _password_wrong(d)
    )


def _logged_in(d: GameSession) -> None:
    """The password was right: the account's other sessions are closed, and it's on to the menu."""
    g = d.world
    d.history = History()  # (a password typed ahead of its prompt is in it)
    account = g.accounts.find(d.account.user)  # as it is now, not when its name was given
    if account is None:
        d.account.set_empty()
        d.send("That account has just been deleted. Username?\r\n")
        d.state = ConnectionState.GET_USER
        return
    d.account = account
    _usurp_account(d)
    d.enter(ConnectionState.UMENU)


def _usurp_account(d: GameSession) -> None:
    """Closes the other sessions of the account d has just logged in to, and those there were."""
    end_resume_tokens(d.world, d.account.user)
    for k in d.world.each_connection():
        if k is d or not k.account.user or not d.account.user:
            continue
        if k.account.user.lower() == d.account.user.lower():
            k.account = d.account  # (it is saved as it goes: as it is now, not as it was)
            k.state = ConnectionState.DISCONNECT if k.state == ConnectionState.PLAYING else ConnectionState.CLOSE
            k.send("Your account has been usurped by someone who knows its password!@n\r\n")


def enter_by_ticket(d: GameSession, token: str) -> None:
    """In by a play ticket (net/tickets.py), given before anything else: at the account's menu, or straight into the
    game as the character it's for, with no message of the day or menus. Refused, nothing changed, if it can't be."""
    g = d.world
    account, name = ticket_holder(g, d.host, token)
    if name is None:
        d.account = account
        _usurp_account(d)
        d.enter(ConnectionState.UMENU)
        return
    _load_to_play(d, account, name)
    in_body = _perform_dupe_check(d)  # (first, so that a body in use is taken over as it plays)
    _usurp_account(d)
    if not in_body:
        _enter_game(d)


def _load_to_play(d: GameSession, account: Account, name: str) -> None:
    """The account's character called name loaded for d, which is asked nothing. Refused if it may not come in."""
    nn(d.character).free()
    ch = _new_character(d)
    set_flag(ch, PrefFlag.COLOR, True)
    ch.pfilepos = load_player(name, ch)
    if ch.pfilepos < 0 or has_flag(ch, PlayerFlag.DELETED):
        raise Refused("no_such_character", "That character is missing.")
    _end_last_session(ch)
    if (refusal := _character_refused(d)) is not None:
        raise Refused("locked", refusal.text)
    d.account = account
    ch.rp = account.rpp


def enter_again(d: GameSession, token: str) -> None:
    """In by a resume token (net/resume.py), given before anything else: where the session it takes up was, its
    character in its room or its account's menu. Refused, if it can't be."""
    g = d.world
    hashed = resume_hash(token)
    point = g.accounts.use_resume_token(hashed, g.now())
    account = g.accounts.find(point.account) if point is not None else None
    if point is None or account is None:
        raise Refused("bad_resume", "That session can't be taken up again. Please log in.")
    account_allowed(g, d.host, account)
    name = playable(g, account, point.character).name if point.character is not None else None
    for k in g.each_connection():  # the server may not have noticed yet that the connection was lost
        if k.resumable is not None and k.resumable.token_hash == hashed:
            k.close()
    if name is None:
        d.account = account
        d.enter(ConnectionState.UMENU)
        return
    _load_to_play(d, account, name)
    if not _perform_dupe_check(d):
        nn(d.character).time.logon = g.now()
        bring_back(d, point.room)
    else:
        look_at_room(nn(d.character).location, nn(d.character), 0)
    if point.editing:
        d.send("\r\nWhatever you were editing has been lost.\r\n")


def _password_wrong(d: GameSession) -> None:
    g = d.world
    g.send_to_imm(f"Username, {CAP(d.account.user)}, password failure!")
    mud_log(f"{CAP(d.account.user)} BAD PASSWORD from [{d.host}]")
    d.bad_passwords += 1
    if d.bad_passwords >= g.config_info.operation.max_bad_pws:
        d.send("Too many wrong passwords. Disconnecting.\r\n")
        mudlog(
            g,
            LogLevel.NORMAL,
            AdminLevel.GOD,
            True,
            f"Disconnecting [{d.host}] after {d.bad_passwords} wrong passwords (last tried for {CAP(d.account.user)}).",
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
    d.send(f"@D|@gUser Account  @D: @w{a.user:<27}@D|@n\n")
    d.send(f"@D|@gEmail Address @D: @w{a.email:<27}@D|@n\n")
    d.send(f"@D|@gMax Characters@D: @w{a.total:<27}@D|@n\n")
    d.send(f"@D|@gRP Points     @D: @w{a.rpp:<27}@D|@n\n")
    d.send("@D=============================================@n\r\n\r\n")
    d.send("      @D[@y----@YSelect A Character Slot@y----@D]@n\n")
    for n in range(1, MAX_ACCOUNT_SLOTS + 1):
        if n <= 3 or a.total >= n:
            d.send(f"                @B(@W{n}@B) @C{a.slots[n - 1]}@n\n")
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
        d.save_account()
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
        d.send(f"You only have {d.account.total} character slots available!\r\n")
        return
    name = d.account.slots[n - 1]
    if name.lower() == "empty":
        d.send("Enter New Character Name: \n")
        d.new_slot = n
        d.state = ConnectionState.GET_NAME
    elif locked_out(name) and d.account.level <= 0:
        d.send("That character has been locked out for rule violations. Play another character.\n")
    else:
        d.send(f"Loading character, {name}.\r\n***Press Return***\n")
        d.loading = name
        d.new_slot = 0
        d.state = ConnectionState.GET_NAME


def _option_quit(d: GameSession) -> None:
    d.send("Thanks for visiting!\n")
    d.state = ConnectionState.CLOSE


def _option_password(d: GameSession) -> None:
    d.send("Enter New Password, or M for menu:\n")
    d.state = ConnectionState.NEW_PASSWORD


def _option_customs(d: GameSession) -> None:
    d.send("\n")
    if (customs := customs_shown(d.world, d.account.user)) is not None:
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
        if arg.lower() == key.lower():
            choose(d)
            return
    _choose_slot(d, parse_int(arg))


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
        look_at_room(ch.location, ch, 0)


def _enter_game(d: GameSession) -> None:
    """Menu 1: into the game."""
    g = d.world
    ch = nn(d.character)
    if locked_out(ch.display_name()) and d.account.level <= 0:
        d.send("That character has been locked out for rule violations. Play another character.\n")
        return
    load_result = enter_player_game(d)
    ch.send(g.config_info.operation.WELC_MESSG)
    act("$n has entered the game.", ch)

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
        blip = (
            f"@D[@GBlip@D]@Y {add_commas(ch.current_power_level())}\r\n@RSomeone has suddenly entered your scouter "
            "detection range!@n."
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
            d.send(f"Current description:\r\n{ch.description}")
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
        d.send(f"\r\nThat's not a menu choice!\r\n{g.motd}\r\n{g.config_info.operation.MENU}")


@menu(ConnectionState.DELETE_CONFIRM_1)
def _confirm_account_delete(d: GameSession, arg: str) -> None:
    """Delete the account and all its characters? (yes or no, in any case)"""
    if arg.lower() == "yes":
        d.send("Your user and character files have been deleted. Good bye.\n")
        if not delete_account(d.world, d.account):
            d.send("Error. Your user file doesn't even exist!\n")
        d.state = ConnectionState.CLOSE
    elif arg.lower() == "no":
        d.send("Nothing was deleted. Phew.\n")
        d.enter(ConnectionState.UMENU)
    else:
        d.send("Clearly type yes or no. Yes to delete and no to return to the menu.\nYes or no:\n")


def _refund_deleted_character(d: GameSession) -> None:
    """RPP back for a deleted character: 2 for every 10 levels, once past level 19 (past 40 for the races that level
    free that far; none for the restricted races)."""
    ch = nn(d.character)
    level = ch.total_level()
    cheap = ch.is_cheap_race()
    if (level > 40) if cheap else (level > 19 and not ch.is_restricted_race()):
        refund = level // 10 * 2
        d.send(f"@D[@g{refund} RPP refunded to your account for your character's levels.@D]@n\r\n")
        d.account.rpp += refund
    if cheap and level <= 40:
        d.send("@D[@gSince your race doesn't cost RPP to level before 40 you are refunded 0 RPP.@D]@n\r\n")


@menu(ConnectionState.DELETE_CONFIRM_2)
def _confirm_character_delete(d: GameSession, arg: str) -> None:
    """Delete the character? (yes or no, in any case)"""
    g = d.world
    ch = nn(d.character)
    if arg.lower() == "yes":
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
        d.send(f"Character '{ch.display_name()}' deleted!\r\n")
        _refund_deleted_character(d)
        mudlog(
            g,
            LogLevel.NORMAL,
            AdminLevel.GOD,
            True,
            f"User {d.account.user} has deleted character {ch.display_name()} (lev {ch.total_level()}).",
        )
        d.account.empty_slots_named(ch.display_name())
        d.save_account()
        d.enter(ConnectionState.UMENU)
        return
    d.send(f"\r\nCharacter not deleted.\r\n{g.motd}\r\n{g.config_info.operation.MENU}")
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
    # as long as the input buffer it once went through holds
    arg = skip_spaces(line)[: MAX_INPUT_LENGTH - 1]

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
        f"SYSERR: Nanny: illegal state of con'ness ({d.state.id}) for "
        f"'{d.character.display_name() if d.character is not None else '<unknown>'}'; closing connection."
    )
    d.state = ConnectionState.DISCONNECT  # Safest to do.

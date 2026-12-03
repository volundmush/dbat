"""Logging in and entering the game, as libs/dbat/src/net/nanny.cpp: the account and character menus a connection goes
through before it plays, and entering the game. (Character creation's states are chargen's.)"""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dbat.commands.informative.look import look_at_room
from dbat.commands.informative.rp import introCreate, readIntro
from dbat.consts import (
    CUSTOME_FILE,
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
    PindexFlag,
    PlayerFlag,
    PrefFlag,
    WearSlot,
    act_to,
    selfdelete_fastwipe,
)
from dbat.db.boards import board_login_notices
from dbat.db.etc.bans import Valid_Name, isbanned
from dbat.db.etc.mail_file import has_mail
from dbat.db.fileop import player_path
from dbat.db.objsave import Crash_delete_file, Crash_load, delete_inv_backup
from dbat.db.players.accounts import customRead, lockRead, readUserIndex
from dbat.db.players.aliases import delete_aliases, read_aliases
from dbat.db.players.index import get_ptable_by_name, remove_player
from dbat.db.players.pfile import load_char, save_char
from dbat.db.players.script_vars import read_saved_vars
from dbat.dg.registry import register_character
from dbat.dg.scripts import delete_saved
from dbat.entities import Character
from dbat.entities.character_utils import (
    send_to_imm,
)
from dbat.entities.characters import clear_char, desc_is_playing
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.game_world import game_now
from dbat.entities.relocate import char_to_room
from dbat.entities.room_utils import room_of
from dbat.io.reader import c_atol
from dbat.io.writer import text_writer
from dbat.net.accounts import empty_account_slots_named, save_account, userCreate, userDelete, userLoad, userRead
from dbat.net.messages import act, act_target
from dbat.net.output import write_to_output
from dbat.olc.improved_edit import send_editor_help
from dbat.races import Race
from dbat.skills import Skill
from dbat.structs import GameWorld, chargen_draft, con_state, descriptor_data, player_special_data
from dbat.systems.broadcast import send_to_scouter, send_to_sense
from dbat.systems.class_ import do_start
from dbat.systems.races import race_rpp_refund, racial_body_parts
from dbat.systems.weather import oozaru_revert, oozaru_transform, star_phase
from dbat.util.args import is_fill_word, is_reserved_word, skip_spaces
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log, mudlog
from dbat.util.rng import rand_number
from dbat.util.stringutils import CAP, add_commas, search_replace, str_eq_nocase
from dbat.vnum import room_vnum
lazy from dbat.commands.wizard.world import CmdReturn
lazy from dbat.db.context_help import context_help
lazy from dbat.dg import events
lazy from dbat.net.chargen import CHARGEN_STATES
lazy from dbat.olc.modify import string_edit_begin, text_slot
lazy from dbat.olc.obj_edit import pobj_edit_parse
lazy from dbat.olc.session import olc_parse

__all__ = ["customCreate", "enter_player_game", "enter_state", "nanny"]


def customCreate(d: descriptor_data) -> None:
    """(accounts.cpp) The customs file of d's account, if it hasn't one."""
    if d.acct.customfile:
        return
    path = player_path(CUSTOME_FILE, d.acct.user)
    if path is None:
        return
    out = text_writer(path, True)
    out.write("@D--@RUser @GC@gustom@Gs@D--@n\n")
    d.acct.customfile = True
    if not out.commit():
        mud_log("ERROR: could not create custom file.")


def start_room(g: GameWorld, ch: Character) -> room_vnum:
    load_room = ch.load_room
    rooms = g.config_info.room_nums
    # If char was saved with NOWHERE, or the room is gone...
    if room_of(g, load_room) is None:
        load_room = rooms.immort_start_room if ch.admlevel else rooms.mortal_start_room
    if has_flag(ch, PlayerFlag.FROZEN):
        load_room = rooms.frozen_start_room
    if room_of(g, load_room) is None:  # a builder deleted the start room
        load_room = room_vnum(0)  # The Void
    assert load_room is not None
    return load_room


def place_player(g: GameWorld, d: descriptor_data) -> int:
    ch = d.character
    assert ch is not None
    # We have to place the character in a room before equipping them or equip_char() will gripe about the person in
    # NOWHERE.
    load_room = start_room(g, ch)
    # registered first, as rooms and inventories list their members by id
    ch.id = ch.idnum
    register_character(g, ch)
    char_to_room(g, ch, load_room)
    load_result = Crash_load(g, ch)
    assert ch.player_specials is not None
    ch.player_specials.host = d.host
    read_saved_vars(ch)
    for check in g.each_character():
        if (
            check.master is None
            and check.is_npc()
            and check.master_id == ch.idnum
            and has_flag(check, AffFlag.CHARM)
            and not check.would_follow_in_circle(ch)
        ):
            check.follow(ch)
    save_char(g, ch)
    return load_result


_REGROWN = (
    (PlayerFlag.RARM, Limb.RIGHT_ARM),
    (PlayerFlag.LARM, Limb.LEFT_ARM),
    (PlayerFlag.LLEG, Limb.LEFT_LEG),
    (PlayerFlag.RLEG, Limb.RIGHT_LEG),
)


def reset_session_state(g: GameWorld, ch: Character) -> None:
    """What doesn't last from one session to the next: healed limbs, combat and transient states."""
    for flag, limb in _REGROWN:
        if has_flag(ch, flag):
            ch.set_limb(limb, 100)
            set_flag(ch, flag, False)
    ch.combine = -1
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
    ch.absorbing_uid = 0
    ch.absorbby_uid = 0
    ch.sits_uid = 0
    ch.blocked_uid = 0
    ch.blocks_uid = 0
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


def apply_race(g: GameWorld, ch: Character) -> None:
    """What the race brings with it: the moon's and the stars' forms, and the skills it starts with."""
    if ch.moon_ok():
        oozaru_transform(g, ch)
    else:
        oozaru_revert(g, ch)
    if ch.race is Race.HOSHIJIN:
        day = g.time_info.day
        star_phase(g, ch, 1 if day <= 14 else 2 if day <= 21 else 0)

    if ch.race is Race.ICER and not ch.skill(Skill.TAILWHIP):
        ch.set_skill_base(Skill.TAILWHIP, rand_number(g, 20, 30))
    elif ch.race is not Race.ICER and ch.skill(Skill.TAILWHIP):
        ch.set_skill_base(Skill.TAILWHIP, 0)
    if ch.race is Race.MUTANT and ch.has_genome(9) and not ch.skill(Skill.TELEPATHY):
        ch.set_skill_base(Skill.TELEPATHY, 50)
    if ch.race is Race.BIO and ch.has_genome(7) and not ch.skill(Skill.TELEPATHY) and not ch.skill(Skill.FOCUS):
        ch.set_skill_base(Skill.TELEPATHY, 30)
        ch.set_skill_base(Skill.FOCUS, 30)


def enter_player_game(g: GameWorld, d: descriptor_data) -> int:
    """d's character into the game: placed, their objects and variables loaded; Crash_load()'s result."""
    ch = d.character
    assert ch is not None
    ch.reset()
    read_aliases(g, ch)
    racial_body_parts(ch)
    if has_flag(ch, PlayerFlag.INVSTART):
        ch.invis_level = ch.total_level()

    load_result = place_player(g, d)
    if not d.acct.customfile:
        customCreate(d)
        save_account(d)
    reset_session_state(g, ch)

    if readIntro(ch, ch) == 2:
        introCreate(ch)
    if ch.read_sense_memory(ch) == 2:
        ch.create_sense_memory()
    if ch.admlevel >= AdminLevel.IMMORTAL:
        d.acct.level = 1
    ch.rp = d.acct.rpp
    ch.rbank = d.acct.rbank

    apply_race(g, ch)
    ch.combo = -1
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
            g.PCOUNTDATE = game_now(g)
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


def _pay_login_interest(g: GameWorld, ch: Character, reconnecting: bool) -> None:
    """Interest owed since the last payout, for one to three days. Reconnecting pays the bank's own rate; entering from
    the menu pays 2% (at most 7,500 a day), and says so even when that's nothing. (quirk: two rates)"""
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
    ch.send("Interest happened while you were away, {:d} times.\r\n@cBank Interest@D: @Y{}@n\r\n", days, add_commas(total))  # fmt: skip


def _login_notices(g: GameWorld, d: descriptor_data, reconnecting: bool) -> None:
    """Mail, the boards, the news and interest."""
    ch = nn(d.character)
    if has_mail(g, ch.idnum):
        if reconnecting:
            write_to_output(g, d, "You have mail waiting.\r\n")
        else:
            ch.send("\r\nYou have mail waiting.\r\n")
    board_login_notices(g, ch)
    if ch.lastpl < g.NEWSUPDATE:
        ch.send("\r\n@GThe NEWS file has been updated, type 'news {:d}' to see the latest entry or 'news list' to see available entries.@n\r\n", g.LASTNEWS)  # fmt: skip
    _pay_login_interest(g, ch, reconnecting)


# ---- Logging in to a character already in the game -------------------

# How d takes over a body already in the game.
_NONE, _RECONNECT, _USURP, _UNSWITCH = range(4)


def _close_other_connections(g: GameWorld, d: descriptor_data) -> tuple[Character | None, int]:
    """Disconnects every other connection controlling the character d logs in as, and returns the body d should take,
    if any (an immortal's that was switched away from, or one in use), and how."""
    target: Character | None = None
    how = _NONE
    id_ = nn(d.character).idnum
    for k in g.each_connection():
        if k is d:
            continue
        if k.original is not None and k.original.idnum == id_:
            # Original descriptor was switched, booting it and restoring normal body control.
            write_to_output(g, d, "\r\nMultiple login detected -- disconnecting.\r\n")
            k.connected = ConnectionState.CLOSE
            if target is None:
                target = k.original
                how = _UNSWITCH
            if k.character is not None:
                k.character.desc = None
            k.character = None
            k.original = None
        elif k.character is not None and k.character.idnum == id_ and k.original is not None:
            # Character taking over their own body, while an immortal was switched to it.
            CmdReturn.run(k.character)
        elif k.character is not None and k.character.idnum == id_:
            # Character taking over their own body.
            if target is None and k.connected == ConnectionState.PLAYING:
                write_to_output(g, k, "\r\nThis body has been usurped!\r\n")
                if k.snoop_by is not None:
                    k.snoop_by.snooping = d
                    d.snoop_by = k.snoop_by
                    k.snoop_by = None
                target = k.character
                how = _USURP
            k.character.desc = None
            k.character = None
            k.original = None
            write_to_output(g, k, "\r\nMultiple login detected -- disconnecting.\r\n")
            k.connected = ConnectionState.CLOSE
    return target, how


def _sweep_linkless_bodies(g: GameWorld, id_: int, target: Character | None, how: int) -> tuple[Character | None, int]:
    """Of the character's bodies left with no connection, keeps the first as the target if there's none yet, and
    extracts the rest (theoretically there are none)."""
    for ch in g.each_character():
        if ch.is_npc() or ch.idnum != id_ or ch.desc is not None or ch is target:
            continue
        if target is None:
            target = ch
            how = _RECONNECT
            continue
        # we've found a duplicate - blow him away, dumping his eq in limbo.
        if ch.in_room is not None:
            ch.leave()
        char_to_room(g, ch, room_vnum(1))
        ch.extract()
    return target, how


def _reconnected(g: GameWorld, d: descriptor_data) -> None:
    ch = nn(d.character)
    write_to_output(g, d, "Reconnecting.\r\n")
    _pay_player_count_rewards(g, _update_player_count(g))
    ch.time.logon = game_now(g)
    act(g, "$n has reconnected.", True, ch, None, None, act_target(act_to.room))
    mudlog(g, LogLevel.NORMAL, max(AdminLevel.MORTAL, ch.invis_level), True, "{} [{}] has reconnected.",
           ch.display_name(), d.host)  # fmt: skip
    ch.rp = d.acct.rpp
    _login_notices(g, d, True)


def _usurped(g: GameWorld, d: descriptor_data) -> None:
    ch = nn(d.character)
    write_to_output(g, d, "You take over your own body, already in use!\r\n")
    act(g, "$n suddenly keels over in pain, surrounded by a white aura...\r\n$n's body has been taken over by a new spirit!",
        True, ch, None, None, act_target(act_to.room))  # fmt: skip
    ch.rp = d.acct.rpp
    mudlog(g, LogLevel.NORMAL, max(AdminLevel.IMMORTAL, ch.invis_level), True,
           "{} has re-logged in ... disconnecting old socket.", ch.display_name())  # fmt: skip


def _unswitched(g: GameWorld, d: descriptor_data) -> None:
    ch = nn(d.character)
    write_to_output(g, d, "Reconnecting to unswitched char.")
    mudlog(g, LogLevel.NORMAL, max(AdminLevel.IMMORTAL, ch.invis_level), True, "{} [{}] has reconnected.",
           ch.display_name(), d.host)  # fmt: skip


def _perform_dupe_check(g: GameWorld, d: descriptor_data) -> bool:
    """Disconnects anyone else in the character d has logged in as. If its body is in the game, d takes it over and is
    playing: True. Otherwise False, and logging in goes on."""
    target, how = _close_other_connections(g, d)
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
    d.connected = ConnectionState.PLAYING
    if how == _RECONNECT:
        _reconnected(g, d)
    elif how == _USURP:
        _usurped(g, d)
    elif how == _UNSWITCH:
        _unswitched(g, d)
    return True


def _room_or_void(g: GameWorld, vnum: room_vnum | None) -> room_vnum:
    return nn(vnum) if room_of(g, vnum) is not None else room_vnum(0)


_PAYOUT_WHY = (
    "@D[@G+ 1 RPP@D] @cA total logon count within 4 of the highest has been achieved.@n\r\n",
    "@D[@G+ 2 RPP@D] @cThe total logon count has tied with the highest ever.@n\r\n",
    "@D[@G+ 3 RPP@D] @cA new logon count record has been achieved!@n\r\n",
)


def _payout(g: GameWorld, num: int) -> None:
    """RPP for everyone playing (not staff) not yet paid for this payout: 1 for a player count within 4 of the record,
    2 for tying it, 3 for a new one. A payout lasts a day, unless a better one comes."""
    if g.LASTPAYOUT == 0 or num > g.LASTPAYTYPE or game_now(g) >= g.LASTPAYOUT:
        g.LASTPAYOUT = game_now(g) + 86400
        g.LASTPAYTYPE = num
    rpp = min(num, 2) + 1
    for k in g.each_connection():
        ch = k.character
        if desc_is_playing(k) and ch is not None and ch.admlevel < AdminLevel.IMMORTAL and ch.rewtime < g.LASTPAYOUT:
            k.acct.rpp += rpp
            ch.rp = k.acct.rpp
            ch.trp = ch.trp + rpp
            save_account(k)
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


def _character_missing(g: GameWorld, d: descriptor_data) -> None:
    """The account's slot names a character with no player file: empty it."""
    empty_account_slots_named(d, d.loadplay)
    d.loadplay = ""
    save_account(d)
    enter_state(g, d, ConnectionState.UMENU)
    write_to_output(g, d, "Character missing. Emptying slot.\r\n")


def _new_character(g: GameWorld, d: descriptor_data) -> Character:
    ch = Character(g)
    clear_char(ch)
    ch.player_specials = player_special_data()
    ch.desc = d
    d.character = ch
    return ch


def _start_new_character(g: GameWorld, d: descriptor_data, name: str) -> None:
    """A new character in the empty slot chosen: on to creation."""
    # Check for multiple creations of a character.
    if not Valid_Name(g, name):
        write_to_output(g, d, "Invalid name, please try another.\r\nName: ")
        return
    ch = nn(d.character)
    ch.name = CAP(name)
    ch.rp = d.acct.rpp
    d.acct.slots[d.writenew - 1] = ch.name
    save_account(d)
    d.chargen = chargen_draft()
    enter_state(g, d, ConnectionState.QRACE)


def _remake_deleted_character(g: GameWorld, d: descriptor_data, name: str) -> None:
    """A deleted character's name: its old files go, so the new character doesn't get its equipment, and creation
    starts over."""
    player_i = get_ptable_by_name(g, name)
    if player_i >= 0:
        remove_player(g, player_i)
    # We get a false positive from the original deleted character.
    nn(d.character).free()
    d.character = None  # Valid_Name looks at every connection's character
    # Check for multiple creations...
    if not Valid_Name(g, name):
        write_to_output(g, d, "@YInvalid name@n, please try @Canother.@n\r\nName: ")
        return
    ch = _new_character(g, d)
    ch.name = CAP(name)
    # no place in the player index: the old one's emptied, and finishing creation makes a new one
    set_flag(ch, PrefFlag.COLOR, True)
    ch.rp = d.acct.rpp
    d.chargen = chargen_draft()
    enter_state(g, d, ConnectionState.QRACE)


def _log_in_character(g: GameWorld, d: descriptor_data) -> None:
    """An existing character loaded: refused for the site or the wizlock, put into its body if that's in the game, or
    on to the menu."""
    ch = nn(d.character)
    # undo it just in case they are set
    set_flag(ch, PlayerFlag.WRITING, False)
    set_flag(ch, PlayerFlag.MAILING, False)
    set_flag(ch, PlayerFlag.CRYO, False)
    set_flag(ch, AffFlag.GROUP, False)
    if isbanned(g, d.host) == Ban.SELECT and not has_flag(ch, PlayerFlag.SITEOK):
        write_to_output(g, d, "Sorry, this char has not been cleared for login from your site!\r\n")
        mudlog(
            g,
            LogLevel.NORMAL,
            AdminLevel.GOD,
            True,
            "Connection attempt for {} denied from {}",
            ch.display_name(),
            d.host,
        )
        d.connected = ConnectionState.CLOSE
        return
    if ch.total_level() < g.circle_restrict < 101:
        enter_state(g, d, ConnectionState.UMENU)
        write_to_output(
            g, d, str_format("The game is temporarily restricted to at least {:d} level.\r\n", g.circle_restrict)
        )
        mudlog(g, LogLevel.NORMAL, AdminLevel.GOD, True, "Request for character load denied for {} [{}] (wizlock)", ch.display_name(),
               d.host)  # fmt: skip
        return
    # check and make sure no other copies of this player are logged in
    if _perform_dupe_check(g, d):
        return
    d.idle_tics = 0
    write_to_output(g, d, str_format("\r\n{}\r\n{}", g.motd, g.config_info.operation.MENU))
    ch.rp = d.acct.rpp
    d.connected = ConnectionState.MENU


def _state_get_name(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """CON_GET_NAME: the name of a new character for an empty slot, or (after Return) the character in the slot
    chosen."""
    if d.character is not None:
        d.character.free()
        d.character = None
    ch = _new_character(g, d)
    set_flag(ch, PrefFlag.COLOR, True)
    if d.writenew > 0:
        if not arg:
            write_to_output(g, d, "Enter name: ")
            return
        d.loadplay = arg
    tmp_name = _acceptable_name(g, d.loadplay)
    if not tmp_name:
        write_to_output(g, d, "Invalid name, please try another.\r\nName: ")
        return
    player_i = load_char(g, tmp_name, ch)
    if player_i < 0:
        if d.writenew <= 0:
            _character_missing(g, d)
        else:  # player unknown -- make new character
            _start_new_character(g, d, tmp_name)
        return
    if d.writenew > 0:
        enter_state(g, d, ConnectionState.UMENU)
        write_to_output(g, d, "That character is already taken.\r\n")
        d.writenew = 0
        return
    ch.pfilepos = player_i
    if has_flag(ch, PlayerFlag.DELETED):
        _remake_deleted_character(g, d, tmp_name)
    else:
        _log_in_character(g, d)


def _state_name_cnfrm(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """CON_NAME_CNFRM: wait for conf. of new name"""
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
            write_to_output(g, d, "Sorry, new characters are not allowed from your site!\r\n")
            d.connected = ConnectionState.CLOSE
            return
        if g.circle_restrict:
            write_to_output(g, d, "Sorry, new players can't be created at the moment.\r\n")
            mudlog(
                g,
                LogLevel.NORMAL,
                AdminLevel.GOD,
                True,
                "Request for new char {} denied from [{}] (wizlock)",
                ch.name,
                d.host,
            )
            d.connected = ConnectionState.CLOSE
            return
        d.idle_tics = 0
        write_to_output(g, d, str_format("@MNew character.@n\r\nGive me a @gpassword@n for @C{}@n: ", ch.name))
        d.connected = ConnectionState.NEW_PASSWORD
    elif _first_char(arg) in ("n", "N"):
        write_to_output(g, d, "Okay, what IS it, then? ")
        ch.name = ""
        d.connected = ConnectionState.GET_NAME
    else:
        write_to_output(g, d, "Please type Yes or No: ")


def _state_get_user(g: GameWorld, d: descriptor_data, typed: str) -> None:
    """CON_GET_USER: the account's name."""
    if isbanned(g, d.host) is not Ban.NONE:
        write_to_output(g, d, "You have been banned. Have a nice day.\r\n")
        d.connected = ConnectionState.CLOSE
        return
    if not typed:
        write_to_output(g, d, "Enter your desired username or the username you have already made.\nUsername?\r\n")
        return
    if str_eq_nocase(typed, "index"):
        write_to_output(g, d, "Try again, username?\r\n")
        return
    arg = CAP(typed)
    if not Valid_Name(g, arg):
        write_to_output(g, d, "Invalid name. Username?\r\n")
        return
    if not all(("a" <= c <= "z") or ("A" <= c <= "Z") for c in arg):
        write_to_output(g, d, "Letters only: no spaces, numbers or punctuation. Username?\r\n")
        return
    if len(arg) < 3:
        write_to_output(g, d, "Name must at least be 3 characters long, username?\r\n")
        return
    if len(arg) > 10:
        write_to_output(g, d, "Name must be at most 10 characters long, username?\r\n")
        return
    if not readUserIndex(arg):
        if g.circle_restrict == 101:
            write_to_output(g, d, "The mud is locked for mortals at this time.\r\n")
            write_to_output(g, d, "Please check: www.advent-truth.com/forum for further details.\r\n")
            send_to_imm(g, str_format("{} rejected by wizlock", arg))
            d.connected = ConnectionState.CLOSE
        else:
            d.acct.user = arg
            write_to_output(g, d, str_format("You want you user name to be, {}?\r\n", d.acct.user))
            write_to_output(g, d, "Yes or no: \n")
            d.connected = ConnectionState.USER_CONF
    elif g.circle_restrict == 101:
        d.acct.user = arg
        userLoad(d, d.acct.user)
        if d.acct.level == 0:
            write_to_output(g, d, "The mud is locked for mortals at this time.\r\n")
            send_to_imm(g, str_format("{} rejected by wizlock", d.acct.user))
            d.connected = ConnectionState.CLOSE
        else:
            write_to_output(g, d, "Password: \r\n")
            send_to_imm(g, str_format("Username, {}, logging in.", arg))
            d.connected = ConnectionState.PASSWORD
    else:
        userLoad(d, arg)
        write_to_output(g, d, "Password: \r\n")
        send_to_imm(g, str_format("Username, {}, logging in.", arg))
        d.connected = ConnectionState.PASSWORD


def _state_user_conf(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """CON_USER_CONF: is that the account's name?"""
    if not arg:
        write_to_output(g, d, str_format("You want your user name to be, {}?\r\n", d.acct.user))
        write_to_output(g, d, "Yes or no: \n")
        return
    if str_eq_nocase(arg, "yes") or str_eq_nocase(arg, "y"):
        write_to_output(g, d, str_format("User Account, {}, created.\r\nEnter Email:\n", d.acct.user))
        write_to_output(g, d, "Remember your email must be valid and matching the example given.\n")
        write_to_output(g, d, "[Example: iovan@@advent-truth.com]\n")
        send_to_imm(g, str_format("Username, {}, creating.", CAP(d.acct.user)))
        d.connected = ConnectionState.GET_EMAIL
    elif str_eq_nocase(arg, "no") or str_eq_nocase(arg, "n"):
        d.acct.user = "Empty"
        write_to_output(g, d, "Enter Username: \n")
        d.connected = ConnectionState.GET_USER
    else:
        write_to_output(g, d, str_format("You want you user name to be, {}?\r\n", d.acct.user))
        write_to_output(g, d, "Yes or no: \n")


def _fits_user_file(value: str, max_length: int) -> bool:
    """Whether value can go in the account file as it is: not a comment line, short enough, and one word."""
    return not value.startswith("*") and len(value) <= max_length and " " not in value and "\t" not in value


def _state_get_email(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """CON_GET_EMAIL"""
    if readUserIndex(d.acct.user) and not arg:
        write_to_output(g, d, "Email, or M for menu?\r\n")
        return
    if not arg:
        write_to_output(g, d, "Email?\r\n")
        return
    if str_eq_nocase(arg, "M") and readUserIndex(d.acct.user):
        enter_state(g, d, ConnectionState.UMENU)
    elif ".com" not in arg and ".net" not in arg and ".org" not in arg:
        write_to_output(g, d, "Improper email format missing '.com' or '.net' or '.org'. Email?\r\n")
    elif not _fits_user_file(arg, MAX_EMAIL_LENGTH):
        write_to_output(g, d, str_format(
            "Emails can be at most {:d} characters, with no spaces, and can't start with '*'. Email?\r\n",
            MAX_EMAIL_LENGTH))  # fmt: skip
    elif readUserIndex(d.acct.user):
        d.acct.email = search_replace(arg, "@", "<AT>")
        save_account(d)
        enter_state(g, d, ConnectionState.UMENU)
    else:
        d.acct.email = search_replace(arg, "@", "<AT>")
        write_to_output(g, d, str_format("Your email is: {}\n", d.acct.email))
        write_to_output(g, d, "Password: \r\n")
        d.connected = ConnectionState.NEW_PASSWORD


def _state_newpasswd(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """CON_NEWPASSWD"""
    if readUserIndex(d.acct.user) and not arg:
        write_to_output(g, d, "Password, or M for menu?\r\n")
        return
    if not arg:
        write_to_output(g, d, "Password?\r\n")
        return
    if str_eq_nocase(arg, "M") and readUserIndex(d.acct.user):
        enter_state(g, d, ConnectionState.UMENU)
    elif len(arg) > MAX_PWD_LENGTH and readUserIndex(d.acct.user):
        write_to_output(g, d, "Password is too long. Password, or M for menu?\r\n")
    elif len(arg) > MAX_PWD_LENGTH:
        write_to_output(g, d, "Password is too long. Password?\r\n")
    elif not _fits_user_file(arg, MAX_PWD_LENGTH):
        write_to_output(g, d, str_format("Passwords can't contain spaces or start with '*'. Password{}?\r\n",
                                         ", or M for menu" if readUserIndex(d.acct.user) else ""))  # fmt: skip
    elif readUserIndex(d.acct.user):
        write_to_output(g, d, "Your password and user account have been fully saved.\r\n")
        d.acct.pass_ = arg
        save_account(d)
        enter_state(g, d, ConnectionState.UMENU)
    else:
        write_to_output(g, d, "Your password and user account have been fully saved.\r\n")
        d.acct.pass_ = arg
        userCreate(d)
        enter_state(g, d, ConnectionState.UMENU)


def _state_password(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """CON_PASSWORD"""
    if not arg:
        write_to_output(g, d, "Enter Password or Return:\r\n")
        write_to_output(g, d, "(Return will ask for a different username)\r\n")
        return
    if str_eq_nocase("return", arg):
        d.acct.user = "Empty"
        write_to_output(g, d, "Username?\r\n")
        d.connected = ConnectionState.GET_USER
        return
    if str_eq_nocase(d.acct.pass_, arg):
        for k in g.each_connection():
            if k is d or not k.acct.user or not d.acct.user:
                continue
            if str_eq_nocase(k.acct.user, d.acct.user):
                k.connected = (
                    ConnectionState.DISCONNECT if k.connected == ConnectionState.PLAYING else ConnectionState.CLOSE
                )
                write_to_output(g, k, "Your account has been usurped by someone who knows its password!@n")
        enter_state(g, d, ConnectionState.UMENU)
        return
    send_to_imm(g, str_format("Username, {}, password failure!", CAP(d.acct.user)))
    mud_log("{} BAD PASSWORD from [{}]", CAP(d.acct.user), d.host)
    d.bad_pws += 1
    if d.bad_pws >= g.config_info.operation.max_bad_pws:
        write_to_output(g, d, "Too many wrong passwords. Disconnecting.\r\n")
        mudlog(g, LogLevel.NORMAL, AdminLevel.GOD, True, "Disconnecting [{}] after {:d} wrong passwords (last tried for {}).", d.host,
               d.bad_pws, CAP(d.acct.user))  # fmt: skip
        d.connected = ConnectionState.CLOSE
        return
    write_to_output(g, d, "Password is wrong. Password or Return?\r\n")
    write_to_output(g, d, "(Return will ask for a different username)\r\n")


def _buy_slot(g: GameWorld, d: descriptor_data) -> None:
    """Account menu B: a fourth or fifth character slot for 15 RPP."""
    if d.acct.total not in (3, 4):
        userRead(g, d)
        write_to_output(g, d, "You can't have more than 5 character slots.\n")
    elif d.acct.rpp < 15:
        userRead(g, d)
        write_to_output(g, d, "You need at least 15 RPP to purchase a new character slot.\n")
    else:
        d.acct.rpp -= 15
        d.acct.total += 1
        save_account(d)
        userRead(g, d)
        write_to_output(g, d, "New slot purchased, -15 RPP.\n")


def _choose_slot(g: GameWorld, d: descriptor_data, n: int) -> None:
    """Account menu 1-5: create a character in an empty slot, or load the one in it."""
    if n < 1 or n > MAX_ACCOUNT_SLOTS:
        userRead(g, d)
        write_to_output(g, d, "That is not an option.\n")
        return
    if n > 3 and d.acct.total < n:
        userRead(g, d)
        write_to_output(g, d, str_format("You only have {:d} character slots avaialable!\r\n", d.acct.total))
        return
    name = d.acct.slots[n - 1]
    if str_eq_nocase(name, "Empty"):
        write_to_output(g, d, "Enter New Character Name: \n")
        d.writenew = n
        d.connected = ConnectionState.GET_NAME
    elif lockRead(name) and d.acct.level <= 0:
        write_to_output(g, d, "That character has been locked out for rule violations. Play another character.\n")
    else:
        write_to_output(g, d, str_format("Loading character, {}.\r\n***Press Return***\n", name))
        d.loadplay = name
        d.writenew = 0
        d.connected = ConnectionState.GET_NAME


def _option_quit(g: GameWorld, d: descriptor_data) -> None:
    write_to_output(g, d, "Thanks for visiting!\n")
    d.connected = ConnectionState.CLOSE


def _option_password(g: GameWorld, d: descriptor_data) -> None:
    write_to_output(g, d, "Enter New Password, or M for menu::\n")
    d.connected = ConnectionState.NEW_PASSWORD


def _option_customs(g: GameWorld, d: descriptor_data) -> None:
    write_to_output(g, d, "\n")
    customRead(g, d, 0, "")  # the name is only read for type 1
    write_to_output(g, d, "\r\n@n--Press Enter--\n@n")


def _option_email(g: GameWorld, d: descriptor_data) -> None:
    write_to_output(g, d, "Enter New Email, or M for menu:\n")
    d.connected = ConnectionState.GET_EMAIL


def _option_delete(g: GameWorld, d: descriptor_data) -> None:
    write_to_output(g, d, "Are you sure you want to delete your user file and all its characters? Yes or no:\n")
    d.connected = ConnectionState.DELETE_CONFIRM_1


# The account menu's options other than the slots, each a letter in either case.
_ACCOUNT_OPTIONS = (
    ("Q", _option_quit),
    ("P", _option_password),
    ("C", _option_customs),
    ("E", _option_email),
    ("D", _option_delete),
    ("B", _buy_slot),
)


def _state_umenu(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """CON_UMENU"""
    if not arg:
        userRead(g, d)
        return
    for key, choose in _ACCOUNT_OPTIONS:
        if str_eq_nocase(arg, key):
            choose(g, d)
            return
    _choose_slot(g, d, c_atol(arg))


def _state_rmotd(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """CON_RMOTD: read CR after printing motd"""
    write_to_output(g, d, g.config_info.operation.MENU)
    d.connected = ConnectionState.MENU


def _settle_entered_player(g: GameWorld, ch: Character) -> None:
    """Where a player entering from the menu ends up: if they were put in the Void or room 1, their saved room (the
    Void if it's gone), else room 300; otherwise they look around where they are."""
    here = ch.in_room
    low = here is None or here <= room_vnum(1)  # (none counts as below everything, as an empty optional does)
    if low and ch.load_room is not None:
        ch.leave()
        char_to_room(g, ch, _room_or_void(g, ch.load_room))
    elif low:
        ch.leave()
        char_to_room(g, ch, _room_or_void(g, room_vnum(300)))
    else:
        look_at_room(g, ch.in_room, ch, 0)


def _enter_game(g: GameWorld, d: descriptor_data) -> None:
    """Menu 1: into the game."""
    ch = nn(d.character)
    if lockRead(ch.display_name()) and d.acct.level <= 0:
        write_to_output(g, d, "That character has been locked out for rule violations. Play another character.\n")
        return
    load_result = enter_player_game(g, d)
    ch.send(g.config_info.operation.WELC_MESSG)
    act(g, "$n has entered the game.", True, ch, None, None, act_target(act_to.room))

    oldcount = _update_player_count(g)
    ch.time.logon = game_now(g)
    events.greet(ch, None)
    events.greet_remembered(ch)
    d.connected = ConnectionState.PLAYING
    _pay_player_count_rewards(g, oldcount)

    if ch.total_level() == 0:
        do_start(g, ch)
        ch.send(g.config_info.operation.START_MESSG)
    _settle_entered_player(g, ch)
    _login_notices(g, d, False)
    if ch.race is not Race.ANDROID:
        send_to_sense(g, 0, "You sense someone appear suddenly", ch)
        blip = str_format("@D[@GBlip@D]@Y {}\r\n@RSomeone has suddenly entered your scouter detection range!@n.",
                          add_commas(ch.current_power_level()))  # fmt: skip
        send_to_scouter(g, blip, ch, 0, 0)
    if load_result == 2:  # rented items lost
        ch.send(
            "\r\n\007You could not afford your rent!\r\nYour possesions have been donated to the Salvation Army!\r\n"
        )
    d.has_prompt = False
    # We've updated to 3.1 - some bits might be set wrongly:
    set_flag(ch, PrefFlag.BUILDWALK, False)
    if ch.equipment[WearSlot.WIELD] is None and has_flag(ch, PlayerFlag.THANDW):
        set_flag(ch, PlayerFlag.THANDW, False)


def _state_menu(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """CON_MENU: get selection from main menu"""
    c = _first_char(arg)
    ch = nn(d.character)
    if c == "0":
        write_to_output(g, d, "Goodbye.\r\n")
        d.connected = ConnectionState.CLOSE
    elif c == "1":
        _enter_game(g, d)
    elif c == "2":
        if ch.description:
            write_to_output(g, d, str_format("Current description:\r\n{}", ch.description))
        write_to_output(g, d, "Enter the new text you'd like others to see when they look at you.\r\n")
        send_editor_help(g, d)
        string_edit_begin(d, text_slot(ch, "description"), EXDSCR_LENGTH)
        d.connected = ConnectionState.EXDESC
    elif c == "3":
        enter_state(g, d, ConnectionState.UMENU)
    elif c == "4":
        write_to_output(
            g,
            d,
            '\r\nYOU ARE ABOUT TO DELETE THIS CHARACTER PERMANENTLY.\r\nARE YOU ABSOLUTELY SURE?\r\n\r\nPlease type "yes" to confirm: ',
        )
        d.connected = ConnectionState.DELETE_CONFIRM_2
    else:
        write_to_output(
            g, d, str_format("\r\nThat's not a menu choice!\r\n{}\r\n{}", g.motd, g.config_info.operation.MENU)
        )


def _state_delcnf1(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """CON_DELCNF1"""
    if arg in ("yes", "YES"):
        write_to_output(g, d, "Your user and character files have been deleted. Good bye.\n")
        userDelete(g, d)
        d.connected = ConnectionState.CLOSE
    elif arg in ("no", "NO"):
        enter_state(g, d, ConnectionState.UMENU)
        write_to_output(g, d, "Nothing was deleted. Phew.\n")
    else:
        write_to_output(g, d, "Clearly type yes or no. Yes to delete and no to return to the menu.\nYes or no:\n")


def _refund_deleted_character(g: GameWorld, d: descriptor_data) -> None:
    """RPP back for a deleted character: 2 for every 10 levels, once past level 19 (past 40 for the races that level
    free that far; none for the restricted races), and the race's own refund past level 1."""
    ch = nn(d.character)
    level = ch.total_level()
    cheap = ch.is_cheap_race()
    if (level > 40) if cheap else (level > 19 and not ch.is_restricted_race()):
        refund = level // 10 * 2
        write_to_output(
            g, d, str_format("@D[@g{:d} RPP refunded to your account for your character's levels.@D]@n\r\n", refund)
        )
        d.acct.rpp += refund
    if cheap and level <= 40:
        write_to_output(
            g, d, "@D[@gSince your race doesn't cost RPP to level before 40 you are refunded 0 RPP.@D]@n\r\n"
        )
    refund = race_rpp_refund(ch.race)
    if refund and level > 1:
        write_to_output(g, d, str_format("@D[@g{:d} RPP refunded to your account for your {} character.@D]@n\r\n", refund,
                                         ch.true_race_name()))  # fmt: skip
        d.acct.rpp += refund


def _state_delcnf2(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """CON_DELCNF2"""
    ch = nn(d.character)
    if arg in ("yes", "YES"):
        if has_flag(ch, PlayerFlag.FROZEN):
            write_to_output(g, d, "You try to kill yourself, but the ice stops you.\r\nCharacter not deleted.\r\n\r\n")
            d.connected = ConnectionState.CLOSE
            return
        if ch.admlevel < AdminLevel.GREATER_GOD:
            set_flag(ch, PlayerFlag.DELETED, True)
        save_char(g, ch)
        Crash_delete_file(ch.display_name())
        # If the selfdelete_fastwipe flag is set (in config.c), remove all the player's immediately
        if selfdelete_fastwipe:
            player_i = get_ptable_by_name(g, ch.display_name())
            if player_i >= 0:
                g.player_table[player_i].flags = g.player_table[player_i].flags.with_flag(PindexFlag.SELFDELETE, True)
                remove_player(g, player_i)
        delete_aliases(ch.display_name())
        delete_saved(ch.display_name())
        delete_inv_backup(ch)
        write_to_output(g, d, str_format("Character '{}' deleted!\r\n", ch.display_name()))
        _refund_deleted_character(g, d)
        mudlog(g, LogLevel.NORMAL, AdminLevel.GOD, True, "User {} has deleted character {} (lev {:d}).", d.acct.user,
               ch.display_name(), ch.total_level())  # fmt: skip
        empty_account_slots_named(d, ch.display_name())
        save_account(d)
        enter_state(g, d, ConnectionState.UMENU)
        return
    write_to_output(g, d, str_format("\r\nCharacter not deleted.\r\n{}\r\n{}", g.motd, g.config_info.operation.MENU))
    d.connected = ConnectionState.MENU


_LOGIN_STATES = (
    con_state(ConnectionState.GET_NAME, _state_get_name),
    con_state(ConnectionState.CONFIRM_NAME, _state_name_cnfrm),
    con_state(ConnectionState.GET_USER, _state_get_user),
    con_state(ConnectionState.USER_CONF, _state_user_conf),
    con_state(ConnectionState.GET_EMAIL, _state_get_email),
    con_state(ConnectionState.NEW_PASSWORD, _state_newpasswd),
    con_state(ConnectionState.PASSWORD, _state_password),
    con_state(ConnectionState.UMENU, _state_umenu, userRead),
    con_state(ConnectionState.READ_MOTD, _state_rmotd),
    con_state(ConnectionState.MENU, _state_menu),
    con_state(ConnectionState.DELETE_CONFIRM_1, _state_delcnf1),
    con_state(ConnectionState.DELETE_CONFIRM_2, _state_delcnf2),
)

# The editors' states (P7)
_OLC_STATES = (ConnectionState.OEDIT, ConnectionState.IEDIT, ConnectionState.ZEDIT, ConnectionState.SEDIT, ConnectionState.MEDIT, ConnectionState.REDIT, ConnectionState.CEDIT, ConnectionState.AEDIT, ConnectionState.TRIGEDIT,
               ConnectionState.ASSEDIT, ConnectionState.GEDIT, ConnectionState.HEDIT, ConnectionState.HSEDIT)  # fmt: skip


def _olc_parse(g: GameWorld, d: descriptor_data, arg: str) -> None:
    olc_parse(g, d, arg)


def _pobj_parse(g: GameWorld, d: descriptor_data, arg: str) -> None:
    pobj_edit_parse(g, d, arg)


# The equipment order's menus: answered by context help first, as the editors' are
_POBJ_STATE = con_state(ConnectionState.PLAYER_OBJECT, _pobj_parse, None, True)


def _find_state(state: ConnectionState) -> con_state | None:
    """The state's row: the editors', then the login menus', then character creation's."""
    if state == ConnectionState.PLAYER_OBJECT:
        return _POBJ_STATE
    if state in _OLC_STATES:
        return con_state(state, _olc_parse, None, True)
    found = next((s for s in _LOGIN_STATES if s.state == state), None)
    if found is None:
        found = next((s for s in CHARGEN_STATES if s.state == state), None)
    return found


def enter_state(g: GameWorld, d: descriptor_data, state: ConnectionState) -> None:
    d.connected = state
    s = _find_state(state)
    if s is not None and s.prompt is not None:
        s.prompt(g, d)  # type: ignore[operator]


def nanny(g: GameWorld, d: descriptor_data, line: str) -> None:
    """Runs a line of input from a connection that isn't playing, by its state's handler."""
    # as long as the input buffer it once went through holds, and up to a '\0', where the C string it was ended
    arg = skip_spaces(line)[: MAX_INPUT_LENGTH - 1]
    arg = arg.split("\0", 1)[0]

    if d.character is None:
        _new_character(g, d)

    s = _find_state(d.connected)
    if s is not None:
        # send context-sensitive help if need be
        if s.olc and context_help(g, d, arg):
            return
        s.parse(g, d, arg)  # type: ignore[operator]
        return

    # It's possible, if enough pulses are missed, to kick someone off while they are at the password prompt. We'll just
    # defer to let the game_loop() axe them.
    if d.connected == ConnectionState.CLOSE:
        return
    mud_log("SYSERR: Nanny: illegal state of con'ness ({:d}) for '{}'; closing connection.", d.connected.id,
            d.character.display_name() if d.character is not None else "<unknown>")  # fmt: skip
    d.connected = ConnectionState.DISCONNECT  # Safest to do.

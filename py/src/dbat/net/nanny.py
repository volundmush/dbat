"""Logging in and entering the game, as libs/dbat/src/net/nanny.cpp: the account and character menus a connection goes
through before it plays, and entering the game. (Character creation's states are chargen's.)"""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dbat.commands.command import acmd
from dbat.commands.informative.look import look_at_room
from dbat.commands.informative.rp import introCreate, readIntro
from dbat.consts import (
    ADMLVL_GOD,
    ADMLVL_GRGOD,
    ADMLVL_IMMORT,
    ADMLVL_NONE,
    BAN_NEW,
    BAN_SELECT,
    CON_AEDIT,
    CON_ASSEDIT,
    CON_CEDIT,
    CON_CLOSE,
    CON_DELCNF1,
    CON_DELCNF2,
    CON_DISCONNECT,
    CON_EXDESC,
    CON_GEDIT,
    CON_GET_EMAIL,
    CON_GET_NAME,
    CON_GET_USER,
    CON_HEDIT,
    CON_HSEDIT,
    CON_IEDIT,
    CON_MEDIT,
    CON_MENU,
    CON_NAME_CNFRM,
    CON_NEWPASSWD,
    CON_OEDIT,
    CON_PASSWORD,
    CON_PLAYING,
    CON_POBJ,
    CON_QRACE,
    CON_REDIT,
    CON_RMOTD,
    CON_SEDIT,
    CON_TRIGEDIT,
    CON_UMENU,
    CON_USER_CONF,
    CON_ZEDIT,
    CUSTOME_FILE,
    EXDSCR_LENGTH,
    HUNGER,
    LOG_NRM,
    MAX_ACCOUNT_SLOTS,
    MAX_INPUT_LENGTH,
    MAX_NAME_LENGTH,
    MAX_PWD_LENGTH,
    SKILL_FOCUS,
    SKILL_TAILWHIP,
    SKILL_TELEPATHY,
    WEAR_WIELD1,
    act_to,
    aff_flag,
    pindex_flag,
    player_flag,
    pref_flag,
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
from dbat.dg.dg_handler import delete_variables
from dbat.dg.dg_lookup import char_register
from dbat.dg.dg_triggers import greet_memory_mtrigger, greet_mtrigger
from dbat.entities.accessors import (
    char_get_admlevel,
    char_get_alias,
    char_get_bank_gold,
    char_get_conditions,
    char_get_ddesc,
    char_get_idnum,
    char_get_invis_level,
    char_get_lastint,
    char_get_lastpl,
    char_get_load_room,
    char_get_master,
    char_get_rewtime,
    char_get_trp,
    char_set_alias,
    char_set_bank_gold,
    char_set_conditions,
    char_set_invis_level,
    char_set_lastint,
    char_set_rewtime,
    char_set_rp,
    char_set_time_logon,
    char_set_trp,
)
from dbat.entities.character_utils import (
    add_follower,
    char_aff_flagged,
    char_aff_set,
    char_get_bank_interest,
    char_get_level,
    char_get_name,
    char_get_skill,
    char_get_speedcalc,
    char_has_genome,
    char_is_android,
    char_is_bio,
    char_is_cheap_race,
    char_is_hoshijin,
    char_is_icer,
    char_is_mutant,
    char_is_namek,
    char_is_npc,
    char_is_restricted_race,
    char_moon_ok,
    char_plr_flagged,
    char_plr_set,
    char_prf_set,
    char_set_skills_base,
    char_true_race_name,
    circle_follow,
    getCurPL,
    read_sense_memory,
    send_to_char,
    send_to_imm,
    senseCreate,
)
from dbat.entities.characters import clear_char, desc_is_playing, reset_char
from dbat.entities.extract import extract_char, free_char
from dbat.entities.game_world import game_now
from dbat.entities.iterate import each_char, each_desc
from dbat.entities.relocate import char_from_room, char_to_room
from dbat.entities.room_utils import room_of
from dbat.io.reader import c_atol
from dbat.io.writer import text_writer
from dbat.net.accounts import empty_account_slots_named, save_account, userCreate, userDelete, userLoad, userRead
from dbat.net.messages import act, act_target
from dbat.net.output import write_to_output
from dbat.olc.improved_edit import send_editor_help
from dbat.structs import GameWorld, char_data, chargen_draft, con_state, descriptor_data, player_special_data
from dbat.systems.broadcast import send_to_scouter, send_to_sense
from dbat.systems.class_ import do_start
from dbat.systems.races import race_rpp_refund, racial_body_parts
from dbat.systems.weather import oozaru_revert, oozaru_transform, star_phase
from dbat.util.args import is_fill_word, is_reserved_word, skip_spaces
from dbat.util.cint import cdiv, int32, nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log, mudlog
from dbat.util.rng import rand_number
from dbat.util.stringutils import CAP, add_commas, search_replace, str_eq_nocase
from dbat.vnum import room_vnum
lazy from dbat.db.context_help import context_help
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


def start_room(g: GameWorld, ch: char_data) -> room_vnum:
    load_room = char_get_load_room(g, ch)
    rooms = g.config_info.room_nums
    # If char was saved with NOWHERE, or the room is gone...
    if room_of(g, load_room) is None:
        load_room = rooms.immort_start_room if ch.admlevel else rooms.mortal_start_room
    if char_plr_flagged(ch, player_flag.frozen):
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
    char_register(g, ch)
    char_to_room(g, ch, load_room)
    load_result = Crash_load(g, ch)
    assert ch.player_specials is not None
    ch.player_specials.host = d.host
    read_saved_vars(ch)
    for check in each_char(g):
        if (
            char_get_master(g, check) is None
            and char_is_npc(check)
            and check.master_id == ch.idnum
            and char_aff_flagged(check, aff_flag.charm)
            and not circle_follow(g, check, ch)
        ):
            add_follower(g, check, ch)
    save_char(g, ch)
    return load_result


_REGROWN = ((player_flag.rarm, 0), (player_flag.larm, 1), (player_flag.lleg, 3), (player_flag.rleg, 2))


def reset_session_state(g: GameWorld, ch: char_data) -> None:
    """What doesn't last from one session to the next: healed limbs, combat and transient states."""
    for flag, limb in _REGROWN:
        if char_plr_flagged(ch, flag):
            ch.limb_condition[limb] = 100
            char_plr_set(ch, flag, False)
    ch.combine = -1
    ch.sleeptime = 8
    ch.foodr = 2
    ch.altitude = 1 if char_aff_flagged(ch, aff_flag.flying) else 0
    for aff in (aff_flag.position, aff_flag.sanctuary, aff_flag.zanzoken):
        if char_aff_flagged(ch, aff):
            char_aff_set(ch, aff, False)
    if char_plr_flagged(ch, player_flag.knocked):
        char_plr_set(ch, player_flag.knocked, False)
    if char_is_android(ch) and not char_aff_flagged(ch, aff_flag.infravision):
        char_aff_set(ch, aff_flag.infravision, True)
    ch.absorbing_uid = 0
    ch.absorbby_uid = 0
    ch.sits_uid = 0
    ch.blocked_uid = 0
    ch.blocks_uid = 0
    ch.overf = False
    ch.spam = 0
    ch.rage_meter = 0
    if not ch.affected and char_aff_flagged(ch, aff_flag.healglow):
        char_aff_set(ch, aff_flag.healglow, False)
    ch.speedboost = int(char_get_speedcalc(g, ch) * 0.5) if char_aff_flagged(ch, aff_flag.hayasa) else 0
    if ch.trp < ch.rp:
        ch.trp = ch.rp
    if char_is_namek(ch) and char_get_conditions(g, ch, HUNGER) >= 0:
        char_set_conditions(g, ch, HUNGER, -1)
    if char_plr_flagged(ch, player_flag.healt):
        char_plr_set(ch, player_flag.healt, False)


def apply_race(g: GameWorld, ch: char_data) -> None:
    """What the race brings with it: the moon's and the stars' forms, and the skills it starts with."""
    if char_moon_ok(g, ch):
        oozaru_transform(g, ch)
    else:
        oozaru_revert(g, ch)
    if char_is_hoshijin(ch):
        day = g.time_info.day
        star_phase(g, ch, 1 if day <= 14 else 2 if day <= 21 else 0)

    if char_is_icer(ch) and not char_get_skill(ch, SKILL_TAILWHIP):
        char_set_skills_base(ch, SKILL_TAILWHIP, rand_number(g, 20, 30))
    elif not char_is_icer(ch) and char_get_skill(ch, SKILL_TAILWHIP):
        char_set_skills_base(ch, SKILL_TAILWHIP, 0)
    if char_is_mutant(ch) and char_has_genome(ch, 9) and not char_get_skill(ch, SKILL_TELEPATHY):
        char_set_skills_base(ch, SKILL_TELEPATHY, 50)
    if (
        char_is_bio(ch)
        and char_has_genome(ch, 7)
        and not char_get_skill(ch, SKILL_TELEPATHY)
        and not char_get_skill(ch, SKILL_FOCUS)
    ):
        char_set_skills_base(ch, SKILL_TELEPATHY, 30)
        char_set_skills_base(ch, SKILL_FOCUS, 30)


def enter_player_game(g: GameWorld, d: descriptor_data) -> int:
    """d's character into the game: placed, their objects and variables loaded; Crash_load()'s result."""
    ch = d.character
    assert ch is not None
    reset_char(g, ch)
    read_aliases(g, ch)
    racial_body_parts(ch)
    if char_plr_flagged(ch, player_flag.invstart):
        char_set_invis_level(g, ch, char_get_level(ch))

    load_result = place_player(g, d)
    if not d.acct.customfile:
        customCreate(d)
        save_account(d)
    reset_session_state(g, ch)

    if readIntro(ch, ch) == 2:
        introCreate(ch)
    if read_sense_memory(g, ch, ch) == 2:
        senseCreate(ch)
    if ch.admlevel > 0:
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
    for kd in each_desc(g):
        if kd.character is None:
            continue
        if not char_is_npc(kd.character) and char_get_level(kd.character) > 3:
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


def _pay_login_interest(g: GameWorld, ch: char_data, reconnecting: bool) -> None:
    """Interest owed since the last payout, for one to three days. Reconnecting pays the bank's own rate; entering from
    the menu pays 2% (at most 7,500 a day), and says so even when that's nothing. (quirk: two rates)"""
    if g.LASTINTEREST == 0 or char_get_lastint(ch) >= g.LASTINTEREST:
        return
    diff = int32(g.LASTINTEREST - char_get_lastint(ch))
    days = max(1, min(3, cdiv(diff, 86400)))
    char_set_lastint(ch, g.LASTINTEREST)
    if reconnecting:
        per_day = char_get_bank_interest(ch)
        if not per_day:
            return
    else:
        if char_get_bank_gold(ch) <= 0:
            return
        per_day = min(7500, cdiv(char_get_bank_gold(ch), 100) * 2)
    total = int32(per_day * days)
    char_set_bank_gold(ch, char_get_bank_gold(ch) + total)
    send_to_char(g, ch, "Interest happened while you were away, {:d} times.\r\n@cBank Interest@D: @Y{}@n\r\n", days,
                 add_commas(total))  # fmt: skip


def _login_notices(g: GameWorld, d: descriptor_data, reconnecting: bool) -> None:
    """Mail, the boards, the news and interest."""
    ch = nn(d.character)
    if has_mail(g, char_get_idnum(ch)):
        if reconnecting:
            write_to_output(g, d, "You have mail waiting.\r\n")
        else:
            send_to_char(g, ch, "\r\nYou have mail waiting.\r\n")
    board_login_notices(g, ch)
    if char_get_lastpl(ch) < g.NEWSUPDATE:
        send_to_char(g, ch, "\r\n@GThe NEWS file has been updated, type 'news {:d}' to see the latest entry or 'news list' to see available entries.@n\r\n",
                     g.LASTNEWS)  # fmt: skip
    _pay_login_interest(g, ch, reconnecting)


# ---- Logging in to a character already in the game -------------------

# How d takes over a body already in the game.
_NONE, _RECONNECT, _USURP, _UNSWITCH = range(4)


def _close_other_connections(g: GameWorld, d: descriptor_data) -> tuple[char_data | None, int]:
    """Disconnects every other connection controlling the character d logs in as, and returns the body d should take,
    if any (an immortal's that was switched away from, or one in use), and how."""
    target: char_data | None = None
    how = _NONE
    id_ = char_get_idnum(nn(d.character))
    for k in each_desc(g):
        if k is d:
            continue
        if k.original is not None and char_get_idnum(k.original) == id_:
            # Original descriptor was switched, booting it and restoring normal body control.
            write_to_output(g, d, "\r\nMultiple login detected -- disconnecting.\r\n")
            k.connected = CON_CLOSE
            if target is None:
                target = k.original
                how = _UNSWITCH
            if k.character is not None:
                k.character.desc = None
            k.character = None
            k.original = None
        elif k.character is not None and char_get_idnum(k.character) == id_ and k.original is not None:
            # Character taking over their own body, while an immortal was switched to it.
            acmd("do_return")(g, k.character, "", 0, 0)
        elif k.character is not None and char_get_idnum(k.character) == id_:
            # Character taking over their own body.
            if target is None and k.connected == CON_PLAYING:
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
            k.connected = CON_CLOSE
    return target, how


def _sweep_linkless_bodies(g: GameWorld, id_: int, target: char_data | None, how: int) -> tuple[char_data | None, int]:
    """Of the character's bodies left with no connection, keeps the first as the target if there's none yet, and
    extracts the rest (theoretically there are none)."""
    for ch in each_char(g):
        if char_is_npc(ch) or char_get_idnum(ch) != id_ or ch.desc is not None or ch is target:
            continue
        if target is None:
            target = ch
            how = _RECONNECT
            continue
        # we've found a duplicate - blow him away, dumping his eq in limbo.
        if ch.in_room is not None:
            char_from_room(g, ch)
        char_to_room(g, ch, room_vnum(1))
        extract_char(g, ch)
    return target, how


def _reconnected(g: GameWorld, d: descriptor_data) -> None:
    ch = nn(d.character)
    write_to_output(g, d, "Reconnecting.\r\n")
    _pay_player_count_rewards(g, _update_player_count(g))
    char_set_time_logon(ch, game_now(g))
    act(g, "$n has reconnected.", True, ch, None, None, act_target(act_to.room))
    mudlog(g, LOG_NRM, max(ADMLVL_NONE, char_get_invis_level(g, ch)), True, "{} [{}] has reconnected.",
           char_get_name(ch), d.host)  # fmt: skip
    char_set_rp(ch, d.acct.rpp)
    _login_notices(g, d, True)


def _usurped(g: GameWorld, d: descriptor_data) -> None:
    ch = nn(d.character)
    write_to_output(g, d, "You take over your own body, already in use!\r\n")
    act(g, "$n suddenly keels over in pain, surrounded by a white aura...\r\n$n's body has been taken over by a new spirit!",
        True, ch, None, None, act_target(act_to.room))  # fmt: skip
    char_set_rp(ch, d.acct.rpp)
    mudlog(g, LOG_NRM, max(ADMLVL_IMMORT, char_get_invis_level(g, ch)), True,
           "{} has re-logged in ... disconnecting old socket.", char_get_name(ch))  # fmt: skip


def _unswitched(g: GameWorld, d: descriptor_data) -> None:
    ch = nn(d.character)
    write_to_output(g, d, "Reconnecting to unswitched char.")
    mudlog(g, LOG_NRM, max(ADMLVL_IMMORT, char_get_invis_level(g, ch)), True, "{} [{}] has reconnected.",
           char_get_name(ch), d.host)  # fmt: skip


def _perform_dupe_check(g: GameWorld, d: descriptor_data) -> bool:
    """Disconnects anyone else in the character d has logged in as. If its body is in the game, d takes it over and is
    playing: True. Otherwise False, and logging in goes on."""
    target, how = _close_other_connections(g, d)
    target, how = _sweep_linkless_bodies(g, char_get_idnum(nn(d.character)), target, how)
    if target is None:
        return False
    free_char(g, nn(d.character))  # get rid of the old char
    d.character = target
    target.desc = d
    d.original = None
    target.timer = 0
    char_plr_set(target, player_flag.mailing, False)
    char_plr_set(target, player_flag.writing, False)
    char_aff_set(target, aff_flag.group, False)
    d.connected = CON_PLAYING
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
    for k in each_desc(g):
        ch = k.character
        if desc_is_playing(k) and ch is not None and char_get_admlevel(ch) <= 0 and char_get_rewtime(ch) < g.LASTPAYOUT:
            k.acct.rpp += rpp
            char_set_rp(ch, k.acct.rpp)
            char_set_trp(ch, char_get_trp(ch) + rpp)
            save_account(k)
            send_to_char(g, ch, _PAYOUT_WHY[rpp - 1])
            char_set_rewtime(ch, g.LASTPAYOUT)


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
    enter_state(g, d, CON_UMENU)
    write_to_output(g, d, "Character missing. Emptying slot.\r\n")


def _new_character(g: GameWorld, d: descriptor_data) -> char_data:
    ch = char_data()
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
    char_set_alias(ch, CAP(name))
    char_set_rp(ch, d.acct.rpp)
    d.acct.slots[d.writenew - 1] = char_get_alias(ch)
    save_account(d)
    d.chargen = chargen_draft()
    enter_state(g, d, CON_QRACE)


def _remake_deleted_character(g: GameWorld, d: descriptor_data, name: str) -> None:
    """A deleted character's name: its old files go, so the new character doesn't get its equipment, and creation
    starts over."""
    player_i = get_ptable_by_name(g, name)
    if player_i >= 0:
        remove_player(g, player_i)
    # We get a false positive from the original deleted character.
    free_char(g, nn(d.character))
    d.character = None  # Valid_Name looks at every connection's character
    # Check for multiple creations...
    if not Valid_Name(g, name):
        write_to_output(g, d, "@YInvalid name@n, please try @Canother.@n\r\nName: ")
        return
    ch = _new_character(g, d)
    char_set_alias(ch, CAP(name))
    # no place in the player index: the old one's emptied, and finishing creation makes a new one
    char_prf_set(g, ch, pref_flag.color, True)
    char_set_rp(ch, d.acct.rpp)
    d.chargen = chargen_draft()
    enter_state(g, d, CON_QRACE)


def _log_in_character(g: GameWorld, d: descriptor_data) -> None:
    """An existing character loaded: refused for the site or the wizlock, put into its body if that's in the game, or
    on to the menu."""
    ch = nn(d.character)
    # undo it just in case they are set
    char_plr_set(ch, player_flag.writing, False)
    char_plr_set(ch, player_flag.mailing, False)
    char_plr_set(ch, player_flag.cryo, False)
    char_aff_set(ch, aff_flag.group, False)
    if isbanned(g, d.host) == BAN_SELECT and not char_plr_flagged(ch, player_flag.siteok):
        write_to_output(g, d, "Sorry, this char has not been cleared for login from your site!\r\n")
        mudlog(g, LOG_NRM, ADMLVL_GOD, True, "Connection attempt for {} denied from {}", char_get_name(ch), d.host)
        d.connected = CON_CLOSE
        return
    if char_get_level(ch) < g.circle_restrict < 101:
        enter_state(g, d, CON_UMENU)
        write_to_output(
            g, d, str_format("The game is temporarily restricted to at least {:d} level.\r\n", g.circle_restrict)
        )
        mudlog(g, LOG_NRM, ADMLVL_GOD, True, "Request for character load denied for {} [{}] (wizlock)", char_get_name(ch),
               d.host)  # fmt: skip
        return
    # check and make sure no other copies of this player are logged in
    if _perform_dupe_check(g, d):
        return
    d.idle_tics = 0
    write_to_output(g, d, str_format("\r\n{}\r\n{}", g.motd, g.config_info.operation.MENU))
    char_set_rp(ch, d.acct.rpp)
    d.connected = CON_MENU


def _state_get_name(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """CON_GET_NAME: the name of a new character for an empty slot, or (after Return) the character in the slot
    chosen."""
    if d.character is not None:
        free_char(g, d.character)
        d.character = None
    ch = _new_character(g, d)
    char_prf_set(g, ch, pref_flag.color, True)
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
        enter_state(g, d, CON_UMENU)
        write_to_output(g, d, "That character is already taken.\r\n")
        d.writenew = 0
        return
    ch.pfilepos = player_i
    if char_plr_flagged(ch, player_flag.deleted):
        _remake_deleted_character(g, d, tmp_name)
    else:
        _log_in_character(g, d)


def _state_name_cnfrm(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """CON_NAME_CNFRM: wait for conf. of new name"""
    ch = nn(d.character)
    if _first_char(arg).upper() == "Y":
        if isbanned(g, d.host) >= BAN_NEW:
            mudlog(g, LOG_NRM, ADMLVL_GOD, True, "Request for new char {} denied from [{}] (siteban)", ch.name, d.host)
            write_to_output(g, d, "Sorry, new characters are not allowed from your site!\r\n")
            d.connected = CON_CLOSE
            return
        if g.circle_restrict:
            write_to_output(g, d, "Sorry, new players can't be created at the moment.\r\n")
            mudlog(g, LOG_NRM, ADMLVL_GOD, True, "Request for new char {} denied from [{}] (wizlock)", ch.name, d.host)
            d.connected = CON_CLOSE
            return
        d.idle_tics = 0
        write_to_output(g, d, str_format("@MNew character.@n\r\nGive me a @gpassword@n for @C{}@n: ", ch.name))
        d.connected = CON_NEWPASSWD
    elif _first_char(arg) in ("n", "N"):
        write_to_output(g, d, "Okay, what IS it, then? ")
        char_set_alias(ch, "")
        d.connected = CON_GET_NAME
    else:
        write_to_output(g, d, "Please type Yes or No: ")


def _state_get_user(g: GameWorld, d: descriptor_data, typed: str) -> None:
    """CON_GET_USER: the account's name."""
    if isbanned(g, d.host):
        write_to_output(g, d, "You have been banned. Have a nice day.\r\n")
        d.connected = CON_CLOSE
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
            d.connected = CON_CLOSE
        else:
            d.acct.user = arg
            write_to_output(g, d, str_format("You want you user name to be, {}?\r\n", d.acct.user))
            write_to_output(g, d, "Yes or no: \n")
            d.connected = CON_USER_CONF
    elif g.circle_restrict == 101:
        d.acct.user = arg
        userLoad(d, d.acct.user)
        if d.acct.level == 0:
            write_to_output(g, d, "The mud is locked for mortals at this time.\r\n")
            send_to_imm(g, str_format("{} rejected by wizlock", d.acct.user))
            d.connected = CON_CLOSE
        else:
            write_to_output(g, d, "Password: \r\n")
            send_to_imm(g, str_format("Username, {}, logging in.", arg))
            d.connected = CON_PASSWORD
    else:
        userLoad(d, arg)
        write_to_output(g, d, "Password: \r\n")
        send_to_imm(g, str_format("Username, {}, logging in.", arg))
        d.connected = CON_PASSWORD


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
        d.connected = CON_GET_EMAIL
    elif str_eq_nocase(arg, "no") or str_eq_nocase(arg, "n"):
        d.acct.user = "Empty"
        write_to_output(g, d, "Enter Username: \n")
        d.connected = CON_GET_USER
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
        enter_state(g, d, CON_UMENU)
    elif ".com" not in arg and ".net" not in arg and ".org" not in arg:
        write_to_output(g, d, "Improper email format missing '.com' or '.net' or '.org'. Email?\r\n")
    elif not _fits_user_file(arg, MAX_EMAIL_LENGTH):
        write_to_output(g, d, str_format(
            "Emails can be at most {:d} characters, with no spaces, and can't start with '*'. Email?\r\n",
            MAX_EMAIL_LENGTH))  # fmt: skip
    elif readUserIndex(d.acct.user):
        d.acct.email = search_replace(arg, "@", "<AT>")
        save_account(d)
        enter_state(g, d, CON_UMENU)
    else:
        d.acct.email = search_replace(arg, "@", "<AT>")
        write_to_output(g, d, str_format("Your email is: {}\n", d.acct.email))
        write_to_output(g, d, "Password: \r\n")
        d.connected = CON_NEWPASSWD


def _state_newpasswd(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """CON_NEWPASSWD"""
    if readUserIndex(d.acct.user) and not arg:
        write_to_output(g, d, "Password, or M for menu?\r\n")
        return
    if not arg:
        write_to_output(g, d, "Password?\r\n")
        return
    if str_eq_nocase(arg, "M") and readUserIndex(d.acct.user):
        enter_state(g, d, CON_UMENU)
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
        enter_state(g, d, CON_UMENU)
    else:
        write_to_output(g, d, "Your password and user account have been fully saved.\r\n")
        d.acct.pass_ = arg
        userCreate(d)
        enter_state(g, d, CON_UMENU)


def _state_password(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """CON_PASSWORD"""
    if not arg:
        write_to_output(g, d, "Enter Password or Return:\r\n")
        write_to_output(g, d, "(Return will ask for a different username)\r\n")
        return
    if str_eq_nocase("return", arg):
        d.acct.user = "Empty"
        write_to_output(g, d, "Username?\r\n")
        d.connected = CON_GET_USER
        return
    if str_eq_nocase(d.acct.pass_, arg):
        for k in each_desc(g):
            if k is d or not k.acct.user or not d.acct.user:
                continue
            if str_eq_nocase(k.acct.user, d.acct.user):
                k.connected = CON_DISCONNECT if k.connected == CON_PLAYING else CON_CLOSE
                write_to_output(g, k, "Your account has been usurped by someone who knows its password!@n")
        enter_state(g, d, CON_UMENU)
        return
    send_to_imm(g, str_format("Username, {}, password failure!", CAP(d.acct.user)))
    mud_log("{} BAD PASSWORD from [{}]", CAP(d.acct.user), d.host)
    d.bad_pws += 1
    if d.bad_pws >= g.config_info.operation.max_bad_pws:
        write_to_output(g, d, "Too many wrong passwords. Disconnecting.\r\n")
        mudlog(g, LOG_NRM, ADMLVL_GOD, True, "Disconnecting [{}] after {:d} wrong passwords (last tried for {}).", d.host,
               d.bad_pws, CAP(d.acct.user))  # fmt: skip
        d.connected = CON_CLOSE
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
        d.connected = CON_GET_NAME
    elif lockRead(name) and d.acct.level <= 0:
        write_to_output(g, d, "That character has been locked out for rule violations. Play another character.\n")
    else:
        write_to_output(g, d, str_format("Loading character, {}.\r\n***Press Return***\n", name))
        d.loadplay = name
        d.writenew = 0
        d.connected = CON_GET_NAME


def _option_quit(g: GameWorld, d: descriptor_data) -> None:
    write_to_output(g, d, "Thanks for visiting!\n")
    d.connected = CON_CLOSE


def _option_password(g: GameWorld, d: descriptor_data) -> None:
    write_to_output(g, d, "Enter New Password, or M for menu::\n")
    d.connected = CON_NEWPASSWD


def _option_customs(g: GameWorld, d: descriptor_data) -> None:
    write_to_output(g, d, "\n")
    customRead(g, d, 0, "")  # the name is only read for type 1
    write_to_output(g, d, "\r\n@n--Press Enter--\n@n")


def _option_email(g: GameWorld, d: descriptor_data) -> None:
    write_to_output(g, d, "Enter New Email, or M for menu:\n")
    d.connected = CON_GET_EMAIL


def _option_delete(g: GameWorld, d: descriptor_data) -> None:
    write_to_output(g, d, "Are you sure you want to delete your user file and all its characters? Yes or no:\n")
    d.connected = CON_DELCNF1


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
    _choose_slot(g, d, int32(c_atol(arg)))


def _state_rmotd(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """CON_RMOTD: read CR after printing motd"""
    write_to_output(g, d, g.config_info.operation.MENU)
    d.connected = CON_MENU


def _settle_entered_player(g: GameWorld, ch: char_data) -> None:
    """Where a player entering from the menu ends up: if they were put in the Void or room 1, their saved room (the
    Void if it's gone), else room 300; otherwise they look around where they are."""
    here = ch.in_room
    low = here is None or here <= room_vnum(1)  # (none counts as below everything, as an empty optional does)
    if low and char_get_load_room(g, ch) is not None:
        char_from_room(g, ch)
        char_to_room(g, ch, _room_or_void(g, char_get_load_room(g, ch)))
    elif low:
        char_from_room(g, ch)
        char_to_room(g, ch, _room_or_void(g, room_vnum(300)))
    else:
        look_at_room(g, ch.in_room, ch, 0)


def _enter_game(g: GameWorld, d: descriptor_data) -> None:
    """Menu 1: into the game."""
    ch = nn(d.character)
    if lockRead(char_get_name(ch)) and d.acct.level <= 0:
        write_to_output(g, d, "That character has been locked out for rule violations. Play another character.\n")
        return
    load_result = enter_player_game(g, d)
    send_to_char(g, ch, g.config_info.operation.WELC_MESSG)
    act(g, "$n has entered the game.", True, ch, None, None, act_target(act_to.room))

    oldcount = _update_player_count(g)
    char_set_time_logon(ch, game_now(g))
    greet_mtrigger(g, ch, -1)
    greet_memory_mtrigger(g, ch)
    d.connected = CON_PLAYING
    _pay_player_count_rewards(g, oldcount)

    if char_get_level(ch) == 0:
        do_start(g, ch)
        send_to_char(g, ch, g.config_info.operation.START_MESSG)
    _settle_entered_player(g, ch)
    _login_notices(g, d, False)
    if not char_is_android(ch):
        send_to_sense(g, 0, "You sense someone appear suddenly", ch)
        blip = str_format("@D[@GBlip@D]@Y {}\r\n@RSomeone has suddenly entered your scouter detection range!@n.",
                          add_commas(getCurPL(g, ch)))  # fmt: skip
        send_to_scouter(g, blip, ch, 0, 0)
    if load_result == 2:  # rented items lost
        send_to_char(
            g,
            ch,
            "\r\n\007You could not afford your rent!\r\nYour possesions have been donated to the Salvation Army!\r\n",
        )
    d.has_prompt = False
    # We've updated to 3.1 - some bits might be set wrongly:
    char_prf_set(g, ch, pref_flag.buildwalk, False)
    if ch.equipment[WEAR_WIELD1] is None and char_plr_flagged(ch, player_flag.thandw):
        char_plr_set(ch, player_flag.thandw, False)


def _state_menu(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """CON_MENU: get selection from main menu"""
    c = _first_char(arg)
    ch = nn(d.character)
    if c == "0":
        write_to_output(g, d, "Goodbye.\r\n")
        d.connected = CON_CLOSE
    elif c == "1":
        _enter_game(g, d)
    elif c == "2":
        if char_get_ddesc(ch):
            write_to_output(g, d, str_format("Current description:\r\n{}", char_get_ddesc(ch)))
        write_to_output(g, d, "Enter the new text you'd like others to see when they look at you.\r\n")
        send_editor_help(g, d)
        string_edit_begin(d, text_slot(ch, "description"), EXDSCR_LENGTH)
        d.connected = CON_EXDESC
    elif c == "3":
        enter_state(g, d, CON_UMENU)
    elif c == "4":
        write_to_output(
            g,
            d,
            '\r\nYOU ARE ABOUT TO DELETE THIS CHARACTER PERMANENTLY.\r\nARE YOU ABSOLUTELY SURE?\r\n\r\nPlease type "yes" to confirm: ',
        )
        d.connected = CON_DELCNF2
    else:
        write_to_output(
            g, d, str_format("\r\nThat's not a menu choice!\r\n{}\r\n{}", g.motd, g.config_info.operation.MENU)
        )


def _state_delcnf1(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """CON_DELCNF1"""
    if arg in ("yes", "YES"):
        write_to_output(g, d, "Your user and character files have been deleted. Good bye.\n")
        userDelete(g, d)
        d.connected = CON_CLOSE
    elif arg in ("no", "NO"):
        enter_state(g, d, CON_UMENU)
        write_to_output(g, d, "Nothing was deleted. Phew.\n")
    else:
        write_to_output(g, d, "Clearly type yes or no. Yes to delete and no to return to the menu.\nYes or no:\n")


def _refund_deleted_character(g: GameWorld, d: descriptor_data) -> None:
    """RPP back for a deleted character: 2 for every 10 levels, once past level 19 (past 40 for the races that level
    free that far; none for the restricted races), and the race's own refund past level 1."""
    ch = nn(d.character)
    level = char_get_level(ch)
    cheap = char_is_cheap_race(ch)
    if (level > 40) if cheap else (level > 19 and not char_is_restricted_race(ch)):
        refund = cdiv(level, 10) * 2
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
                                         char_true_race_name(ch)))  # fmt: skip
        d.acct.rpp += refund


def _state_delcnf2(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """CON_DELCNF2"""
    ch = nn(d.character)
    if arg in ("yes", "YES"):
        if char_plr_flagged(ch, player_flag.frozen):
            write_to_output(g, d, "You try to kill yourself, but the ice stops you.\r\nCharacter not deleted.\r\n\r\n")
            d.connected = CON_CLOSE
            return
        if char_get_admlevel(ch) < ADMLVL_GRGOD:
            char_plr_set(ch, player_flag.deleted, True)
        save_char(g, ch)
        Crash_delete_file(char_get_name(ch))
        # If the selfdelete_fastwipe flag is set (in config.c), remove all the player's immediately
        if selfdelete_fastwipe:
            player_i = get_ptable_by_name(g, char_get_name(ch))
            if player_i >= 0:
                g.player_table[player_i].flags.set(pindex_flag.selfdelete, True)
                remove_player(g, player_i)
        delete_aliases(char_get_name(ch))
        delete_variables(char_get_name(ch))
        delete_inv_backup(ch)
        write_to_output(g, d, str_format("Character '{}' deleted!\r\n", char_get_name(ch)))
        _refund_deleted_character(g, d)
        mudlog(g, LOG_NRM, ADMLVL_GOD, True, "User {} has deleted character {} (lev {:d}).", d.acct.user,
               char_get_name(ch), char_get_level(ch))  # fmt: skip
        empty_account_slots_named(d, char_get_name(ch))
        save_account(d)
        enter_state(g, d, CON_UMENU)
        return
    write_to_output(g, d, str_format("\r\nCharacter not deleted.\r\n{}\r\n{}", g.motd, g.config_info.operation.MENU))
    d.connected = CON_MENU


_LOGIN_STATES = (
    con_state(CON_GET_NAME, _state_get_name),
    con_state(CON_NAME_CNFRM, _state_name_cnfrm),
    con_state(CON_GET_USER, _state_get_user),
    con_state(CON_USER_CONF, _state_user_conf),
    con_state(CON_GET_EMAIL, _state_get_email),
    con_state(CON_NEWPASSWD, _state_newpasswd),
    con_state(CON_PASSWORD, _state_password),
    con_state(CON_UMENU, _state_umenu, userRead),
    con_state(CON_RMOTD, _state_rmotd),
    con_state(CON_MENU, _state_menu),
    con_state(CON_DELCNF1, _state_delcnf1),
    con_state(CON_DELCNF2, _state_delcnf2),
)

# The editors' states (P7)
_OLC_STATES = (CON_OEDIT, CON_IEDIT, CON_ZEDIT, CON_SEDIT, CON_MEDIT, CON_REDIT, CON_CEDIT, CON_AEDIT, CON_TRIGEDIT,
               CON_ASSEDIT, CON_GEDIT, CON_HEDIT, CON_HSEDIT)  # fmt: skip


def _olc_parse(g: GameWorld, d: descriptor_data, arg: str) -> None:
    olc_parse(g, d, arg)


def _pobj_parse(g: GameWorld, d: descriptor_data, arg: str) -> None:
    pobj_edit_parse(g, d, arg)


# The equipment order's menus: answered by context help first, as the editors' are
_POBJ_STATE = con_state(CON_POBJ, _pobj_parse, None, True)


def _find_state(state: int) -> con_state | None:
    """The state's row: the editors', then the login menus', then character creation's."""
    if state == CON_POBJ:
        return _POBJ_STATE
    if state in _OLC_STATES:
        return con_state(state, _olc_parse, None, True)
    found = next((s for s in _LOGIN_STATES if s.state == state), None)
    if found is None:
        found = next((s for s in CHARGEN_STATES if s.state == state), None)
    return found


def enter_state(g: GameWorld, d: descriptor_data, state: int) -> None:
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
    if d.connected == CON_CLOSE:
        return
    mud_log("SYSERR: Nanny: illegal state of con'ness ({:d}) for '{}'; closing connection.", d.connected,
            char_get_name(d.character) if d.character is not None else "<unknown>")  # fmt: skip
    d.connected = CON_DISCONNECT  # Safest to do.

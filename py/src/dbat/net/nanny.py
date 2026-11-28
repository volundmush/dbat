"""Logging in and entering the game, as libs/dbat/src/net/nanny.cpp: so far entering the game, which the test
harness's players do. (The menus and character creation are P6.)"""

from __future__ import annotations

from dbat.commands.informative.rp import introCreate, readIntro
from dbat.consts import CUSTOME_FILE, HUNGER, SKILL_FOCUS, SKILL_TAILWHIP, SKILL_TELEPATHY, aff_flag, player_flag
from dbat.db.fileop import player_path
from dbat.db.objsave import Crash_load
from dbat.db.players.aliases import read_aliases
from dbat.db.players.pfile import save_char
from dbat.db.players.script_vars import read_saved_vars
from dbat.dg.dg_lookup import char_register
from dbat.entities.accessors import (
    char_get_conditions,
    char_get_load_room,
    char_get_master,
    char_set_conditions,
    char_set_invis_level,
)
from dbat.entities.character_utils import (
    add_follower,
    char_aff_flagged,
    char_aff_set,
    char_get_level,
    char_get_skill,
    char_get_speedcalc,
    char_has_genome,
    char_is_android,
    char_is_bio,
    char_is_hoshijin,
    char_is_icer,
    char_is_mutant,
    char_is_namek,
    char_is_npc,
    char_moon_ok,
    char_plr_flagged,
    char_plr_set,
    char_set_skills_base,
    circle_follow,
    read_sense_memory,
    senseCreate,
)
from dbat.entities.characters import reset_char
from dbat.entities.iterate import each_char
from dbat.entities.relocate import char_to_room
from dbat.entities.room_utils import room_of
from dbat.io.writer import text_writer
from dbat.net.accounts import save_account
from dbat.structs import GameWorld, char_data, descriptor_data
from dbat.systems.races import racial_body_parts
from dbat.systems.weather import oozaru_revert, oozaru_transform, star_phase
from dbat.util.log import mud_log
from dbat.util.rng import rand_number
from dbat.vnum import room_vnum

__all__ = ["customCreate", "enter_player_game"]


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

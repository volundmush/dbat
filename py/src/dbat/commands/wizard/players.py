"""God commands that change players, as libs/dbat/src/commands/wizard/players.cpp: approve, reward, permission,
interest, hell (lockout), advance, handout, restore, invis, wizutil (reroll, pardon, notitle, squelch, freeze, thaw,
unaffect), set and chown; perform_immort_vis().

Advancing a player gains them levels, which raises until levelling is ported (P5i)."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dbat.commands.cmdargs import find_char, reject
from dbat.commands.command import ported
from dbat.commands.other.rp import log_imm_action
from dbat.consts import (
    ADMLVL_BUILDER,
    ADMLVL_FREEZE,
    ADMLVL_GOD,
    ADMLVL_GRGOD,
    ADMLVL_IMMORT,
    ADMLVL_IMPL,
    ADMLVL_NONE,
    ADMLVL_VICE,
    AEDIT_PERMISSION,
    CLASS_UNDEFINED,
    CON_CLOSE,
    CON_PLAYING,
    HEDIT_PERMISSION,
    INTRO_FILE,
    LOG_BRF,
    LOG_NRM,
    NUM_WEARS,
    RACE_UNDEFINED,
    SCMD_FREEZE,
    SCMD_NOTITLE,
    SCMD_PARDON,
    SCMD_REROLL,
    SCMD_SQUELCH,
    SCMD_THAW,
    SCMD_UNAFFECT,
    SECS_PER_MUD_YEAR,
    act_to,
    aff_flag,
    find_flag,
    genders,
    player_flag,
    pref_flag,
)
from dbat.db.fileop import player_path
from dbat.db.objsave import Crash_rentsave
from dbat.db.players.accounts import readUserIndex
from dbat.db.players.pfile import load_char, save_char
from dbat.entities.accessors import (
    char_get_admlevel,
    char_get_aff_abils_cha,
    char_get_aff_abils_con,
    char_get_aff_abils_dex,
    char_get_aff_abils_intel,
    char_get_aff_abils_str,
    char_get_aff_abils_wis,
    char_get_class_level,
    char_get_desc,
    char_get_equipment,
    char_get_exp,
    char_get_freeze_level,
    char_get_idnum,
    char_get_in_room,
    char_get_inventory,
    char_get_invis_level,
    char_get_load_room,
    char_get_practice_points,
    char_get_rp,
    char_get_sex,
    char_get_trp,
    char_get_upgrade,
    char_set_ability_trains,
    char_set_absorbs,
    char_set_alignment,
    char_set_armor,
    char_set_aura,
    char_set_bank_gold,
    char_set_baseki,
    char_set_basepl,
    char_set_basest,
    char_set_boosts,
    char_set_class,
    char_set_class_level,
    char_set_clones,
    char_set_conditions,
    char_set_dcount,
    char_set_desc,
    char_set_droom,
    char_set_exp,
    char_set_eye,
    char_set_feat_points,
    char_set_feature,
    char_set_freeze_level,
    char_set_gold,
    char_set_hairc,
    char_set_hairl,
    char_set_hairs,
    char_set_height,
    char_set_idnum,
    char_set_invis_level,
    char_set_load_room,
    char_set_max_hit,
    char_set_max_mana,
    char_set_max_move,
    char_set_olc_zone,
    char_set_pfilepos,
    char_set_practice_points,
    char_set_race,
    char_set_racial_pref,
    char_set_real_abils_cha,
    char_set_real_abils_con,
    char_set_real_abils_dex,
    char_set_real_abils_intel,
    char_set_real_abils_str,
    char_set_real_abils_wis,
    char_set_rp,
    char_set_sex,
    char_set_skill_slots,
    char_set_skin,
    char_set_time_birth,
    char_set_transclass,
    char_set_trp,
    char_set_upgrade,
    char_set_weight,
    obj_get_name,
)
from dbat.entities.affect import affect_remove, affect_total
from dbat.entities.character_utils import (
    admin_set,
    char_can_see_obj,
    char_get_level,
    char_get_name,
    char_get_player_flags,
    char_get_pref,
    char_get_title,
    char_hmhr,
    char_is_npc,
    char_plr_flagged,
    char_plr_set,
    char_plr_toggle,
    restore_by,
    send_to_char,
    send_to_imm,
)
from dbat.entities.characters import clear_char, desc_is_playing
from dbat.entities.extract import extract_char, free_char
from dbat.entities.game_world import game_now
from dbat.entities.iterate import each_desc, room_people
from dbat.entities.relocate import char_from_room, char_to_room, obj_from_char, obj_to_char, unequip_char
from dbat.entities.room_utils import room_of
from dbat.io.load_error import load_error
from dbat.io.reader import fields, line_cursor, text_reader
from dbat.io.writer import text_writer
from dbat.net.accounts import reward_offline_user, save_account
from dbat.net.messages import act, act_target, send_to_all
from dbat.structs import GameWorld, char_data, flag_set, player_special_data, room_vnum, zone_vnum
from dbat.systems.class_ import level_exp, sensei_find
from dbat.systems.local_limits import gain_exp_regardless, set_title
from dbat.systems.races import race_find, racial_body_parts
from dbat.systems.search import get_char_vis, get_obj_in_list_vis, get_player_vis, isname, search_target
from dbat.systems.weather import star_phase
from dbat.util.args import skip_spaces, take_arg, take_word
from dbat.util.cint import int8, int32, nn
from dbat.util.ctype import is_digit, is_space
from dbat.util.formatting import str_format
from dbat.util.log import mud_log, mudlog
from dbat.util.stringutils import (
    CAP,
    asctime_text,
    is_abbrev,
    is_number,
    parse_int,
    search_block,
    str_eq_nocase,
    until_nul,
)
from dbat.vnum import raw_or_none, vnum_or_none

__all__ = [
    "do_advance",
    "do_approve",
    "do_chown",
    "do_handout",
    "do_hell",
    "do_interest",
    "do_invis",
    "do_permission",
    "do_restore",
    "do_reward",
    "do_set",
    "do_wizutil",
    "perform_immort_vis",
]


def _onoff(a: bool) -> str:
    """ONOFF()"""
    return "ON" if a else "OFF"


def _print_lockout(g: GameWorld, ch: char_data) -> None:
    if char_is_npc(ch):
        return

    path = player_path(INTRO_FILE, "lockout")
    try:
        file = text_reader.open(path or "")
    except load_error:
        send_to_char(g, ch, "The lockout file does not exist.")
        return
    lines = line_cursor(file)
    # Two names to a line, each once
    buf = "@b------------------[ @RLOCKOUT @b]------------------@n\n"
    first, odd = True, False
    while not lines.eof:
        lines.next()
        filler = fields(until_nul(lines.line)).word("", 49)  # the line's first word, or ""
        if first or filler not in buf:
            if odd and not first:
                buf += str_format("{:<23}\n", filler)
            else:
                buf += str_format("{:<23}@D|@n", filler)
            odd = first or not odd
            first = False
    if odd:
        buf += "\n"
    buf += "@b------------------[ @RLOCKOUT @b]------------------@n\n"
    send_to_char(g, ch, buf)


def _lock_write(g: GameWorld, ch: char_data, name: str) -> None:
    """Locks name out, or lets them back in if they were"""
    capped = CAP(name)

    path = player_path(INTRO_FILE, "lockout")
    try:
        file = text_reader.open(path or "")
    except load_error:
        send_to_char(g, ch, "The lockout file does not exist.")
        return
    lines = line_cursor(file)
    # At least 498 entries are read, the last name standing in for those past the end, as it always has
    names: list[str] = []
    while not lines.eof or len(names) < 498:
        lines.next()
        names.append(fields(until_nul(lines.line)).word("", 49))  # the line's first word, or ""

    out = text_writer(nn(path))
    found = False
    for x, entry in enumerate(names):
        if x > 0 and str_eq_nocase(names[x - 1], entry):
            continue
        if not str_eq_nocase(entry, capped):
            names[x] = CAP(entry)  # CAP() capitalises in place
            out.print("{}\n", names[x])
        else:
            found = True
    if not found:
        out.print("{}\n", capped)
        send_to_all(
            g,
            str_format(
                "@rLOCKOUT@D: @WThe character, @C{}@W, was locked out of the MUD by @c{}@W.@n\r\n",
                capped,
                char_get_name(ch),
            ),
        )
    else:
        send_to_all(
            g,
            str_format(
                "@rLOCKOUT@D: @WThe character, @C{}@W, has had lockout removed by @c{}@W.@n\r\n",
                capped,
                char_get_name(ch),
            ),
        )
    mud_log("LOCKOUT: {} sentenced by {}.", capped, char_get_name(ch))
    log_imm_action(g, str_format("LOCKOUT: {} sentenced by {}.", capped, char_get_name(ch)))
    if not out.commit():
        mud_log("ERROR: could not save Lockout File, {}.", nn(path))


def _perform_immort_invis(g: GameWorld, ch: char_data, level: int) -> None:
    for tch in room_people(g, char_get_in_room(ch)):
        if tch is ch:
            continue
        if char_get_invis_level(g, ch) <= char_get_admlevel(tch) < level:
            act(g, "You blink and suddenly realize that $n is gone.", False, ch, None, tch, act_target(act_to.vict))
        if char_get_admlevel(tch) < char_get_invis_level(g, ch) and char_get_admlevel(tch) >= level:
            act(
                g, "You suddenly realize that $n is standing beside you.", False, ch, None, tch, act_target(act_to.vict)
            )
    char_set_invis_level(g, ch, level)
    send_to_char(g, ch, "Your invisibility level is {:d}.\r\n", level)


# The senior immortals, whom no one can lock out
_SENIOR_IMMORTALS = ("Iovan", "Fahl", "Xyron", "Samael")


@ported("do_approve")
def do_approve(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if not arg:
        send_to_char(g, ch, "What player do you want to approve as having an acceptable bio?\r\n")
        return
    found = find_char(g, ch, search_target(arg), find_flag.char_world, "That player is not in the game.\r\n")
    if reject(found, g, ch):
        return
    if char_plr_flagged(found, player_flag.biogr):
        send_to_char(g, ch, "They have already been approved. If this was made in error inform Iovan.\r\n")
        return
    char_plr_set(found, player_flag.biogr, True)
    send_to_char(g, ch, "They have now been approved.\r\n")


@ported("do_reward")
def do_reward(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)

    if not arg or not arg2:
        send_to_char(g, ch, "Syntax: reward (target) (amount)\r\nThis is either a positive number or a negative.\r\n")
        return
    if not readUserIndex(arg):
        send_to_char(g, ch, "That is not a recognised user file.\r\n")
        return
    amt = parse_int(arg2)
    if amt == 0:
        send_to_char(g, ch, "That is pointless don't you think? Try an amount higher than 0.\r\n")
        return

    vict: char_data | None = None  # the last of the user's characters playing
    for k in each_desc(g):
        if (
            k.connected == CON_PLAYING
            and k.character is not None
            and not char_is_npc(k.character)
            and str_eq_nocase(k.acct.user, arg)
        ):
            vict = k.character

    if vict is None:  # offline: the user file takes it
        if amt > 0:
            send_to_char(g, ch, "@WYou award user @C{} @D(@G{:d}@D)@W RP points.@n\r\n", arg, amt)
            send_to_imm(
                g, str_format("ROLEPLAY: User {} has been awarded {:d} RP points by {}.", arg, amt, char_get_name(ch))
            )
        else:
            send_to_char(g, ch, "@WYou deduct @D(@G{:d}@D)@W RP points from user @C{}@W.@n\r\n", amt, arg)
            send_to_imm(
                g, str_format("ROLEPLAY: User {} has had {:d} RP points deducted by {}.", arg, amt, char_get_name(ch))
            )
        log_imm_action(
            g, str_format("ROLEPLAY: {} has been awarded {:d} RP points by {}.", arg, amt, char_get_name(ch))
        )  # quirk: says awarded for a deduction too
        reward_offline_user(g, arg, amt)
        return

    if amt > 0:
        send_to_char(g, ch, "@WYou award @C{} @D(@G{:d}@D)@W RP points.@n\r\n", char_get_name(vict), amt)
        send_to_char(
            g,
            vict,
            "@D[@YROLEPLAY@D] @WYou have been awarded @D(@G{:d}@D)@W RP points by @C{}@W.@n\r\n",
            amt,
            char_get_name(ch),
        )
        send_to_imm(g, str_format("ROLEPLAY: {} has been awarded {:d} RP points by {}.", arg, amt, char_get_name(ch)))
        log_imm_action(
            g, str_format("ROLEPLAY: {} has been awarded {:d} RP points by {}.", arg, amt, char_get_name(ch))
        )
    else:
        send_to_char(g, ch, "@WYou deduct @D(@G{:d}@D)@W RP points from @C{}@W.@n\r\n", amt, char_get_name(vict))
        send_to_char(
            g, vict, "@D[@YROLEPLAY@D] @C{}@W deducts @D(@G{:d}@D)@W RP points from you.@n\r\n", char_get_name(ch), amt
        )
        send_to_imm(
            g,
            str_format(
                "ROLEPLAY: {} has had {:d} RP points deducted by {}.", char_get_name(vict), amt, char_get_name(ch)
            ),
        )
        log_imm_action(
            g,
            str_format(
                "ROLEPLAY: {} has had {:d} RP points deducted by {}.", char_get_name(vict), amt, char_get_name(ch)
            ),
        )
    char_set_rp(vict, char_get_rp(vict) + amt)
    if 0 < amt <= 29:
        char_set_trp(vict, char_get_trp(vict) + amt)
    d = nn(char_get_desc(vict))
    d.acct.rpp += amt
    save_account(d)


@ported("do_permission")
def do_permission(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)

    if str_eq_nocase("restrict", arg):
        send_to_char(g, ch, "You have restricted character creation to standard race slection.\r\n")
        send_to_imm(g, str_format("PERMISSION: {} restricted races again.", char_get_name(ch)))
        g.MAJIN_ALLOWED = False  # quirk: saiyans stay allowed
        return
    if not str_eq_nocase("unrestrict", arg):
        send_to_char(g, ch, "You want to @Grestrict@n or @Gunrestrict@n?\r\n")
        return
    if str_eq_nocase("saiyan", arg2):
        send_to_char(g, ch, "You have unrestricted saiyans for the very next character creation.\r\n")
        send_to_imm(g, str_format("PERMISSION: {} unrestricted saiyans.", char_get_name(ch)))
        g.SAIYAN_ALLOWED = True
    elif str_eq_nocase("majin", arg2):
        send_to_char(g, ch, "You have unrestricted majins for the very next character creation.\r\n")
        send_to_imm(g, str_format("PERMISSION: {} unrestricted majins.", char_get_name(ch)))
        g.MAJIN_ALLOWED = True
    else:
        send_to_char(g, ch, "You want to unrestrict which race? @Gsaiyan @nor @Gmajin@n?\r\n")


@ported("do_interest")
def do_interest(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_get_admlevel(ch) < 5:
        send_to_char(g, ch, "Huh!?\r\n")
        return
    if g.INTERESTTIME > 0:
        send_to_char(g, ch, "INTEREST TIME: [{}]\r\n", asctime_text(g.INTERESTTIME))
        return
    send_to_char(g, ch, "Interest time has been initiated!\r\n")
    g.INTERESTTIME = game_now(g) + 86400
    g.LASTINTEREST = game_now(g) + 86400


@ported("do_hell")
def do_hell(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if not arg:
        send_to_char(g, ch, "Syntax: lockout (character)\n        lockout list\r\n")
        return
    if any(str_eq_nocase(arg, name) for name in _SENIOR_IMMORTALS):
        send_to_char(g, ch, "What are you smoking? You can't lockout senior imms.\r\n")
        return
    if str_eq_nocase(arg, "list"):
        _print_lockout(g, ch)
        return

    vict = get_char_vis(g, ch, search_target(arg), find_flag.char_world)
    if vict is None:
        _lock_write(g, ch, arg)
        return
    d = char_get_desc(vict)
    Crash_rentsave(g, vict, 0)
    extract_char(g, vict)
    _lock_write(g, ch, char_get_name(vict))
    if d is not None and d.connected != CON_PLAYING:
        d.connected = CON_CLOSE
        d.character = None
        char_set_desc(vict, None)


@ported("do_advance")
def do_advance(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    name, rest = take_arg(argument)
    level, rest = take_arg(rest)

    if not name:
        send_to_char(g, ch, "Advance who?\r\n")
        return
    victim = get_char_vis(g, ch, search_target(name), find_flag.char_world)
    if victim is None:
        send_to_char(g, ch, "That player is not here.\r\n")
        return

    if char_is_npc(victim):
        send_to_char(g, ch, "NO!  Not on NPC's.\r\n")
        return
    if not level:
        send_to_char(g, ch, "[ 1 - 100 | demote ]\r\n")
        return
    newlevel = parse_int(level)
    if newlevel <= 0:
        if str_eq_nocase("demote", level):
            char_set_class_level(victim, 1)
            char_set_basepl(victim, 150)
            char_set_baseki(victim, 150)
            char_set_basest(victim, 150)
            send_to_char(g, ch, "They have now been demoted!\r\n")
            send_to_char(g, victim, "You were demoted to level 1!\r\n")
            return
        send_to_char(g, ch, "That's not a level!\r\n")
        return
    if newlevel > 100:
        send_to_char(g, ch, "100 is the highest possible level.\r\n")
        return
    if newlevel == char_get_level(victim):
        send_to_char(g, ch, "They are already at that level.\r\n")
        return
    oldlevel = char_get_level(victim)
    if newlevel < char_get_level(victim):
        send_to_char(g, ch, "You cannot demote a player.\r\n")
    else:
        act(g, "$n makes some strange gestures.\r\n"
            "A strange feeling comes upon you, like a giant hand, light comes down\r\n"
            "from above, grabbing your body, which begins to pulse with colored\r\n"
            "lights from inside.\r\n\r\n"
            "Your head seems to be filled with demons from another plane as your\r\n"
            "body dissolves to the elements of time and space itself.\r\n\r\n"
            "Suddenly a silent explosion of light snaps you back to reality.\r\n\r\n"
            "You feel slightly different.", False, ch, None, victim, act_target(act_to.vict))  # fmt: skip

    send_to_char(g, ch, g.config_info.play.OK)

    if newlevel < oldlevel:
        mud_log(
            "(GC) {} demoted {} from level {:d} to {:d}.", char_get_name(ch), char_get_name(victim), oldlevel, newlevel
        )
    else:
        mud_log(
            "(GC) {} has advanced {} to level {:d} (from {:d})",
            char_get_name(ch),
            char_get_name(victim),
            newlevel,
            oldlevel,
        )

    gain_exp_regardless(g, victim, level_exp(victim, newlevel) - char_get_exp(victim))
    save_char(g, victim)


@ported("do_handout")
def do_handout(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_get_admlevel(ch) < 3:
        send_to_char(g, ch, "You can't do that.\r\n")
        return
    for j in each_desc(g):
        who = j.character
        if (
            desc_is_playing(j)
            and who is not None
            and ch is not who
            and char_get_admlevel(who) <= 0
            and not char_is_npc(who)
        ):
            char_set_practice_points(g, who, char_get_practice_points(g, who) + 10)

    send_to_all(g, str_format("@g{}@G hands out 10 practice sessions to everyone!@n\r\n", char_get_name(ch)))
    mud_log("{} gave a handout of 10 PS to everyone.", char_get_name(ch))
    log_imm_action(g, str_format("HANDOUT: {} has handed out 10 PS to everyone.", char_get_name(ch)))


@ported("do_restore")
def do_restore(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    buf, _ = take_arg(argument)

    if not buf:
        send_to_char(g, ch, "Whom do you wish to restore?\r\n")
        return
    if is_abbrev(buf, "all"):
        send_to_imm(g, str_format("[Log: {} restored all.]", char_get_name(ch)))
        log_imm_action(g, str_format("RESTORE: {} has restored all players.", char_get_name(ch)))
        for j in each_desc(g):
            if desc_is_playing(j) and j.character is not None:
                restore_by(g, j.character, ch)
        send_to_char(g, ch, "Okay.\r\n")
        return
    vict = find_char(g, ch, search_target(buf), find_flag.char_world, g.config_info.play.NOPERSON)
    if reject(vict, g, ch):
        return
    if not char_is_npc(vict) and ch is not vict and char_get_admlevel(vict) >= char_get_admlevel(ch):
        send_to_char(g, ch, "They don't need your help.\r\n")
        return
    restore_by(g, vict, ch)
    send_to_char(g, ch, g.config_info.play.OK)
    send_to_imm(g, str_format("[Log: {} restored {}.]", char_get_name(ch), char_get_name(vict)))
    log_imm_action(g, str_format("RESTORE: {} has restored {}.", char_get_name(ch), char_get_name(vict)))


def perform_immort_vis(g: GameWorld, ch: char_data) -> None:
    char_set_invis_level(g, ch, 0)


@ported("do_invis")
def do_invis(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch):
        send_to_char(g, ch, "You can't do that!\r\n")
        return

    arg, _ = take_arg(argument)
    if not arg:
        if char_get_invis_level(g, ch) > 0:
            perform_immort_vis(g, ch)
        else:
            _perform_immort_invis(g, ch, char_get_admlevel(ch))
        return
    level = parse_int(arg)
    if level > char_get_admlevel(ch):
        send_to_char(g, ch, "You can't go invisible above your own level.\r\n")
    elif level < 1:
        perform_immort_vis(g, ch)
    else:
        _perform_immort_invis(g, ch, level)


def _wiz_log_level(g: GameWorld, ch: char_data) -> int:
    return max(ADMLVL_GOD, char_get_invis_level(g, ch))


# What each of the wizutil commands does to vict; False if nothing was done, and nothing is to be saved


def _reroll(g: GameWorld, ch: char_data, vict: char_data) -> bool:
    send_to_char(g, ch, "Rerolling is not possible at this time, bug Iovan about it...\r\n")
    mud_log("(GC) {} has rerolled {}.", char_get_name(ch), char_get_name(vict))
    send_to_char(g, ch, "New stats: Str {:d}, Int {:d}, Wis {:d}, Dex {:d}, Con {:d}, Cha {:d}\r\n", char_get_aff_abils_str(vict), char_get_aff_abils_intel(vict),
                 char_get_aff_abils_wis(vict), char_get_aff_abils_dex(vict), char_get_aff_abils_con(vict), char_get_aff_abils_cha(vict))  # fmt: skip
    return True


def _pardon(g: GameWorld, ch: char_data, vict: char_data) -> bool:
    if not char_plr_flagged(vict, player_flag.thief) and not char_plr_flagged(vict, player_flag.killer):
        send_to_char(g, ch, "Your victim is not flagged.\r\n")
        return False
    char_plr_set(vict, player_flag.thief, False)
    char_plr_set(vict, player_flag.killer, False)
    send_to_char(g, ch, "Pardoned.\r\n")
    send_to_char(g, vict, "You have been pardoned by the Gods!\r\n")
    mudlog(g, LOG_BRF, _wiz_log_level(g, ch), True, "(GC) {} pardoned by {}", char_get_name(vict), char_get_name(ch))
    return True


def _notitle(g: GameWorld, ch: char_data, vict: char_data) -> bool:
    result = char_plr_toggle(vict, player_flag.notitle)
    mudlog(
        g,
        LOG_NRM,
        _wiz_log_level(g, ch),
        True,
        "(GC) Notitle {} for {} by {}.",
        _onoff(result),
        char_get_name(vict),
        char_get_name(ch),
    )
    send_to_char(g, ch, "(GC) Notitle {} for {} by {}.\r\n", _onoff(result), char_get_name(vict), char_get_name(ch))
    return True


def _squelch(g: GameWorld, ch: char_data, vict: char_data) -> bool:
    result = char_plr_toggle(vict, player_flag.noshout)
    mudlog(
        g,
        LOG_BRF,
        _wiz_log_level(g, ch),
        True,
        "(GC) Squelch {} for {} by {}.",
        _onoff(result),
        char_get_name(vict),
        char_get_name(ch),
    )
    send_to_char(g, ch, "(GC) Mute turned {} for {} by {}.\r\n", _onoff(result), char_get_name(vict), char_get_name(ch))
    send_to_all(
        g,
        str_format(
            "@D[@RMUTE@D] @C{}@W has had mute turned @r{}@W by @C{}@W.\r\n",
            char_get_name(vict),
            _onoff(result),
            char_get_name(ch),
        ),
    )
    return True


def _freeze(g: GameWorld, ch: char_data, vict: char_data) -> bool:
    refusal = ""
    if ch is vict:
        refusal = "Oh, yeah, THAT'S real smart...\r\n"
    elif char_get_admlevel(ch) <= char_get_admlevel(vict):
        refusal = "Pfft...\r\n"
    elif char_plr_flagged(vict, player_flag.frozen):
        refusal = "Your victim is already pretty cold.\r\n"
    if refusal:
        send_to_char(g, ch, refusal)
        return False
    char_plr_set(vict, player_flag.frozen, True)
    char_set_freeze_level(g, vict, char_get_admlevel(ch))
    send_to_char(
        g, vict, "A bitter wind suddenly rises and drains every erg of heat from your body!\r\nYou feel frozen!\r\n"
    )
    send_to_char(g, ch, "Frozen.\r\n")
    act(g, "A sudden cold wind conjured from nowhere freezes $n!", False, vict, None, None, act_target(act_to.room))
    mudlog(g, LOG_BRF, _wiz_log_level(g, ch), True, "(GC) {} frozen by {}.", char_get_name(vict), char_get_name(ch))
    return True


def _thaw(g: GameWorld, ch: char_data, vict: char_data) -> bool:
    if not char_plr_flagged(vict, player_flag.frozen):
        send_to_char(g, ch, "Sorry, your victim is not morbidly encased in ice at the moment.\r\n")
        return False
    if char_get_freeze_level(g, vict) > char_get_admlevel(ch):
        send_to_char(
            g,
            ch,
            "Sorry, a level {:d} God froze {}... you can't unfreeze {}.\r\n",
            char_get_freeze_level(g, vict),
            char_get_name(vict),
            char_hmhr(vict),
        )
        return False
    mudlog(g, LOG_BRF, _wiz_log_level(g, ch), True, "(GC) {} un-frozen by {}.", char_get_name(vict), char_get_name(ch))
    char_plr_set(vict, player_flag.frozen, False)
    send_to_char(g, vict, "A fireball suddenly explodes in front of you, melting the ice!\r\nYou feel thawed.\r\n")
    send_to_char(g, ch, "Thawed.\r\n")
    act(g, "A sudden fireball conjured from nowhere thaws $n!", False, vict, None, None, act_target(act_to.room))
    return True


def _unaffect(g: GameWorld, ch: char_data, vict: char_data) -> bool:
    # quirk: the C++ tested the affects array's address, never null, so never says the victim has none
    while vict.affected:
        affect_remove(g, vict, vict.affected[0])
    vict.affected_by = flag_set(aff_flag)
    send_to_char(g, vict, "There is a brief flash of light!\r\nYou feel slightly different.\r\n")
    send_to_char(g, ch, "All spells removed.\r\n")
    return True


_WIZUTILS: dict[int, Callable[[GameWorld, char_data, char_data], bool]] = {
    SCMD_REROLL: _reroll,
    SCMD_PARDON: _pardon,
    SCMD_NOTITLE: _notitle,
    SCMD_SQUELCH: _squelch,
    SCMD_FREEZE: _freeze,
    SCMD_THAW: _thaw,
    SCMD_UNAFFECT: _unaffect,
}


@ported("do_wizutil")
def do_wizutil(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """General fn for wizcommands of the sort: cmd <player>"""
    arg, _ = take_arg(argument)

    if not arg:
        send_to_char(g, ch, "Yes, but for whom?!?\r\n")
        return
    vict = find_char(g, ch, search_target(arg), find_flag.char_world, "There is no such player.\r\n")
    if reject(vict, g, ch):
        return
    if char_is_npc(vict):
        send_to_char(g, ch, "You can't do that to a mob!\r\n")
        return
    if char_get_admlevel(vict) > char_get_admlevel(ch):
        send_to_char(g, ch, "Hmmm...you'd better not.\r\n")
        return
    util = _WIZUTILS.get(subcmd)
    if util is None:
        mud_log("SYSERR: Unknown subcmd {:d} passed to do_wizutil ({})", subcmd, "players.cpp")
    elif not util(g, ch, vict):
        return
    save_char(g, vict)


# ***************** The do_set function ***********************************

_PC, _NPC, _BOTH = 1, 2, 3
_MISC, _BINARY, _NUMBER = 0, 1, 2


@dataclass(slots=True)
class _setting:
    """One set being done: who to whom, and the value as each kind of field reads it."""

    g: GameWorld
    ch: char_data
    vict: char_data
    val: str  # as typed
    field: str
    value: int  # a NUMBER field's
    on: bool  # a BINARY field's

    def clamp(self, lo: int, hi: int) -> int:
        self.value = max(lo, min(hi, self.value))
        return self.value

    def says(self, text: str, done: bool) -> bool:
        send_to_char(self.g, self.ch, "{}", text)
        return done

    def logged(self, what: str, totals: bool = False) -> bool:
        """Tells the immortals and the log, then works out the victim's stats again if asked to."""
        g, ch, vict = self.g, self.ch, self.vict
        mudlog(
            g,
            LOG_NRM,
            max(ADMLVL_GOD, char_get_invis_level(g, ch)),
            True,
            "SET: {} has set {} for {}.",
            char_get_name(ch),
            what,
            char_get_name(vict),
        )
        log_imm_action(g, str_format("SET: {} has set {} for {}.", char_get_name(ch), what, char_get_name(vict)))
        if totals:
            affect_total(g, vict)
        return True

    def not_godly_enough(self) -> bool:
        if char_get_admlevel(self.ch) >= ADMLVL_IMPL or self.ch is self.vict:
            return False
        send_to_char(self.g, self.ch, "You aren't godly enough for that!\r\n")
        return True


def _pref(flag: pref_flag) -> Callable[[_setting], bool]:
    def apply(s: _setting) -> bool:
        char_get_pref(s.g, s.vict).set(flag, s.on)
        return True

    return apply


def _act_flag(flag: player_flag) -> Callable[[_setting], bool]:
    def apply(s: _setting) -> bool:
        char_get_player_flags(s.g, s.vict).set(flag, s.on)
        return True

    return apply


def _does_nothing(s: _setting) -> bool:
    return s.says("This does nothing at the moment.\r\n", True)


def _condition(condition: int) -> Callable[[_setting], bool]:
    """Drunk, hunger and thirst: off, or 0 to 48."""

    def apply(s: _setting) -> bool:
        if str_eq_nocase(s.val, "off"):
            char_set_conditions(s.g, s.vict, condition, -1)
            send_to_char(s.g, s.ch, "{}'s {} now off.\r\n", char_get_name(s.vict), s.field)
            return True
        if not is_number(s.val):
            return s.says("Must be 'off' or a value from 0 to 48.\r\n", False)
        s.value = parse_int(s.val)
        char_set_conditions(s.g, s.vict, condition, s.clamp(0, 48))
        send_to_char(s.g, s.ch, "{}'s {} set to {:d}.\r\n", char_get_name(s.vict), s.field, s.value)
        return True

    return apply


def _look(set_: Callable[[char_data, int], None], count: int) -> Callable[[_setting], bool]:
    """Looks from 0 to below count."""

    def apply(s: _setting) -> bool:
        if s.value < 0 or s.value >= count:
            return s.says("You can't set it to that.\r\n", False)
        set_(s.vict, int8(s.value))
        return True

    return apply


def _affects_again(s: _setting) -> bool:
    affect_total(s.g, s.vict)
    return True


def _cant_set(s: _setting) -> bool:
    return s.says("Can't set that!\r\n", False)


def _practices(s: _setting) -> bool:
    if not char_get_class_level(s.vict):
        return _does_nothing(s)  # race practices (skill_points) no longer exist
    char_set_practice_points(s.g, s.vict, s.clamp(0, 10000))
    return s.logged("PS")


def _set_title(s: _setting) -> bool:
    set_title(s.g, s.vict, s.val)
    send_to_char(s.g, s.ch, "{}'s title is now: {}\r\n", char_get_name(s.vict), char_get_title(s.vict))
    return True


def _set_nosummon(s: _setting) -> bool:
    _pref(pref_flag.summonable)(s)
    send_to_char(s.g, s.ch, "Nosummon {} for {}.\r\n", _onoff(not s.on), char_get_name(s.vict))
    return True


def _set_invis(s: _setting) -> bool:
    if s.not_godly_enough():
        return False
    char_set_invis_level(s.g, s.vict, s.clamp(0, char_get_admlevel(s.vict)))
    return True


def _set_frozen(s: _setting) -> bool:
    if s.ch is s.vict and s.on:
        return s.says("Better not -- could be a long winter!\r\n", False)
    return _act_flag(player_flag.frozen)(s)


def _set_level(s: _setting) -> bool:
    if not char_is_npc(s.vict) and s.value > 100:
        return s.says("You can't do that.\r\n", False)
    char_set_class_level(s.vict, int32(max(0, s.value)))
    return True


def _set_room(s: _setting) -> bool:
    rnum = room_vnum(int32(s.value))
    if room_of(s.g, rnum) is None:
        return s.says("No room exists with that number.\r\n", False)
    if char_get_in_room(s.vict) is not None:  # Another Eric Green special.
        char_from_room(s.g, s.vict)
    char_to_room(s.g, s.vict, rnum)
    return True


def _set_class(s: _setting) -> bool:
    sensei = sensei_find(s.val)
    if sensei == CLASS_UNDEFINED:
        return s.says("That is not a class.\r\n", False)
    char_set_class(s.vict, sensei)
    return True


def _set_loadroom(s: _setting) -> bool:
    if str_eq_nocase(s.val, "off"):
        char_plr_set(s.vict, player_flag.loadroom, False)
        char_set_load_room(s.g, s.vict, None)
        return True
    if not is_number(s.val):
        return s.says("Must be 'off' or a room's virtual number.\r\n", False)
    room = room_vnum(parse_int(s.val))
    if room_of(s.g, room) is None:
        return s.says("That room does not exist!\r\n", False)
    char_plr_set(s.vict, player_flag.loadroom, True)
    char_set_load_room(s.g, s.vict, room)
    send_to_char(
        s.g,
        s.ch,
        "{} will enter at room #{:d}.\r\n",
        char_get_name(s.vict),
        raw_or_none(char_get_load_room(s.g, s.vict)),
    )
    return True


def _set_idnum(s: _setting) -> bool:
    if char_get_idnum(s.ch) == 0 or char_is_npc(s.vict):
        return False
    char_set_idnum(s.vict, int32(s.value))  # the setter takes an int32_t: C++ wraps the long long
    return True


def _set_passwd(s: _setting) -> bool:
    if char_get_idnum(s.ch) > 1:
        return s.says("Please don't use this command, yet.\r\n", False)
    if char_get_admlevel(s.ch) < 10:
        return s.says("NO.\r\n", False)
    return True


def _set_sex(s: _setting) -> bool:
    sex = search_block(s.val, genders, False)
    if sex < 0:
        return s.says("Must be 'male', 'female', or 'neutral'.\r\n", False)
    char_set_sex(s.vict, sex)
    return True


def _set_age(s: _setting) -> bool:
    if s.value < 2 or s.value > 20000:  # Arbitrary limits.
        return s.says("Ages 2 to 20000 accepted.\r\n", False)
    # May not display the exact age specified, due to the integer division used elsewhere. -gg 5/27/98
    char_set_time_birth(s.vict, game_now(s.g) - (s.value * SECS_PER_MUD_YEAR))
    return True


def _set_height(s: _setting) -> bool:
    char_set_height(s.vict, s.value)
    return _affects_again(s)


def _set_weight(s: _setting) -> bool:
    char_set_weight(s.vict, s.value)
    return _affects_again(s)


def _set_olc(s: _setting) -> bool:
    if is_abbrev(s.val, "socials") or is_abbrev(s.val, "actions"):
        char_set_olc_zone(s.g, s.vict, AEDIT_PERMISSION)
    elif is_abbrev(s.val, "hedit"):
        char_set_olc_zone(s.g, s.vict, HEDIT_PERMISSION)
    elif is_abbrev(s.val, "off"):
        char_set_olc_zone(s.g, s.vict, None)
    elif not is_number(s.val):
        return s.says("Value must be either 'socials', 'actions', 'hedit', 'off' or a zone number.\r\n", False)
    else:
        char_set_olc_zone(s.g, s.vict, vnum_or_none(zone_vnum, parse_int(s.val)))
    return True


def _set_race(s: _setting) -> bool:
    # quirk: by the setter's sex, not the victim's
    race = race_find(s.val, char_get_sex(s.ch), not char_is_npc(s.vict))
    if race == RACE_UNDEFINED:
        return s.says("That is not a valid race for them.\r\n", False)
    char_set_race(s.vict, race)
    racial_body_parts(s.vict)
    return True


def _set_adminlevel(s: _setting) -> bool:
    if char_get_admlevel(s.vict) >= char_get_admlevel(s.ch) and s.vict is not s.ch:
        return s.says("Permission denied.\r\n", False)
    if s.value < ADMLVL_NONE or s.value > char_get_admlevel(s.ch):
        return s.says("You can't set it to that.\r\n", False)
    if char_get_admlevel(s.vict) != s.value:
        admin_set(s.g, s.vict, s.value)
    return True


def _set_phase(s: _setting) -> bool:
    if char_get_desc(s.vict) is None:
        return s.says("They aren't even in the game!\r\n", True)
    star_phase(s.g, s.vict, s.clamp(0, 2))
    return True


def _logged_set(
    set_: Callable[[char_data, int], None],
    what: str,
    lo: int | None = None,
    hi: int | None = None,
    totals: bool = False,
) -> Callable[[_setting], bool]:
    """A number set (clamped, if bounds are given) and logged."""

    def apply(s: _setting) -> bool:
        set_(s.vict, s.clamp(lo, hi) if lo is not None and hi is not None else s.value)
        return s.logged(what, totals)

    return apply


def _quiet_set(set_: Callable[[char_data, int], None], lo: int, hi: int) -> Callable[[_setting], bool]:
    def apply(s: _setting) -> bool:
        set_(s.vict, s.clamp(lo, hi))
        return True

    return apply


def _done_set(set_: Callable[[char_data, int], None], lo: int, hi: int) -> Callable[[_setting], bool]:
    def apply(s: _setting) -> bool:
        set_(s.vict, s.clamp(lo, hi))
        return s.says("Done.\r\n", True)

    return apply


@dataclass(frozen=True, slots=True)
class _set_field:
    name: str
    level: int
    pcnpc: int
    type: int
    apply: Callable[[_setting], bool]  # True if something changed, to be saved


# Matched exactly, then by prefix, in this order.
_SET_FIELDS = (
    _set_field("brief", ADMLVL_GOD, _PC, _BINARY, _pref(pref_flag.brief)),
    _set_field("invstart", ADMLVL_GOD, _PC, _BINARY, _act_flag(player_flag.invstart)),
    _set_field("title", ADMLVL_GOD, _PC, _MISC, _set_title),
    _set_field("nosummon", ADMLVL_GRGOD, _PC, _BINARY, _set_nosummon),
    _set_field("maxpl", ADMLVL_BUILDER, _BOTH, _NUMBER, _logged_set(char_set_max_hit, "maxpl")),
    _set_field("maxki", ADMLVL_BUILDER, _BOTH, _NUMBER, _logged_set(char_set_max_mana, "maxki")),
    _set_field("maxst", ADMLVL_BUILDER, _BOTH, _NUMBER, _logged_set(char_set_max_move, "maxsta")),
    _set_field("pl", ADMLVL_BUILDER, _BOTH, _NUMBER, _does_nothing),  # the legacy hit field it set no longer exists
    _set_field("ki", ADMLVL_BUILDER, _BOTH, _NUMBER, _does_nothing),  # the legacy mana field it set no longer exists
    _set_field("sta", ADMLVL_BUILDER, _BOTH, _NUMBER, _does_nothing),  # the legacy move field it set no longer exists
    _set_field("align", ADMLVL_BUILDER, _BOTH, _NUMBER, _logged_set(char_set_alignment, "align", -1000, 1000, True)),
    _set_field("str", ADMLVL_BUILDER, _BOTH, _NUMBER, _logged_set(char_set_real_abils_str, "str", 0, 100, True)),
    _set_field("stradd", ADMLVL_IMPL, _BOTH, _NUMBER, lambda s: s.says("Setting str_add does nothing now.\r\n", True)),
    _set_field("int", ADMLVL_BUILDER, _BOTH, _NUMBER, _logged_set(char_set_real_abils_intel, "intel", 0, 100, True)),
    _set_field("wis", ADMLVL_BUILDER, _BOTH, _NUMBER, _logged_set(char_set_real_abils_wis, "wis", 0, 100, True)),
    _set_field("dex", ADMLVL_BUILDER, _BOTH, _NUMBER, _logged_set(char_set_real_abils_dex, "dex", 0, 100, True)),
    _set_field("con", ADMLVL_BUILDER, _BOTH, _NUMBER, _logged_set(char_set_real_abils_con, "con", 0, 100, True)),
    _set_field("cha", ADMLVL_BUILDER, _BOTH, _NUMBER, _logged_set(char_set_real_abils_cha, "speed", 0, 100, True)),
    _set_field("ac", ADMLVL_IMPL, _BOTH, _NUMBER, _logged_set(char_set_armor, "armor index", -100, 500, True)),
    _set_field("zenni", ADMLVL_BUILDER, _BOTH, _NUMBER, _logged_set(char_set_gold, "zenni", 0, 100000000)),
    _set_field("bank", ADMLVL_BUILDER, _PC, _NUMBER, _logged_set(char_set_bank_gold, "bank", 0, 100000000)),
    _set_field("exp", ADMLVL_BUILDER, _BOTH, _NUMBER, _logged_set(char_set_exp, "exp", 0, 50000000)),
    _set_field("accuracy", ADMLVL_VICE, _BOTH, _NUMBER, _does_nothing),
    _set_field("damage", ADMLVL_VICE, _BOTH, _NUMBER, _does_nothing),  # damage mod no longer exists
    _set_field("invis", ADMLVL_IMPL, _PC, _NUMBER, _set_invis),
    _set_field(
        "nohassle", ADMLVL_VICE, _PC, _BINARY, lambda s: not s.not_godly_enough() and _pref(pref_flag.nohassle)(s)
    ),
    _set_field("frozen", ADMLVL_FREEZE, _PC, _BINARY, _set_frozen),
    _set_field("practices", ADMLVL_BUILDER, _PC, _NUMBER, _practices),
    _set_field("lessons", ADMLVL_IMPL, _PC, _NUMBER, _practices),
    _set_field("drunk", ADMLVL_GOD, _BOTH, _MISC, _condition(0)),
    _set_field("hunger", ADMLVL_BUILDER, _BOTH, _MISC, _condition(1)),
    _set_field("thirst", ADMLVL_BUILDER, _BOTH, _MISC, _condition(2)),
    _set_field("killer", ADMLVL_GOD, _PC, _BINARY, _act_flag(player_flag.killer)),
    _set_field("thief", ADMLVL_GOD, _PC, _BINARY, _act_flag(player_flag.thief)),
    _set_field("level", ADMLVL_GRGOD, _BOTH, _NUMBER, _set_level),
    _set_field("room", ADMLVL_IMPL, _BOTH, _NUMBER, _set_room),
    _set_field("roomflag", ADMLVL_VICE, _PC, _BINARY, _pref(pref_flag.roomflags)),
    _set_field("siteok", ADMLVL_VICE, _PC, _BINARY, _act_flag(player_flag.siteok)),
    _set_field("deleted", ADMLVL_IMPL, _PC, _BINARY, _act_flag(player_flag.deleted)),
    _set_field("class", ADMLVL_VICE, _BOTH, _MISC, _set_class),
    _set_field("nowizlist", ADMLVL_GOD, _PC, _BINARY, _act_flag(player_flag.nowizlist)),
    _set_field("quest", ADMLVL_GOD, _PC, _BINARY, _pref(pref_flag.quest)),
    _set_field("loadroom", ADMLVL_VICE, _PC, _MISC, _set_loadroom),
    _set_field("color", ADMLVL_GOD, _PC, _BINARY, _pref(pref_flag.color)),
    _set_field("idnum", ADMLVL_IMPL, _PC, _NUMBER, _set_idnum),
    _set_field("passwd", ADMLVL_IMPL, _PC, _MISC, _set_passwd),
    _set_field("nodelete", ADMLVL_GOD, _PC, _BINARY, _act_flag(player_flag.nodelete)),
    _set_field("sex", ADMLVL_VICE, _BOTH, _MISC, _set_sex),
    _set_field("age", ADMLVL_VICE, _BOTH, _NUMBER, _set_age),
    _set_field("height", ADMLVL_GOD, _BOTH, _NUMBER, _set_height),
    _set_field("weight", ADMLVL_GOD, _BOTH, _NUMBER, _set_weight),
    _set_field("olc", ADMLVL_GRGOD, _PC, _MISC, _set_olc),
    _set_field("race", ADMLVL_VICE, _PC, _MISC, _set_race),
    _set_field(
        "trains", ADMLVL_VICE, _PC, _NUMBER, lambda s: (char_set_ability_trains(s.g, s.vict, s.clamp(0, 500)), True)[1]
    ),
    _set_field(
        "feats", ADMLVL_VICE, _PC, _NUMBER, lambda s: (char_set_feat_points(s.g, s.vict, s.clamp(0, 500)), True)[1]
    ),
    _set_field("ethic", ADMLVL_GOD, _BOTH, _NUMBER, _affects_again),
    _set_field("unused1", ADMLVL_GRGOD, _BOTH, _NUMBER, _affects_again),
    _set_field("unused2", ADMLVL_GRGOD, _BOTH, _NUMBER, _affects_again),
    _set_field("adminlevel", ADMLVL_GRGOD, _PC, _NUMBER, _set_adminlevel),
    _set_field("hairl", ADMLVL_VICE, _PC, _NUMBER, _look(char_set_hairl, 6)),
    _set_field("hairs", ADMLVL_VICE, _PC, _NUMBER, _look(char_set_hairs, 13)),
    _set_field("hairc", ADMLVL_VICE, _PC, _NUMBER, _look(char_set_hairc, 15)),
    _set_field("skin", ADMLVL_VICE, _PC, _NUMBER, _look(char_set_skin, 12)),
    _set_field("eye", ADMLVL_VICE, _PC, _NUMBER, _look(char_set_eye, 13)),
    _set_field("basepl", ADMLVL_BUILDER, _BOTH, _NUMBER, _logged_set(char_set_basepl, "basepl")),
    _set_field("baseki", ADMLVL_BUILDER, _BOTH, _NUMBER, _logged_set(char_set_baseki, "baseki")),
    _set_field("basest", ADMLVL_BUILDER, _BOTH, _NUMBER, _logged_set(char_set_basest, "basest")),
    _set_field(
        "droom", ADMLVL_GRGOD, _BOTH, _NUMBER, lambda s: (char_set_droom(s.vict, room_vnum(s.clamp(0, 20000))), True)[1]
    ),
    _set_field("absorbs", ADMLVL_GRGOD, _BOTH, _NUMBER, _logged_set(char_set_absorbs, "absorbs", 0, 3)),
    _set_field(
        "ugp",
        ADMLVL_GRGOD,
        _BOTH,
        _NUMBER,
        lambda s: (char_set_upgrade(s.vict, char_get_upgrade(s.vict) + s.clamp(1, 1000)), s.logged("upgrade points"))[
            1
        ],
    ),
    _set_field("aura", ADMLVL_IMMORT, _BOTH, _NUMBER, _logged_set(char_set_aura, "aura", 0, 8)),
    _set_field("trp", ADMLVL_GRGOD, _BOTH, _NUMBER, lambda s: s.says("Use the reward command.\r\n", True)),
    _set_field("boost", ADMLVL_GRGOD, _BOTH, _NUMBER, _quiet_set(char_set_boosts, -1000, 1000)),
    _set_field("multi", ADMLVL_IMPL, _PC, _BINARY, _act_flag(player_flag.multp)),
    _set_field("deaths", ADMLVL_BUILDER, _BOTH, _NUMBER, _logged_set(char_set_dcount, "death count", -1000, 1000)),
    _set_field("user", ADMLVL_IMPL, _PC, _MISC, lambda s: s.says("No.", True)),
    _set_field("phase", ADMLVL_IMMORT, _PC, _NUMBER, _set_phase),
    _set_field(
        "racial", ADMLVL_IMMORT, _PC, _NUMBER, lambda s: (char_set_racial_pref(s.g, s.vict, s.clamp(1, 3)), True)[1]
    ),
    _set_field("slots", ADMLVL_IMMORT, _PC, _NUMBER, _logged_set(char_set_skill_slots, "skill slots", 1, 1000)),
    _set_field("feature", ADMLVL_IMMORT, _PC, _BINARY, lambda s: (char_set_feature(s.vict, ""), True)[1]),
    _set_field("tclass", ADMLVL_VICE, _PC, _NUMBER, _logged_set(char_set_transclass, "transformation class", 1, 3)),
    _set_field("clones", ADMLVL_IMPL, _PC, _NUMBER, _done_set(char_set_clones, 1, 3)),
    _set_field("armor", ADMLVL_IMPL, _PC, _NUMBER, _done_set(char_set_armor, 0, 1000000)),
)

# What a field no one has heard of is taken as.
_UNKNOWN_FIELD = _set_field("", 0, _BOTH, _MISC, _cant_set)


def _find_set_field(field: str) -> _set_field:
    found = next((f for f in _SET_FIELDS if field == f.name), None)
    if found is None:
        found = next((f for f in _SET_FIELDS if f.name.startswith(field)), None)
    return found if found is not None else _UNKNOWN_FIELD


def _strtoll(s: str) -> int:
    """strtoll(s, nullptr, 10): leading spaces, a sign and digits, held to a long long's range; 0 for none."""
    i = 0
    while i < len(s) and is_space(s[i]):
        i += 1
    negative = False
    if i < len(s) and s[i] in "+-":
        negative = s[i] == "-"
        i += 1
    start = i
    while i < len(s) and is_digit(s[i]):
        i += 1
    if i == start:
        return 0
    v = int(s[start:i])
    v = -v if negative else v
    return max(-(2**63), min(2**63 - 1, v))


def _perform_set(g: GameWorld, ch: char_data, vict: char_data, f: _set_field, val_arg: str) -> bool:
    # Check to make sure all the levels are correct
    if (
        char_get_admlevel(ch) != ADMLVL_IMPL
        and not char_is_npc(vict)
        and char_get_admlevel(ch) <= char_get_admlevel(vict)
        and vict is not ch
    ):
        send_to_char(g, ch, "Maybe that's not such a great idea...\r\n")
        return False
    if char_get_admlevel(ch) < f.level:
        send_to_char(g, ch, "You are not godly enough for that!\r\n")
        return False

    # Make sure the PC/NPC is correct
    if char_is_npc(vict) and not (f.pcnpc & _NPC):
        send_to_char(g, ch, "You can't do that to a beast!\r\n")
        return False
    if not char_is_npc(vict) and not (f.pcnpc & _PC):
        send_to_char(g, ch, "That can only be done to a beast!\r\n")
        return False

    s = _setting(g, ch, vict, val_arg, f.name, 0, False)
    if f.type == _BINARY:
        off = val_arg in ("off", "no")
        s.on = val_arg in ("on", "yes")
        if not s.on and not off:
            send_to_char(g, ch, "Value must be 'on' or 'off'.\r\n")
            return False
        send_to_char(g, ch, "{} {} for {}.\r\n", f.name, _onoff(s.on), char_get_name(vict))
    elif f.type == _NUMBER:
        s.value = _strtoll(val_arg)
        send_to_char(g, ch, "{}'s {} set to {:d}.\r\n", char_get_name(vict), f.name, s.value)
    else:
        send_to_char(g, ch, g.config_info.play.OK)

    return f.apply(s)


@ported("do_set")
def do_set(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    name, rest = take_word(argument)
    rest = skip_spaces(rest)
    is_file = is_player = False

    if name == "file":
        is_file = True
        name, rest = take_word(rest)
        rest = skip_spaces(rest)
    elif str_eq_nocase(name, "player"):
        is_player = True
        name, rest = take_word(rest)
        rest = skip_spaces(rest)
    elif str_eq_nocase(name, "mob"):
        name, rest = take_word(rest)
        rest = skip_spaces(rest)

    field, rest = take_word(rest)
    value = skip_spaces(rest)  # the rest of the line

    if not name or not field:
        send_to_char(g, ch, "Usage: set <victim> <field> <value>\r\n")
        return

    # find the target
    player_i = 0
    if is_player:
        found = get_player_vis(g, ch, search_target(name), find_flag.char_world)
        if found is None:
            send_to_char(g, ch, "There is no such player.\r\n")
            return
        vict = found
    elif not is_file:
        found = get_char_vis(g, ch, search_target(name), find_flag.char_world)
        if found is None:
            send_to_char(g, ch, "There is no such creature.\r\n")
            return
        vict = found
    else:
        # try to load the player off disk
        vict = char_data()
        clear_char(vict)
        vict.player_specials = player_special_data()
        player_i = load_char(g, name, vict)
        if player_i < 0:
            free_char(g, vict)
            send_to_char(g, ch, "There is no such player.\r\n")
            return
        if char_get_admlevel(vict) >= char_get_admlevel(ch):
            free_char(g, vict)
            send_to_char(g, ch, "Sorry, you can't do that.\r\n")
            return

    # save the character if a change was made
    if _perform_set(g, ch, vict, _find_set_field(field), value):
        if is_file:
            char_set_pfilepos(vict, player_i)
            save_char(g, vict)
            send_to_char(g, ch, "Saved in file.\r\n")
        elif not char_is_npc(vict):
            save_char(g, vict)

    # free the memory if we allocated it earlier
    if is_file:
        free_char(g, vict)


@ported("do_chown")
def do_chown(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    buf2, rest = take_arg(argument)
    buf3, rest = take_arg(rest)

    if not buf2:
        send_to_char(g, ch, "Syntax: chown <object> <character>.\r\n")
        return
    victim = find_char(g, ch, search_target(buf3), find_flag.char_world, "No one by that name here.\r\n")
    if reject(victim, g, ch):
        return
    refusal = ""
    if victim is ch:
        refusal = "Are you sure you're feeling ok?\r\n"
    elif char_get_level(victim) >= char_get_level(ch):
        refusal = "That's really not such a good idea.\r\n"
    elif not buf3:
        refusal = "Syntax: chown <object> <character>.\r\n"
    if refusal:
        send_to_char(g, ch, refusal)
        return

    # What they wear by that name comes off first
    taken_off = False
    for i in range(NUM_WEARS):
        worn = char_get_equipment(victim, i)
        if worn is not None and char_can_see_obj(g, ch, worn) and isname(buf2, obj_get_name(worn)):
            obj_to_char(g, unequip_char(g, victim, i), victim)
            taken_off = True
    # then it's looked for, as the victim sees, among what they carry
    t = search_target(buf2)
    obj = get_obj_in_list_vis(g, victim, t, char_get_inventory(victim))
    buf2 = t.name  # the finder took off any "2."
    if obj is None and not taken_off:
        send_to_char(g, ch, "{} does not appear to have the {}.\r\n", char_get_name(victim), buf2)
        return
    # quirk: if something came off but can't be found, the gestures are made with nothing

    act(
        g,
        "@n$n makes a magical gesture and $p@n flies from $N to $m.",
        False,
        ch,
        obj,
        victim,
        act_target(act_to.notvict),
    )
    act(
        g,
        "@n$n makes a magical gesture and $p@n flies away from you to $m.",
        False,
        ch,
        obj,
        victim,
        act_target(act_to.vict),
    )
    act(
        g,
        "@nYou make a magical gesture and $p@n flies away from $N to you.",
        False,
        ch,
        obj,
        victim,
        act_target(act_to.actor),
    )
    obj_from_char(g, obj)
    obj_to_char(g, obj, ch)
    save_char(g, ch)
    save_char(g, victim)

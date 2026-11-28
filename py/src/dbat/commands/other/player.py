"""General player commands, as libs/dbat/src/commands/other/player.cpp (split from act.other.c): spar, quit, save,
practice and skills, visible, title, group, ungroup, split, display (prompt), bug/typo/idea, the toggles, and file.

Dying on quitting while unconscious raises until fighting is ported (P5h)."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

import sys
from collections.abc import Callable
from dataclasses import dataclass

from dbat.commands.act_item import auction_seller, stop_auction
from dbat.commands.cmdargs import find_char, reject
from dbat.commands.command import ported
from dbat.commands.informative.look import look_at_room
from dbat.commands.other.dragonballs import dball_count
from dbat.consts import (
    ADMLVL_IMMORT,
    ADMLVL_IMPL,
    AUC_QUIT_CANCEL,
    BONUS_LONER,
    BUG_FILE,
    IDEA_FILE,
    LOG_BRF,
    LOG_CMP,
    LOG_NRM,
    MAX_TITLE_LENGTH,
    POS_FIGHTING,
    POS_STUNNED,
    PREFERENCE_KI,
    SCMD_AFK,
    SCMD_AUTOASSIST,
    SCMD_AUTOEXIT,
    SCMD_AUTOGOLD,
    SCMD_AUTOLOOT,
    SCMD_AUTOMEM,
    SCMD_AUTOSAC,
    SCMD_AUTOSPLIT,
    SCMD_BRIEF,
    SCMD_BUG,
    SCMD_BUILDWALK,
    SCMD_CARVE,
    SCMD_CLS,
    SCMD_COMPACT,
    SCMD_DEAF,
    SCMD_GHEALTH,
    SCMD_HIDE,
    SCMD_HINTS,
    SCMD_HOLYLIGHT,
    SCMD_IDEA,
    SCMD_IHEALTH,
    SCMD_INSTRUCT,
    SCMD_LKEEP,
    SCMD_NMWARN,
    SCMD_NOAUCTION,
    SCMD_NOCOMPRESS,
    SCMD_NODEC,
    SCMD_NOEQSEE,
    SCMD_NOGIVE,
    SCMD_NOGOSSIP,
    SCMD_NOGRATZ,
    SCMD_NOHASSLE,
    SCMD_NOMUSIC,
    SCMD_NOPARRY,
    SCMD_NOREPEAT,
    SCMD_NOSUMMON,
    SCMD_NOTELL,
    SCMD_NOWIZ,
    SCMD_QUEST,
    SCMD_QUIT,
    SCMD_ROOMFLAGS,
    SCMD_SLOWNS,
    SCMD_SNEAK,
    SCMD_TEST,
    SCMD_TRACK,
    SCMD_TYPO,
    SCMD_VIEWORDER,
    SCMD_WHOHIDE,
    SKILL_HIDE,
    SPELL_INVISIBLE,
    TYPO_FILE,
    act_to,
    aff_flag,
    find_flag,
    player_flag,
    pref_flag,
    room_flag,
)
from dbat.db.etc.mail_file import has_mail
from dbat.db.objsave import Crash_crashsave, Crash_rentsave
from dbat.db.players.aliases import write_aliases
from dbat.db.players.pfile import save_char
from dbat.entities.accessors import (
    char_get_admlevel,
    char_get_bonuses,
    char_get_charge,
    char_get_desc,
    char_get_gold,
    char_get_idnum,
    char_get_invis_level,
    char_get_linker,
    char_get_master,
    char_get_mindlink,
    char_get_olc_zone,
    char_get_position,
    char_get_preference,
    char_get_skill_slots,
    char_set_combatexpertise,
    char_set_gold,
    char_set_invis_level,
    char_set_load_room,
)
from dbat.entities.affect import affect_from_char, affected_by_spell
from dbat.entities.character_utils import (
    char_aff_flagged,
    char_aff_set,
    char_aff_toggle,
    char_can_see,
    char_class_abbr,
    char_get_level,
    char_get_name,
    char_get_skill,
    char_get_title,
    char_get_user,
    char_is_halfbreed,
    char_is_npc,
    char_plr_flagged,
    char_plr_toggle,
    char_prf_flagged,
    char_prf_set,
    char_prf_toggle,
    char_race_abbr,
    char_set_skills_base,
    die_follower,
    getCurCarriedWeight,
    getCurKI,
    getCurPL,
    getCurST,
    getEffMaxPL,
    getMaxKI,
    send_to_char,
    send_to_imm,
    stop_follower,
)
from dbat.entities.extract import extract_char
from dbat.entities.game_world import game_now
from dbat.entities.iterate import char_followers
from dbat.entities.room_utils import room_flagged
from dbat.io.load_error import load_error
from dbat.io.paths import file_size
from dbat.io.reader import line_cursor, text_reader
from dbat.io.writer import append_file
from dbat.net.messages import act, act_msgs, act_target, act_triple
from dbat.net.output import write_to_output
from dbat.structs import GameWorld, char_data, room_vnum
from dbat.systems.fight import die
from dbat.systems.guild import list_skills, slot_count
from dbat.systems.local_limits import set_title
from dbat.systems.search import get_char_vis, search_target
from dbat.util.args import skip_spaces, take_arg
from dbat.util.cint import cdiv, cmod, nn
from dbat.util.ctype import lower
from dbat.util.formatting import str_format
from dbat.util.log import mud_log, mudlog
from dbat.util.rng import rand_number
from dbat.util.stringutils import (
    add_commas,
    asctime_text,
    delete_doubledollar,
    is_number,
    parse_int,
    str_eq_nocase,
    until_nul,
)
from dbat.vnum import opt_ge, opt_gt, opt_le, opt_lt, raw_or_none

__all__ = [
    "do_display",
    "do_file",
    "do_gen_tog",
    "do_gen_write",
    "do_group",
    "do_not_here",
    "do_practice",
    "do_quit",
    "do_save",
    "do_skills",
    "do_spar",
    "do_split",
    "do_title",
    "do_ungroup",
    "do_visible",
]


@ported("do_spar")
def do_spar(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch):
        return
    if char_plr_flagged(ch, player_flag.spar):
        act(g, "@wYou cease your sparring stance.@n", False, ch, None, None, act_target(act_to.actor))
        act(g, "@C$n@w ceases $s sparring stance.@n", False, ch, None, None, act_target(act_to.room))
    else:
        act(g, "@wYou move into your sparring stance.@n", False, ch, None, None, act_target(act_to.actor))
        act(g, "@C$n@w moves into $s sparring stance.@n", False, ch, None, None, act_target(act_to.room))
    char_plr_toggle(ch, player_flag.spar)


def _cannot_quit(g: GameWorld, ch: char_data) -> str:
    """Why ch can't quit here, if they can't."""
    room = ch.in_room
    if room_flagged(g, room, room_flag.past):
        return "This is the past, you can't quit here!\r\n"
    if opt_ge(room, room_vnum(2002)) and opt_le(room, room_vnum(2011)):
        return "You can't quit in the arena!\r\n"
    if opt_ge(room, room_vnum(101)) and opt_le(room, room_vnum(139)):
        return "You can't quit in the mud school!\r\n"
    if opt_ge(room, room_vnum(19800)) and opt_le(room, room_vnum(19899)):
        return "You can't quit in a pocket dimension!\r\n"
    if room == room_vnum(2069):
        return "You can't quit here!\r\n"
    return ""


def _remember_load_room(g: GameWorld, ch: char_data) -> None:
    """Where ch loads back in next time, if not where they were: anywhere but the void, the past or a pocket
    dimension."""
    room = ch.in_room
    if (
        room is not None
        and room not in (room_vnum(0), room_vnum(1))
        and (opt_lt(room, room_vnum(19800)) or opt_gt(room, room_vnum(19899)))
    ):
        char_set_load_room(g, ch, room)


@ported("do_quit")
def do_quit(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch) or char_get_desc(ch) is None:
        return
    why = _cannot_quit(g, ch)
    if why:
        send_to_char(g, ch, why)
        return
    mind = char_get_mindlink(g, ch)
    if mind is not None and not char_get_linker(ch):
        send_to_char(g, ch, "@RYou feel like the mind that is linked with yours is preventing you from quiting!@n\r\n")
        if mind.in_room is not None:
            look_at_room(g, mind.in_room, ch, 0)
            send_to_char(g, ch, "You get an impression of where this interference is originating from.\r\n")
        return
    if ch.in_room == room_vnum(2070):
        send_to_char(g, ch, "You can't quit here!\r\n")
        return
    if dball_count(g, ch):
        send_to_char(g, ch, "You can not quit while you have dragon balls! Place them somewhere first.")
        return

    desc = nn(char_get_desc(ch))
    if subcmd != SCMD_QUIT:
        send_to_char(g, ch, "You have to type quit--no less, to quit!\r\n")
    elif char_get_position(ch) == POS_FIGHTING:
        send_to_char(g, ch, "No way!  You're fighting for your life!\r\n")
    elif char_get_position(ch) < POS_STUNNED:
        send_to_char(g, ch, "You die before your time...\r\n")
        die(g, ch, None)
    else:
        act(g, "$n has left the game.", True, ch, None, None, act_target(act_to.room))
        mudlog(
            g,
            LOG_NRM,
            max(ADMLVL_IMMORT, char_get_invis_level(g, ch)),
            True,
            "{} has quit the game.",
            char_get_name(ch),
        )
        send_to_char(g, ch, "Goodbye, friend.. Come back soon!\r\n")
        if ch.followers or char_get_master(g, ch) is not None:
            die_follower(g, ch)
        if ch is auction_seller(g):
            stop_auction(g, AUC_QUIT_CANCEL, None)
        # If someone is quitting in their house, let them load back here. (The past was refused above.)
        _remember_load_room(g, ch)
        Crash_rentsave(g, ch, 0)
        extract_char(g, ch)  # Char is saved before extracting.
    # Remove any snoopers
    if desc.snoop_by is not None:
        write_to_output(g, desc.snoop_by, "Your victim is no longer among us.\r\n")
        desc.snoop_by.snooping = None
        desc.snoop_by = None


@ported("do_save")
def do_save(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch) or char_get_desc(ch) is None:
        return
    # Only tell the char we're saving if they actually typed "save"
    if cmd:
        send_to_char(g, ch, "Saving.\r\n")
        # This prevents item duplication by two PC's using coordinated saves (or one PC with a house) and system
        # crashes. Note that houses are still automatically saved without this enabled. This code assumes that guest
        # immortals aren't trustworthy.
        if g.config_info.csd.auto_save and char_get_admlevel(ch) < 1:
            write_aliases(g, ch)
            save_char(g, ch)
            Crash_crashsave(g, ch)
            _remember_load_room(g, ch)
            return
    write_aliases(g, ch)
    _remember_load_room(g, ch)
    save_char(g, ch)
    Crash_crashsave(g, ch)


@ported("do_not_here")
def do_not_here(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """generic function for commands which are normally overridden by special procedures - i.e., shop commands, mail
    commands, etc."""
    send_to_char(g, ch, "Sorry, but you cannot do that here!\r\n")


@ported("do_practice")
def do_practice(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)
    if arg:
        send_to_char(g, ch, "You can only practice skills with your trainer.\r\n")
    else:
        send_to_char(g, ch, "Use the skills command unless you are at your trainer.\r\n")


@ported("do_skills")
def do_skills(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)
    if not char_is_npc(ch):
        list_skills(g, ch, arg)


def _appear(g: GameWorld, ch: char_data) -> None:
    """(fight.cpp) ch visible again."""
    if affected_by_spell(ch, SPELL_INVISIBLE):
        affect_from_char(g, ch, SPELL_INVISIBLE)
    if char_aff_flagged(ch, aff_flag.invisible):
        char_aff_set(ch, aff_flag.invisible, False)
    if char_aff_flagged(ch, aff_flag.hide):
        char_aff_set(ch, aff_flag.hide, False)
    act(g, "$n slowly fades into existence.", False, ch, None, None, act_target(act_to.room))


@ported("do_visible")
def do_visible(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_get_admlevel(ch):
        char_set_invis_level(g, ch, 0)  # perform_immort_vis()
    elif char_aff_flagged(ch, aff_flag.invisible):
        _appear(g, ch)
        send_to_char(g, ch, "You break the spell of invisibility.\r\n")
    else:
        send_to_char(g, ch, "You are already visible.\r\n")


@ported("do_title")
def do_title(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    text = delete_doubledollar(skip_spaces(argument))
    if char_is_npc(ch):
        send_to_char(g, ch, "Your title is fine... go away.\r\n")
    elif char_plr_flagged(ch, player_flag.notitle):
        send_to_char(g, ch, "You can't title yourself -- you shouldn't have abused it!\r\n")
    elif "(" in text or ")" in text:
        send_to_char(g, ch, "Titles can't contain the ( or ) characters.\r\n")
    elif len(text) > MAX_TITLE_LENGTH:
        send_to_char(g, ch, "Sorry, titles can't be longer than {:d} characters.\r\n", MAX_TITLE_LENGTH)
    else:
        set_title(g, ch, until_nul(text))
        send_to_char(g, ch, "Okay, you're now {} {}.\r\n", char_get_name(ch), char_get_title(ch))


def _perform_group(g: GameWorld, ch: char_data, vict: char_data) -> bool:
    """vict joins ch's group, if they will."""
    if char_aff_flagged(vict, aff_flag.group) or not char_can_see(g, ch, vict):
        return False
    if char_get_bonuses(vict, BONUS_LONER) > 0:
        act(g, "$n is the loner type and refuses to be in your group.", True, vict, None, ch, act_target(act_to.vict))
        return False
    char_aff_set(vict, aff_flag.group, True)
    act_triple(
        g,
        act_msgs(
            "$N is now a member of your group." if ch is not vict else "",
            "You are now a member of $n's group.",
            "$N is now a member of $n's group.",
        ),
        ch,
        None,
        vict,
    )
    return True


def _kicked_out(g: GameWorld, ch: char_data, vict: char_data) -> None:
    act_triple(
        g,
        act_msgs(
            "$N is no longer a member of your group." if ch is not vict else "",
            "You have been kicked out of $n's group!",
            "$N has been kicked out of $n's group!",
        ),
        ch,
        None,
        vict,
    )


def _group_line(g: GameWorld, k: char_data, role: str, low: bool) -> str:
    """A member's line in the group list: L for the leader, F for a follower; red powerlevel when they're low."""
    return str_format(
        "@g{}@D: @w$N @W- @D[@RPL@Y: @{}{} @CKi@Y: @c{} @GST@Y: @c{}@D] [@w{:>2d} {} {}@D]{}",
        role,
        "r" if low else "c",
        add_commas(getCurPL(g, k)),
        add_commas(getCurKI(g, k)),
        add_commas(getCurST(g, k)),
        char_get_level(k),
        char_class_abbr(k),
        char_race_abbr(k),
        "@n" if role == "L" else "",
    )


def _print_group(g: GameWorld, ch: char_data) -> None:
    if not char_aff_flagged(ch, aff_flag.group):
        send_to_char(g, ch, "But you are not the member of a group!\r\n")
        return
    send_to_char(g, ch, "Your group consists of:\r\n")
    k = char_get_master(g, ch) or ch
    # quirk: the leader is measured two ways, so between them gets no line, and when both hold, the red one
    buf = ""
    if char_aff_flagged(k, aff_flag.group):
        send_to_char(g, ch, "@D----------------@n\r\n")
        if getCurPL(g, k) > cdiv(getEffMaxPL(g, k), 10):
            buf = _group_line(g, k, "L", False)
        if getCurPL(g, k) <= cdiv(getEffMaxPL(g, k) - getCurCarriedWeight(k), 10):
            buf = _group_line(g, k, "L", True)
        act(g, buf, False, ch, None, k, act_target(act_to.actor))
    for fol in char_followers(g, k):
        if not char_aff_flagged(fol, aff_flag.group):
            continue
        send_to_char(g, ch, "@D----------------@n\r\n")
        low = getCurPL(g, fol) <= cdiv(getEffMaxPL(g, fol) - getCurCarriedWeight(fol), 10)
        act(g, _group_line(g, fol, "F", low), False, ch, None, fol, act_target(act_to.actor))
    send_to_char(g, ch, "@D----------------@n\r\n")


@ported("do_group")
def do_group(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    buf, _ = take_arg(argument)

    if char_get_bonuses(ch, BONUS_LONER) > 0:
        send_to_char(g, ch, "You can not group as you prefer to be alone.\r\n")
        return
    if not buf:
        _print_group(g, ch)
        return
    if char_get_master(g, ch) is not None:
        act(
            g,
            "You cannot enroll group members without being head of a group.",
            False,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        return
    if str_eq_nocase(buf, "all"):
        _perform_group(g, ch, ch)
        found = 0
        for foll in char_followers(g, ch):
            found += _perform_group(g, ch, foll)
        if not found:
            send_to_char(g, ch, "Everyone following you is already in your group.\r\n")
        return
    vict = get_char_vis(g, ch, search_target(buf), find_flag.char_room)
    if vict is None:
        send_to_char(g, ch, g.config_info.play.NOPERSON)
    elif char_get_master(g, vict) is not ch and vict is not ch:
        act(g, "$N must follow you to enter your group.", False, ch, None, vict, act_target(act_to.actor))
    elif char_aff_flagged(vict, aff_flag.group):
        _kicked_out(g, ch, vict)
        char_aff_set(vict, aff_flag.group, False)
    else:
        if not char_aff_flagged(ch, aff_flag.group):
            send_to_char(g, ch, "You form a group, with you as leader.\r\n")
            char_aff_set(ch, aff_flag.group, True)
        _perform_group(g, ch, vict)


@ported("do_ungroup")
def do_ungroup(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    buf, _ = take_arg(argument)

    if not buf:
        if char_get_master(g, ch) is not None or not char_aff_flagged(ch, aff_flag.group):
            send_to_char(g, ch, "But you lead no group!\r\n")
            return
        for fol in char_followers(g, ch):
            if not char_aff_flagged(fol, aff_flag.group):
                continue
            char_aff_set(fol, aff_flag.group, False)
            act(g, "$N has disbanded the group.", True, fol, None, ch, act_target(act_to.actor))
            char_set_combatexpertise(fol, 0)
            if not char_aff_flagged(fol, aff_flag.charm):
                stop_follower(g, fol)
        char_aff_set(ch, aff_flag.group, False)
        char_set_combatexpertise(ch, 0)
        send_to_char(g, ch, "You disband the group.\r\n")
        return
    tch = find_char(g, ch, search_target(buf), find_flag.char_room, "There is no such person!\r\n")
    if reject(tch, g, ch):
        return
    if char_get_master(g, tch) is not ch:
        send_to_char(g, ch, "That person is not following you!\r\n")
        return
    if not char_aff_flagged(tch, aff_flag.group):
        send_to_char(g, ch, "That person isn't in your group.\r\n")
        return
    char_aff_set(tch, aff_flag.group, False)
    char_set_combatexpertise(tch, 0)
    _kicked_out(g, ch, tch)
    if not char_aff_flagged(tch, aff_flag.charm):
        stop_follower(g, tch)


@ported("do_split")
def do_split(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch):
        return
    buf, _ = take_arg(argument)
    if not is_number(buf):
        send_to_char(g, ch, "How much zenni do you wish to split with your group?\r\n")
        return
    amount = parse_int(buf)
    if amount <= 0:
        send_to_char(g, ch, "Sorry, you can't do that.\r\n")
        return
    if amount > char_get_gold(ch):
        send_to_char(g, ch, "You don't seem to have that much gold to split.\r\n")
        return
    char_set_gold(
        ch, char_get_gold(ch) - amount
    )  # quirk: before knowing there's anyone to share it with, so it's lost if not

    # Everyone in the group here shares: the leader, and the players following them (but ch, counted with the leader)
    k = char_get_master(g, ch) or ch

    def shares_here(fol: char_data) -> bool:
        return (
            char_aff_flagged(fol, aff_flag.group)
            and not char_is_npc(fol)
            and fol is not ch
            and fol.in_room == ch.in_room
        )

    num = (1 if char_aff_flagged(k, aff_flag.group) and k.in_room == ch.in_room else 0) + sum(
        1 for fol in char_followers(g, k) if shares_here(fol)
    )
    if num <= 0 or not char_aff_flagged(ch, aff_flag.group):
        send_to_char(g, ch, "With whom do you wish to share your gold?\r\n")
        return
    share, rest = cdiv(amount, num), cmod(amount, num)
    char_set_gold(ch, char_get_gold(ch) + share)

    msg = str_format("{} splits {:d} zenni; you receive {:d}.\r\n", char_get_name(ch), amount, share)
    if rest:
        msg += str_format(
            "{:d} zenni {} not splitable, so {} keeps the money.\r\n",
            rest,
            "was" if rest == 1 else "were",
            char_get_name(ch),
        )
    if char_aff_flagged(k, aff_flag.group) and k.in_room == ch.in_room and not char_is_npc(k) and k is not ch:
        char_set_gold(k, char_get_gold(k) + share)
        send_to_char(g, k, "{}", msg)
    for foll in char_followers(g, k):
        if not shares_here(foll):
            continue
        char_set_gold(foll, char_get_gold(foll) + share)
        send_to_char(g, foll, "{}", msg)
    send_to_char(g, ch, "You split {:d} zenni among {:d} members -- {:d} zenni each.\r\n", amount, num, share)
    if rest:
        send_to_char(
            g, ch, "{:d} zenni {} not splitable, so you keep the money.\r\n", rest, "was" if rest == 1 else "were"
        )
        char_set_gold(ch, char_get_gold(ch) + rest)


# What each letter of prompt shows, in the order all/on and none/off set them
_PROMPT_PARTS: tuple[tuple[str, pref_flag], ...] = (
    ("p", pref_flag.disphp),
    ("s", pref_flag.dispmove),
    ("k", pref_flag.dispki),
    ("t", pref_flag.disptnl),
    ("f", pref_flag.fury),
    ("h", pref_flag.distime),
    ("g", pref_flag.disgold),
    ("l", pref_flag.disprac),
    ("m", pref_flag.dishuth),
    ("c", pref_flag.disperc),
)


@ported("do_display")
def do_display(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch):
        send_to_char(g, ch, "Mosters don't need displays.  Go away.\r\n")
        return
    argument = skip_spaces(argument)
    if not argument:
        send_to_char(g, ch, "Usage: prompt { P | K | T | S | F | H | G | L | C | M | all/on | none/off }\r\n")
        return
    all_ = str_eq_nocase(argument, "on") or str_eq_nocase(argument, "all")
    if all_ or str_eq_nocase(argument, "off") or str_eq_nocase(argument, "none"):
        for _, flag in _PROMPT_PARTS:
            char_prf_set(g, ch, flag, all_)
    else:
        for c in argument:
            flag = next((f for letter, f in _PROMPT_PARTS if letter == lower(c)), None)
            if flag is None:
                send_to_char(g, ch, "Usage: prompt { P | K | T | S | F | H | G | L | all/on | none/off }\r\n")
                return
            if flag == pref_flag.fury and not char_is_halfbreed(ch):
                send_to_char(g, ch, "Only halfbreeds use fury.\r\n")
            char_prf_toggle(g, ch, flag)
    send_to_char(g, ch, g.config_info.play.OK)


# Where bug, typo and idea (report) are filed
_FILED_IN = {SCMD_BUG: BUG_FILE, SCMD_TYPO: TYPO_FILE, SCMD_IDEA: IDEA_FILE}


@ported("do_gen_write")
def do_gen_write(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    filename = _FILED_IN.get(subcmd)
    if filename is None:
        return
    tmp = asctime_text(game_now(g))
    if char_is_npc(ch):
        send_to_char(g, ch, "Monsters can't have ideas - Go away.\r\n")
        return
    text = delete_doubledollar(skip_spaces(argument))
    if not text:
        send_to_char(g, ch, "That must be a mistake...\r\n")
        return
    send_to_imm(
        g, str_format("[A new {} has been filed by: {}]\r\n", g.complete_cmd_info[cmd].command, char_get_name(ch))
    )

    try:
        size = file_size(filename)
    except OSError as e:
        print(f"SYSERR: Can't stat() file: {e.strerror}", file=sys.stderr)
        return
    if size >= g.config_info.operation.max_filesize:
        send_to_char(g, ch, "Sorry, the file is full right now.. try again later.\r\n")
        return
    entry = str_format(
        "@D[@WUser: @c{:<10}@D] [@WChar: @C{:<10}@D] [@WRoom: @G{:<4d}@D] [@WDate: @Y{:>6.6}@D]@b \n-----------@w\n{}\n@D-------------------------------@n\n",
        char_get_user(ch),
        char_get_name(ch),
        raw_or_none(ch.in_room),
        tmp[4:],
        text,
    )
    if not append_file(filename, entry):
        print("SYSERR: do_gen_write", file=sys.stderr)
        send_to_char(g, ch, "Could not open the file.  Sorry.\r\n")
        return
    send_to_char(g, ch, "Okay.  Thanks!\r\n")


@dataclass(frozen=True, slots=True)
class _gen_toggle:
    """A toggle flips one flag and reports the new state. `before` may refuse (it sends why and returns True); `after`
    adds to what was said."""

    subcmd: int
    flip: Callable[[GameWorld, char_data], bool] | None
    off: str
    on: str
    before: Callable[[GameWorld, char_data], bool] | None = None
    after: Callable[[GameWorld, char_data], None] | None = None


def _prf(flag: pref_flag) -> Callable[[GameWorld, char_data], bool]:
    return lambda g, ch: char_prf_toggle(g, ch, flag)


def _aff(flag: aff_flag) -> Callable[[GameWorld, char_data], bool]:
    return lambda g, ch: char_aff_toggle(ch, flag)


def _slow_nameserver(g: GameWorld, ch: char_data) -> bool:
    op = g.config_info.operation
    op.nameserver_is_slow = not op.nameserver_is_slow
    return op.nameserver_is_slow


def _track_doors(g: GameWorld, ch: char_data) -> bool:
    play = g.config_info.play
    play.track_through_doors = not play.track_through_doors
    return play.track_through_doors


def _afk_announce(g: GameWorld, ch: char_data) -> None:
    if char_prf_flagged(g, ch, pref_flag.afk):
        act(g, "$n has gone AFK.", True, ch, None, None, act_target(act_to.room))
        return
    act(g, "$n has come back from AFK.", True, ch, None, None, act_target(act_to.room))
    if has_mail(g, char_get_idnum(ch)):
        send_to_char(g, ch, "You have mail waiting.\r\n")


def _immortals_only(g: GameWorld, ch: char_data) -> bool:
    if char_get_admlevel(ch) >= ADMLVL_IMMORT:
        return False
    send_to_char(g, ch, "Immortals only, sorry.\r\n")
    return True


def _buildwalk_log(g: GameWorld, ch: char_data) -> None:
    mudlog(
        g,
        LOG_CMP,
        char_get_level(ch),
        True,
        "OLC: {} turned buildwalk {}. Allowed zone {:d}",
        char_get_name(ch),
        "on" if char_prf_flagged(g, ch, pref_flag.buildwalk) else "off",
        raw_or_none(char_get_olc_zone(g, ch)),
    )


def _cannot_hide(g: GameWorld, ch: char_data) -> bool:
    ki_user = char_get_preference(ch) == PREFERENCE_KI
    if (
        (char_get_charge(ch) > 0 and not ki_user)
        or (char_get_charge(ch) > getMaxKI(g, ch) * 0.1 and ki_user)
        or char_plr_flagged(ch, player_flag.powerup)
        or char_aff_flagged(ch, aff_flag.flying)
    ):
        send_to_char(g, ch, "You stand out too much to hide right now!\r\n")
        return True
    if char_plr_flagged(ch, player_flag.healt):
        send_to_char(g, ch, "You are inside a healing tank!\r\n")
        return True
    if char_get_skill(ch, SKILL_HIDE):
        return False
    if slot_count(ch) + 1 > char_get_skill_slots(ch):
        send_to_char(g, ch, "@RYou need more skill slots in order to learn this skill.@n\r\n")
        return True
    send_to_char(g, ch, "@GYou learn the very minimal basics to hiding.@n\r\n")
    char_set_skills_base(ch, SKILL_HIDE, rand_number(g, 1, 5))
    return False


def _compression_disabled(g: GameWorld, ch: char_data) -> bool:
    if g.config_info.play.enable_compression:
        return False
    send_to_char(g, ch, "Sorry, compression is globally disabled.\r\n")
    return True


def _test_mode(g: GameWorld, ch: char_data) -> bool:
    """Testing mode reports itself, so it never reaches the table's messages."""
    if char_get_admlevel(ch) < 1:
        send_to_char(g, ch, "You are not an immortal.\r\n")
        return True
    char_prf_toggle(g, ch, pref_flag.test)
    send_to_char(g, ch, "Okay. Testing is now: {}\r\n", "On" if char_prf_flagged(g, ch, pref_flag.test) else "Off")
    if char_prf_flagged(g, ch, pref_flag.test):
        send_to_char(g, ch, "Make sure to remove nohassle as well.\r\n")
    return True


_GEN_TOGGLES = (
    _gen_toggle(
        SCMD_NOSUMMON,
        _prf(pref_flag.summonable),
        "You are now safe from summoning by other players.\r\n",
        "You may now be summoned by other players.\r\n",
    ),
    _gen_toggle(SCMD_NOHASSLE, _prf(pref_flag.nohassle), "Nohassle disabled.\r\n", "Nohassle enabled.\r\n"),
    _gen_toggle(SCMD_BRIEF, _prf(pref_flag.brief), "Brief mode off.\r\n", "Brief mode on.\r\n"),
    _gen_toggle(SCMD_COMPACT, _prf(pref_flag.compact), "Compact mode off.\r\n", "Compact mode on.\r\n"),
    _gen_toggle(SCMD_NOTELL, _prf(pref_flag.notell), "You can now hear tells.\r\n", "You are now deaf to tells.\r\n"),
    _gen_toggle(
        SCMD_NOAUCTION, _prf(pref_flag.noauct), "You can now hear newbie.\r\n", "You are now deaf to newbie.\r\n"
    ),
    _gen_toggle(SCMD_DEAF, _prf(pref_flag.deaf), "You can now hear shouts.\r\n", "You are now deaf to shouts.\r\n"),
    _gen_toggle(SCMD_NOGOSSIP, _prf(pref_flag.nogoss), "You can now hear ooc.\r\n", "You are now deaf to ooc.\r\n"),
    _gen_toggle(
        SCMD_NOGRATZ,
        _prf(pref_flag.nogratz),
        "You can now hear the congratulation messages.\r\n",
        "You are now deaf to the congratulation messages.\r\n",
    ),
    _gen_toggle(
        SCMD_NOWIZ,
        _prf(pref_flag.nowiz),
        "You can now hear the Wiz-channel.\r\n",
        "You are now deaf to the Wiz-channel.\r\n",
    ),
    _gen_toggle(
        SCMD_QUEST,
        _prf(pref_flag.quest),
        "You are no longer part of the Quest.\r\n",
        "Okay, you are part of the Quest!\r\n",
    ),
    _gen_toggle(
        SCMD_ROOMFLAGS,
        _prf(pref_flag.roomflags),
        "You will no longer see the room flags.\r\n",
        "You will now see the room flags.\r\n",
    ),
    _gen_toggle(
        SCMD_NOREPEAT,
        _prf(pref_flag.norepeat),
        "You will now have your communication repeated.\r\n",
        "You will no longer have your communication repeated.\r\n",
    ),
    _gen_toggle(SCMD_HOLYLIGHT, _prf(pref_flag.holylight), "HolyLight mode off.\r\n", "HolyLight mode on.\r\n"),
    _gen_toggle(
        SCMD_SLOWNS,
        _slow_nameserver,
        "Nameserver_is_slow changed to NO; IP addresses will now be resolved.\r\n",
        "Nameserver_is_slow changed to YES; sitenames will no longer be resolved.\r\n",
    ),
    _gen_toggle(SCMD_AUTOEXIT, _prf(pref_flag.autoexit), "Autoexits disabled.\r\n", "Autoexits enabled.\r\n"),
    _gen_toggle(
        SCMD_TRACK, _track_doors, "Will no longer track through doors.\r\n", "Will now track through doors.\r\n"
    ),
    _gen_toggle(
        SCMD_BUILDWALK,
        _prf(pref_flag.buildwalk),
        "Buildwalk Off.\r\n",
        "Buildwalk On.\r\n",
        _immortals_only,
        _buildwalk_log,
    ),
    _gen_toggle(
        SCMD_AFK, _prf(pref_flag.afk), "AFK flag is now off.\r\n", "AFK flag is now on.\r\n", None, _afk_announce
    ),
    _gen_toggle(
        SCMD_AUTOASSIST,
        _prf(pref_flag.autoassist),
        "You will no longer Auto-Assist.\r\n",
        "You will now Auto-Assist.\r\n",
    ),
    _gen_toggle(SCMD_AUTOLOOT, _prf(pref_flag.autoloot), "Autoloot disabled.\r\n", "Autoloot enabled.\r\n"),
    _gen_toggle(SCMD_AUTOGOLD, _prf(pref_flag.autogold), "Autogold disabled.\r\n", "Autogold enabled.\r\n"),
    _gen_toggle(
        SCMD_CLS, _prf(pref_flag.cls), "Will no longer clear screen in OLC.\r\n", "Will now clear screen in OLC.\r\n"
    ),
    _gen_toggle(SCMD_AUTOSPLIT, _prf(pref_flag.autosplit), "Autosplit disabled.\r\n", "Autosplit enabled.\r\n"),
    _gen_toggle(SCMD_AUTOSAC, _prf(pref_flag.autosac), "Autosac disabled.\r\n", "Autosac enabled.\r\n"),
    _gen_toggle(
        SCMD_SNEAK,
        _aff(aff_flag.sneak),
        "You will no longer attempt to be sneaky.\r\n",
        "You will try to move as silently as you can.\r\n",
    ),
    _gen_toggle(
        SCMD_HIDE,
        _aff(aff_flag.hide),
        "You will no longer attempt to stay hidden.\r\n",
        "You will try to stay hidden.\r\n",
        _cannot_hide,
    ),
    _gen_toggle(
        SCMD_AUTOMEM,
        _prf(pref_flag.automem),
        "You will no longer automatically memorize spells in your list.\r\n",
        "You will automatically memorize spells in your list.\r\n",
    ),
    _gen_toggle(
        SCMD_VIEWORDER,
        _prf(pref_flag.vieworder),
        "Viewing newest board messages at top of list.\r\n",
        "Viewing newest board messages at bottom of list.\r\n",
    ),
    _gen_toggle(
        SCMD_NOCOMPRESS,
        _prf(pref_flag.nocompress),
        "Compression will be used if your client supports it.\r\n",
        "Compression will not be used even if your client supports it.\r\n",
        _compression_disabled,
    ),
    _gen_toggle(SCMD_TEST, None, "", "", _test_mode),
    _gen_toggle(
        SCMD_WHOHIDE,
        _prf(pref_flag.hide),
        "You are no longer hidden from view on the who list and public channels.\r\n",
        "You are now hidden from view on the who list and public channels.\r\n",
    ),
    _gen_toggle(
        SCMD_NMWARN,
        _prf(pref_flag.nmwarn),
        "You will now be told that you have mail on prompt.\r\n",
        "You will no longer be told that you have mail on prompt.\r\n",
    ),
    _gen_toggle(
        SCMD_HINTS,
        _prf(pref_flag.hints),
        "You will no longer receive automatic hints.\r\n",
        "You will now receive automatic hints.\r\n",
    ),
    _gen_toggle(
        SCMD_NODEC,
        _prf(pref_flag.nodec),
        "Screen Reader Friendly Mode Deactivated.\r\n",
        "Screen Reader Friendly Mode Activated..\r\n",
    ),
    _gen_toggle(
        SCMD_NOEQSEE,
        _prf(pref_flag.noeqsee),
        "You will now see equipment when looking at someone.\r\n",
        "You will no longer see equipment when looking at someone.\r\n",
    ),
    _gen_toggle(
        SCMD_NOMUSIC,
        _prf(pref_flag.nomusic),
        "You will now listen to the music channel.\r\n",
        "You will no longer listen to the music channel.\r\n",
    ),
    _gen_toggle(
        SCMD_NOPARRY,
        _prf(pref_flag.noparry),
        "You will now parry attacks.\r\n",
        "You will no longer parry attacks.\r\n",
    ),
    _gen_toggle(
        SCMD_LKEEP,
        _prf(pref_flag.lkeep),
        "You will no longer keep cybernetic limbs with death.\r\n",
        "You will now keep cybernetic limbs with death.\r\n",
    ),
    _gen_toggle(
        SCMD_CARVE,
        _prf(pref_flag.carve),
        "You will no longer worry about acquiring steaks from animals.\r\n",
        "You will now acquire steaks from animal if you can.\r\n",
    ),
    _gen_toggle(
        SCMD_NOGIVE,
        _prf(pref_flag.nogive),
        "You will now accept things being given to you.\r\n",
        "You will no longer accept things being given to you.\r\n",
    ),
    _gen_toggle(
        SCMD_INSTRUCT,
        _prf(pref_flag.instruct),
        "You will no longer instruct those you spar with.\r\n",
        "You will now instruct those you spar with.\r\n",
    ),
    _gen_toggle(
        SCMD_GHEALTH,
        _prf(pref_flag.ghealth),
        "You will no longer view group health.\r\n",
        "You will now view group health.\r\n",
    ),
    _gen_toggle(
        SCMD_IHEALTH,
        _prf(pref_flag.ihealth),
        "You will no longer view item health.\r\n",
        "You will now view item health.\r\n",
    ),
)
assert all(t.subcmd == i for i, t in enumerate(_GEN_TOGGLES)), "_GEN_TOGGLES is indexed by subcmd"


@ported("do_gen_tog")
def do_gen_tog(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch):
        return
    if subcmd < 0 or subcmd >= len(_GEN_TOGGLES):
        mud_log("SYSERR: Unknown subcmd {:d} in do_gen_toggle.", subcmd)
        return
    toggle = _GEN_TOGGLES[subcmd]
    if toggle.before is not None and toggle.before(g, ch):
        return
    on = nn(toggle.flip)(g, ch)
    if toggle.after is not None:
        toggle.after(g, ch)
    send_to_char(g, ch, "{}", toggle.on if on else toggle.off)


# What file can show, to immortals of at least the level
_FILES: tuple[tuple[str, int, str], ...] = (
    ("none", 6, "Does Nothing"),
    ("bug", ADMLVL_IMMORT, "../data/misc/bugs"),
    ("typo", ADMLVL_IMMORT, "../data/misc/typos"),
    ("report", ADMLVL_IMMORT, "../data/misc/ideas"),
    ("xnames", 4, "../data/misc/xnames"),
    ("levels", 4, "../log/levels"),
    ("rip", 4, "../log/rip"),
    ("players", 4, "../log/newplayers"),
    ("rentgone", 4, "../log/rentgone"),
    ("errors", 4, "../log/errors"),
    ("godcmds", 4, "../log/godcmds"),
    ("syslog", ADMLVL_IMMORT, "../syslog"),
    ("crash", ADMLVL_IMMORT, "../syslog.CRASH"),
    ("immlog", ADMLVL_IMMORT, "../data/misc/request"),
    ("customs", ADMLVL_IMMORT, "../data/misc/customs"),
    ("todo", 5, "../todo"),
)


@ported("do_file")
def do_file(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    argument = skip_spaces(argument)
    if not argument:
        buf = "USAGE: file <option> <num lines>\r\n\r\nFile options:\r\n"
        for name, level, path in _FILES[1:]:  # quirk: listed by level, not admin level
            if level <= char_get_level(ch):
                buf += str_format("{:<15}{}\r\n", name, path)
        send_to_char(g, ch, buf)
        return
    field_, rest = take_arg(argument)
    value, rest = take_arg(rest)

    f = next((row for row in _FILES if row[0].startswith(field_)), None)
    if f is None:
        send_to_char(g, ch, "That is not a valid option!\r\n")
        return
    if char_get_admlevel(ch) < f[1]:
        send_to_char(g, ch, "You are not godly enough to view that file!\r\n")
        return
    req_lines = parse_int(value) if value else 15  # default is the last 15 lines

    try:
        req_file = text_reader.open(f[2])
    except load_error:
        mudlog(g, LOG_BRF, ADMLVL_IMPL, True, "SYSERR: Error opening file {} using 'file' command.", f[2])
        return
    # Counted as the get_line() loop counted them: a line with no line end at the end of the file isn't (quirk)
    start = req_file.here()
    lines = line_cursor(req_file)
    num_lines = 0
    lines.next()
    while not lines.eof:
        num_lines += 1
        lines.next()
    req_file.go_back(start)
    req_lines = min(req_lines, num_lines, 5000)

    buf = ""
    cur_line = 0
    again = line_cursor(req_file)
    again.next()
    while not again.eof:
        cur_line += 1
        if cur_line > num_lines - req_lines:
            buf += str_format("{}\r\n", again.line)
        again.next()
    send_to_char(g, ch, buf)

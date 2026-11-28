"""Scouters, SNET, telepathy and eavesdropping, as libs/dbat/src/commands/other/scouter.cpp (split from act.other.c):
telepathy, eavesdrop, snet, scouter, and check_eq (the training commands' check for what ch can still wear)."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from fractions import Fraction

from dbat.commands.act_item import perform_remove
from dbat.commands.cmdargs import find_char, reject
from dbat.commands.command import ported
from dbat.commands.informative.help import add_history
from dbat.commands.informative.look import look_at_room
from dbat.commands.informative.rp import readIntro
from dbat.consts import (
    BFS_ALREADY_THERE,
    BFS_ERROR,
    BFS_NO_PATH,
    BONUS_MUTE,
    CON_PLAYING,
    HIST_SNET,
    NUM_WEARS,
    POS_SLEEPING,
    SKILL_EAVESDROP,
    SKILL_TELEPATHY,
    WEAR_EYE,
    WEAR_WIELD1,
    WEAR_WIELD2,
    act_to,
    aff_flag,
    dirs,
    exit_flag,
    extra_flag,
    find_flag,
    player_flag,
    room_flag,
)
from dbat.db.players.pfile import save_char
from dbat.entities.accessors import (
    char_get_admlevel,
    char_get_aff_abils_cha,
    char_get_aff_abils_con,
    char_get_aff_abils_dex,
    char_get_aff_abils_intel,
    char_get_aff_abils_str,
    char_get_aff_abils_wis,
    char_get_alignment,
    char_get_bank_gold,
    char_get_bonuses,
    char_get_charge,
    char_get_equipment,
    char_get_gold,
    char_get_id,
    char_get_in_room,
    char_get_limb_condition,
    char_get_listenroom,
    char_get_mindlink,
    char_get_mobcharge,
    char_get_position,
    char_get_voice,
    char_set_eavesdir,
    char_set_linker,
    char_set_listenroom,
    char_set_mindlink,
    exit_keyword,
    obj_get_scoutfreq,
    obj_set_scoutfreq,
)
from dbat.entities.character_utils import (
    char_aff_flagged,
    char_aff_set,
    char_get_exit,
    char_get_level,
    char_get_name,
    char_get_skill,
    char_get_user,
    char_has_arms,
    char_in_arena,
    char_in_zone,
    char_is_android,
    char_is_npc,
    char_plr_flagged,
    char_sensei_name,
    char_true_race_name,
    decCurKI,
    get_i_name,
    getCurKI,
    getCurPL,
    getCurST,
    getMaxKI,
    getMaxST,
    improve_skill,
    know_skill,
    planet_check,
    reveal_hiding,
    send_to_char,
    send_to_imm,
    sense_location,
)
from dbat.entities.extract import extract_obj
from dbat.entities.iterate import char_inventory, each_desc
from dbat.entities.object_utils import obj_extra_flagged
from dbat.entities.objects import obj_get_vnum
from dbat.entities.room_utils import room_flagged
from dbat.net.messages import act, act_msgs, act_target, act_triple
from dbat.structs import GameWorld, char_data, descriptor_data, obj_data, obj_vnum, room_vnum
from dbat.systems.graph import find_first_step
from dbat.systems.search import search_target
from dbat.util.args import skip_spaces, take_arg, take_word
from dbat.util.cfloat import long_double_div, long_double_times
from dbat.util.cint import cdiv, int32
from dbat.util.formatting import str_format
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import CAP, add_commas, fname, parse_int, search_block, str_eq_nocase
from dbat.vnum import opt_ge, opt_gt, opt_le

__all__ = ["check_eq", "do_eavesdrop", "do_scouter", "do_snet", "do_telepathy"]

_SENSELESS = "Oh that makes a lot of sense...\r\n"
_ARTIFICIAL = "You can't touch the mind of such an artificial being.\r\n"
_MINDLESS = "You can't touch the mind of such a thing.\r\n"


def _telepathy_cost(g: GameWorld, ch: char_data) -> None:
    """What any use of telepathy costs"""
    decCurKI(g, ch, cdiv(getMaxKI(g, ch), 40), 0)


def _telepathy_far(g: GameWorld, ch: char_data, target: str) -> None:
    """telepathy far: looking at the room vict is in through their eyes"""
    if char_is_npc(ch):
        return
    vict = find_char(g, ch, search_target(target), find_flag.char_world, "Look through who's eyes?\r\n")
    if reject(vict, g, ch):
        return
    refusal = ""
    if vict is ch:
        refusal = _SENSELESS
    elif char_is_npc(vict):
        refusal = _MINDLESS
    elif char_get_admlevel(vict) > char_get_admlevel(ch):
        refusal = "Their mental power oustrips your's by unfathomable measurements!\r\n"
    elif char_aff_flagged(ch, aff_flag.shocked):
        refusal = "Your mind has been shocked by telepathic feedback! You are not able to use telepathy right now.\r\n"
    elif char_is_android(vict):
        refusal = _ARTIFICIAL
    elif char_get_skill(vict, SKILL_TELEPATHY) + char_get_aff_abils_intel(vict) > char_get_skill(
        ch, SKILL_TELEPATHY
    ) + char_get_aff_abils_intel(ch):
        refusal = "They throw off your attempt with their own telepathic abilities!\r\n"
    elif char_get_in_room(ch) == char_get_in_room(vict):
        refusal = "They are in the same room as you!\r\n"
    elif char_aff_flagged(vict, aff_flag.blind):
        refusal = "They are blind!\r\n"
    elif char_plr_flagged(vict, player_flag.eyec):
        refusal = "Their eyes are closed!\r\n"
    if refusal:
        send_to_char(g, ch, refusal)
        return
    look_at_room(g, char_get_in_room(vict), ch, 0)
    send_to_char(g, ch, "You see all this through their eyes!\r\n")
    if char_get_aff_abils_intel(vict) > char_get_aff_abils_intel(ch):
        send_to_char(g, ch, "You feel like someone was using your mind for something...\r\n")
    _telepathy_cost(g, ch)


def _telepathy_link(g: GameWorld, ch: char_data, target: str) -> None:
    """telepathy link: breaking the link ch has, or making one with vict"""
    if char_is_npc(ch):
        return
    linked = char_get_mindlink(g, ch)
    if linked is not None:
        act_triple(
            g,
            act_msgs(
                "@CYou remove the link your mind had with @w$N.@n",
                "@w$n@C removes the link $s mind had with yours.@n",
                "",
                True,
            ),
            ch,
            None,
            linked,
        )
        char_set_mindlink(linked, None)
        char_set_mindlink(ch, None)
        char_set_linker(ch, False)
        return
    vict = find_char(g, ch, search_target(target), find_flag.char_world, "Link with the mind of who?\r\n")
    if reject(vict, g, ch):
        return
    refusal = ""
    if vict is ch:
        refusal = _SENSELESS
    elif char_is_npc(vict):
        refusal = _MINDLESS
    elif char_is_android(vict):
        refusal = _ARTIFICIAL
    elif char_get_skill(vict, SKILL_TELEPATHY):
        refusal = "Kinda pointless when you are both telepathic huh?\r\n"
    elif char_get_mindlink(g, vict) is not None:
        refusal = "Someone else is already telepathically linked with them.\r\n"
    if refusal:
        send_to_char(g, ch, refusal)
        return
    if char_get_skill(ch, SKILL_TELEPATHY) < axion_dice(g, int(char_get_aff_abils_intel(vict) * 0.1)):
        act(
            g,
            "@R$n@r tried to link $s mind with yours, but you manage to force a break in the link!@n",
            False,
            ch,
            None,
            vict,
            act_target(act_to.vict),
        )
        act(
            g,
            "@R$N@r manages to sense the intrusion and with $S intelligence push you out!@n",
            False,
            ch,
            None,
            vict,
            act_target(act_to.actor),
        )
        return
    act_triple(
        g,
        act_msgs(
            "@CYou link your mind with @w$N.@n",
            "@w$n@C links $s mind with yours. You can speak your thoughts to $m with 'think'.@n",
            "",
            True,
        ),
        ch,
        None,
        vict,
    )
    send_to_char(g, vict, "@wIf this is undesirable, Try: meditate break@n\r\n")
    char_set_mindlink(vict, ch)
    char_set_mindlink(ch, vict)
    char_set_linker(ch, True)


# The word for an alignment: the first whose bound it is above
_ALIGNMENTS: tuple[tuple[int, str], ...] = (
    (999, "Saint         "), (750, "Extremely Good"), (500, "Really Good   "), (250, "Good          "),
    (100, "Pretty Good   "), (50, "Sorta Good    "), (-50, "Neutral       "), (-100, "Sorta Evil    "),
    (-500, "Pretty Evil   "), (-751, "Evil          "), (-(2**31), "Extremely Evil"),  # INT_MIN
)  # fmt: skip


def _telepathy_read(g: GameWorld, ch: char_data, target: str) -> None:
    """telepathy read: what vict, in the room, is"""
    vict = find_char(g, ch, search_target(target), find_flag.char_room, "Read the mind of who?\r\n")
    if reject(vict, g, ch):
        return
    if vict is ch:
        send_to_char(g, ch, _SENSELESS)
        return
    if char_is_android(vict):
        send_to_char(g, ch, _ARTIFICIAL)
        return
    if axion_dice(g, 0) > char_get_skill(ch, SKILL_TELEPATHY):
        _telepathy_cost(g, ch)
        act(
            g,
            "@wYou attempt to read $N's@w mind, but fail to see it clearly.@n",
            True,
            ch,
            None,
            vict,
            act_target(act_to.actor),
        )
        if rand_number(g, 1, 15) >= 14 and not char_aff_flagged(ch, aff_flag.shocked):
            act(g, "@MYour mind has been shocked!@n", True, ch, None, None, act_target(act_to.actor))
            char_aff_set(ch, aff_flag.shocked, True)
        else:
            improve_skill(g, ch, SKILL_TELEPATHY, 0)
        return
    if char_get_skill(vict, SKILL_TELEPATHY) >= char_get_skill(ch, SKILL_TELEPATHY) and rand_number(g, 1, 2) == 2:
        _telepathy_cost(g, ch)
        act_triple(
            g,
            act_msgs(
                "@wYou fail to read @c$N's@w mind and they seemed to have noticed the attempt!@n",
                "@C$n@w attempts to read your mind, but you resist and force $m out!@n",
                "",
                True,
            ),
            ch,
            None,
            vict,
        )
        improve_skill(g, ch, SKILL_TELEPATHY, 0)
        return
    send_to_char(g, ch, "@wYou peer into their mind:\r\n")
    _telepathy_cost(g, ch)
    send_to_char(g, ch, "@GName      @D: @W{}@n\r\n", char_get_name(vict))
    send_to_char(g, ch, "@GRace      @D: @W{}@n\r\n", char_true_race_name(vict))
    send_to_char(g, ch, "@GSensei    @D: @W{}@n\r\n", char_sensei_name(vict))
    send_to_char(g, ch, "@GStr       @D: @W{:d}@n\r\n", char_get_aff_abils_str(vict))
    send_to_char(g, ch, "@GCon       @D: @W{:d}@n\r\n", char_get_aff_abils_con(vict))
    send_to_char(g, ch, "@GInt       @D: @W{:d}@n\r\n", char_get_aff_abils_intel(vict))
    send_to_char(g, ch, "@GWis       @D: @W{:d}@n\r\n", char_get_aff_abils_wis(vict))
    send_to_char(g, ch, "@GSpd       @D: @W{:d}@n\r\n", char_get_aff_abils_cha(vict))
    send_to_char(g, ch, "@GAgi       @D: @W{:d}@n\r\n", char_get_aff_abils_dex(vict))
    send_to_char(g, ch, "@GZenni     @D: @W{}@n\r\n", add_commas(char_get_gold(vict)))
    send_to_char(g, ch, "@GBank Zenni@D: @W{}@n\r\n", add_commas(char_get_bank_gold(vict)))
    alignment = char_get_alignment(vict)
    send_to_char(g, ch, "@GAlignment @D: @w{}@n\r\n", next(word for above, word in _ALIGNMENTS if alignment > above))
    improve_skill(g, ch, SKILL_TELEPATHY, 0)


def _telepathy_send(g: GameWorld, ch: char_data, target: str, message: str, argument: str) -> None:
    """telepathy (target) (message), or to whoever ch is linked with, all of what they typed"""
    vict = char_get_mindlink(g, ch)
    if vict is None:
        found = find_char(g, ch, search_target(target), find_flag.char_world, "Send your thoughts to who?\r\n")
        if reject(found, g, ch):
            return
        vict = found
    else:
        message = argument
    if vict is ch:
        send_to_char(g, ch, _SENSELESS)
        return
    if char_is_android(vict):
        send_to_char(g, ch, _ARTIFICIAL)
        return
    send_to_char(g, ch, "@WYou tell @c{}@W telepathically, @w'@C{}@w'@n\r\n", char_get_name(vict), message)
    send_to_char(g, vict, "@c{}@W talks to you telepathically, @w'@C{}@w'@n\r\n", char_get_name(ch), message)
    send_to_imm(
        g,
        str_format(
            "@GTELEPATHY: @C{}@G telepaths @c{}, @W'@w{}@W'@n",
            char_get_name(ch) if char_get_admlevel(ch) > 0 else char_get_user(ch),
            char_get_name(vict) if char_get_admlevel(vict) > 0 else char_get_user(vict),
            message,
        ),
    )
    _telepathy_cost(g, ch)


@ported("do_telepathy")
def do_telepathy(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, rest = take_word(argument)
    arg2 = skip_spaces(rest)

    if not know_skill(g, ch, SKILL_TELEPATHY):
        return
    if char_in_arena(g, ch):
        send_to_char(g, ch, "Lol, no.\r\n")
        return
    if not arg:
        send_to_char(
            g,
            ch,
            "Syntax: telepathy [ read ] (target)\r\n        telepathy [ link ] (target)\r\n        telepathy [  far ] (target)\r\n        telepathy (target) (message)\r\n",
        )
        return
    if getCurKI(g, ch) < cdiv(getMaxKI(g, ch), 40):
        send_to_char(g, ch, "You do not have enough ki to focus your mental abilities.\r\n")
        return
    if arg == "far":
        _telepathy_far(g, ch, arg2)
    elif arg == "link":
        _telepathy_link(g, ch, arg2)
    elif arg == "read":
        _telepathy_read(g, ch, arg2)
    else:
        _telepathy_send(g, ch, arg, arg2, argument)


@ported("do_eavesdrop")
def do_eavesdrop(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    buf, _ = take_arg(argument)

    if opt_gt(char_get_listenroom(ch), room_vnum(0)):
        send_to_char(g, ch, "You stop eavesdropping.\r\n")
        char_set_listenroom(ch, room_vnum(0))
        char_set_eavesdir(ch, -1)
        return
    if not buf:
        send_to_char(g, ch, "In which direction would you like to eavesdrop?\r\n")
        return
    dir_ = search_block(buf, dirs, False)
    if dir_ < 0:
        send_to_char(g, ch, "Which directions is that?\r\n")
        return
    if not know_skill(g, ch, SKILL_EAVESDROP):
        return
    ex = char_get_exit(g, ch, dir_)
    if ex is None:
        send_to_char(g, ch, "There is not a room there...\r\n")
    elif ex.exit_info.test(exit_flag.closed) and exit_keyword(ex):
        send_to_char(g, ch, "The {} is closed.\r\n", fname(exit_keyword(ex)))
    else:
        char_set_listenroom(ch, ex.to_room)
        char_set_eavesdir(ch, dir_)
        send_to_char(g, ch, "Okay.\r\n")


def check_eq(g: GameWorld, ch: char_data) -> None:
    """Takes off the first thing ch can no longer wear: broken, or held by an arm they've lost"""
    for i in range(NUM_WEARS):
        obj = char_get_equipment(ch, i)
        if obj is None:
            continue
        if obj_extra_flagged(obj, extra_flag.broken):
            to_char = "@W$p@W falls apart and you remove it.@n"
            to_room = "@W$p@W falls apart and @C$n@W remove it.@n"
        elif obj is char_get_equipment(ch, WEAR_WIELD1) and char_get_limb_condition(ch, 0) <= 0:
            to_char = "@WWithout your right arm you let go of @c$p@W!@n"
            to_room = "@C$n@W lets go of @c$p@W!@n"
        elif obj is char_get_equipment(ch, WEAR_WIELD2) and char_get_limb_condition(ch, 1) <= 0:
            to_char = "@WWithout your left arm you let go of @c$p@W!@n"
            to_room = "@C$n@W lets go of @c$p@W!@n"
        else:
            continue
        act(g, to_char, False, ch, obj, None, act_target(act_to.actor))
        act(g, to_room, False, ch, obj, None, act_target(act_to.room))
        perform_remove(g, ch, i)
        return


def _has_scanner(g: GameWorld, ch: char_data) -> bool:
    return any(obj_get_vnum(g, obj) == obj_vnum(13600) for obj in char_inventory(g, ch))


def _in_pocket_dimension(room: room_vnum | None) -> bool:
    return opt_ge(room, room_vnum(19800)) and opt_le(room, room_vnum(19899))


def _snet_blocked(g: GameWorld, ch: char_data) -> str:
    """Where a scouter's message can't come from"""
    room = char_get_in_room(ch)
    if room_flagged(g, room, room_flag.hbtc):
        return "This is a different dimension!\r\n"
    if char_in_arena(g, ch):
        return "Lol, no.\r\n"
    if room_flagged(g, room, room_flag.past):
        return "This is the past, you can't talk on scouter net!\r\n"
    if room_flagged(g, room, room_flag.hell):
        return "The fire eats your transmission!\r\n"
    if _in_pocket_dimension(room):
        return "Your signal will not be able to escape the walls of the pocket dimension.\r\n"
    return ""


def _snet_reaches(g: GameWorld, ch: char_data, d: descriptor_data) -> bool:
    """Whether a mortal with a scouter is where ch's message can reach them"""
    assert d.character is not None
    from_, there = char_get_in_room(ch), char_get_in_room(d.character)
    if d.connected != CON_PLAYING or there == from_:
        return False
    if room_flagged(g, there, room_flag.hbtc) or room_flagged(g, there, room_flag.past):
        return False
    # the afterlife only hears the afterlife, and the living only the living
    if room_flagged(g, there, room_flag.rhell) != room_flagged(g, from_, room_flag.rhell) or room_flagged(
        g, there, room_flag.al
    ) != room_flagged(g, from_, room_flag.al):
        return False
    if char_get_position(d.character) == POS_SLEEPING:
        return False
    return not _in_pocket_dimension(there)


_BAND, _BROADCAST, _CALL = range(3)


@ported("do_snet")
def do_snet(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, rest = take_word(argument)
    arg2 = skip_spaces(rest)

    blocked = _snet_blocked(g, ch)
    if blocked:
        send_to_char(g, ch, blocked)
        return
    obj = char_get_equipment(ch, WEAR_EYE)
    if obj is None:
        send_to_char(g, ch, "You do not have a scouter on.\r\n")
        return
    if not arg:
        send_to_char(g, ch, "[Syntax] snet < [1-999] | check | #(scouter number) | * message | message>\r\n")
        return

    call = -1
    if "#" in arg:
        arg = arg.replace("#", "")
        call = parse_int(arg)
        if call <= -1:
            send_to_char(g, ch, "Call what personal scouter number?\r\n")
            return
    if str_eq_nocase(arg, "check"):
        send_to_char(g, ch, "Your personal scouter number is: {:d}\r\n", char_get_id(ch))
        return
    channel = parse_int(arg) if call <= -1 else 0
    if channel > 0:
        obj_set_scoutfreq(obj, min(channel, 999))
        act(g, "@wYou push some buttons on $p@w and change its channel.", True, ch, obj, None, act_target(act_to.actor))
        act(
            g,
            "@C$n@w pushes some buttons on $p@w and changes its channel.",
            True,
            ch,
            obj,
            None,
            act_target(act_to.room),
        )
        return
    if char_get_bonuses(ch, BONUS_MUTE) > 0:
        send_to_char(g, ch, "You are unable to speak though.\r\n")
        return
    if obj_get_scoutfreq(obj) == 0:
        obj_set_scoutfreq(obj, 1)

    # said on the scouter's frequency, broadcast to all of them ("*"), or a call to one scouter by its number
    kind = _CALL if call > -1 else _BROADCAST if str_eq_nocase(arg, "*") else _BAND
    freq = obj_get_scoutfreq(obj)
    voice = char_get_voice(ch) or "A generic voice"

    def said() -> str:
        """quirk: CAP() capitalises arg itself, so on a band ch's own echo below is capitalised only if someone heard
        it"""
        nonlocal arg, arg2
        if kind == _BAND:
            arg = CAP(arg)
            return str_format("{} {}", arg, arg2)
        arg2 = CAP(arg2)
        return arg2

    band = str_format("@D[@WSNET FREQ@D: @Y{:d}@D]", freq)
    broadcast = str_format("@D[@WSNET FREQ@D: @Y{:d} @mBroadcast@D]", freq)
    reached = False

    for d in each_desc(g):
        who = d.character
        if who is None or who is ch:
            continue
        # It will always be heard and logged for admin.
        if char_get_admlevel(who) > 0:
            tag = (
                band
                if kind == _BAND
                else broadcast
                if kind == _BROADCAST
                else str_format("@D[@WCall to @R#@Y{:d}@D]", call)
            )
            hist = str_format("@C{} ({}) is heard, {} @G{}@n\r\n", voice, char_get_name(ch), tag, said())
            send_to_char(g, who, hist)
            add_history(g, who, hist, HIST_SNET)
            continue
        if not _snet_reaches(g, ch, d):
            continue
        theirs = char_get_equipment(who, WEAR_EYE)
        if theirs is None:
            continue
        if obj_get_scoutfreq(theirs) == 0:
            obj_set_scoutfreq(theirs, 1)
        if kind == _BAND and obj_get_scoutfreq(theirs) == freq:
            tag = band
        elif kind == _BROADCAST:
            tag = broadcast
        elif kind == _CALL and char_get_id(who) == call:
            tag = str_format("@D[@R#@W{:d} @Ycalling YOU@D]", char_get_id(ch))
            reached = True
        else:
            continue
        hist = str_format(
            "@C{} is heard @W(@c{}@W), {} @G{}@n\r\n",
            voice,
            get_i_name(who, ch) if readIntro(who, ch) == 1 else "Unknown",
            tag,
            said(),
        )
        send_to_char(g, who, "{}", hist)
        add_history(g, who, hist, HIST_SNET)
        if _has_scanner(g, who):
            send_to_char(g, who, "@WScanner@D: @Y{}@n\r\n", sense_location(g, ch))

    reveal_hiding(g, ch, 3)
    if kind == _BAND:
        hist = str_format("@CYou {} @G{} {}@n\r\n", band, arg, arg2)
    elif kind == _BROADCAST:
        arg2 = CAP(arg2)
        hist = str_format("@CYou {} @G{}@n\r\n", broadcast, arg2)
    else:
        arg2 = CAP(arg2)
        hist = str_format("@CYou call @D[@R#@W{:d}@D] @G{}@n\r\n", call, arg2)
    send_to_char(g, ch, "{}", hist)
    add_history(g, ch, hist, HIST_SNET)
    act(
        g,
        str_format("@C$n@W says into $s scouter, '@G@G{}@W'@n\r\n", said()),
        True,
        ch,
        None,
        None,
        act_target(act_to.room),
    )
    if kind == _CALL:
        if not reached:
            send_to_char(g, ch, "@mThe transmission didn't reach them.@n\r\n")
    elif room_flagged(g, char_get_in_room(ch), room_flag.rhell) or room_flagged(g, char_get_in_room(ch), room_flag.al):
        send_to_char(g, ch, "@mThe transmission only reaches those who are in the afterlife.@n\r\n")


# What each kind of scouter can't read without overloading
_SCOUTER_LIMITS = ((extra_flag.bscouter, 150000), (extra_flag.mscouter, 5000000), (extra_flag.ascouter, 15000000))


def _beyond_scouter(g: GameWorld, scouter: obj_data, vict: char_data) -> bool:
    return any(obj_extra_flagged(scouter, flag) and getCurPL(g, vict) >= limit for flag, limit in _SCOUTER_LIMITS)


# The lines of a scouter's reading
_READING_EDGE = "@D|@1                                  @n@D|@n\r\n"
_READING_PL = "@D|@1@RP@r@1o@Rw@r@1e@1@Rr L@r@1e@Rv@r@1e@1@Rl@1@D:"
_READING_KI = "@D|@1@CC@c@1ha@1@Cr@c@1ge@1@Cd Ki @1@D:"
_READING_ST = "@D|@1@YS@y@1ta@1@Ym@y@1in@1@Ya    @1@D:"
_READING_EXTRA = "@D|@1@GE@g@1x@Gt@g@1r@Ga I@g@1nf@Go @D:"


def _reading_top(g: GameWorld, ch: char_data) -> None:
    send_to_char(g, ch, "@D,==================================|@n\r\n")
    send_to_char(g, ch, _READING_EDGE)
    send_to_char(g, ch, "@D|@1@RReading target...                 @n@D|@n\r\n")
    send_to_char(g, ch, _READING_EDGE)


def _reading_line(g: GameWorld, ch: char_data, label: str, value: str) -> None:
    send_to_char(g, ch, "{} @Y{:>21}@n@D|@n\r\n", label, value)


def _reading_error(g: GameWorld, ch: char_data, label: str) -> None:
    send_to_char(g, ch, "{}                 @RERROR@n@D|@n\r\n", label)


# How tired a stamina, in percent, looks: the first it's below
_STAMINAS = (
    (10, "Exhausted"),
    (25, "Extremely Tired"),
    (50, "Very Tired"),
    (75, "Tired"),
    (90, "Winded"),
    (100, "Untired"),
)

# What a scouter notices about someone beyond their numbers: an affect, or None for the player_flag.selfd flag
_NOTICED: tuple[tuple[aff_flag | None, str], ...] = (
    (aff_flag.zanzoken, "Zanzoken Prepared"),
    (aff_flag.hass, "Accelerated Arms"),
    (aff_flag.healglow, "Healing Glow Prepared"),
    (aff_flag.poison, "Poisoned"),
    (None, "Explosive Energy"),
)


def _scouter_scan(g: GameWorld, ch: char_data, obj: obj_data) -> None:
    """scouter scan: everyone on ch's planet, and the way to them or where they are"""
    count = 0
    for d in each_desc(g):
        who = d.character
        if (
            d.connected != CON_PLAYING
            or who is None
            or who is ch
            or char_is_android(who)
            or not planet_check(g, ch, who)
        ):
            continue
        pathway = ""
        dir_ = find_first_step(g, char_get_in_room(ch), char_get_in_room(who))
        if dir_ == BFS_ERROR:
            pathway = "@rERROR"
        elif dir_ == BFS_ALREADY_THERE:
            pathway = "@RHERE"
        elif dir_ == BFS_NO_PATH:  # quirk: these two are sent at once, and the reading after gets no way at all
            send_to_char(g, ch, "@MUNKNOWN")
        else:
            send_to_char(g, ch, "@G{}\r\n", dirs[dir_])
        same_zone = char_in_zone(g, ch) == char_in_zone(g, who)
        where = sense_location(g, who)
        if _beyond_scouter(g, obj, who):
            send_to_char(
                g, ch, "@D<@GPowerlevel Detected@D:@w ?????????@D> @w---> @C{}@n\r\n", pathway if same_zone else where
            )
        else:
            send_to_char(
                g,
                ch,
                "@D<@GPowerlevel Detected@D: [@Y{}@D]@w ---> @C{}@n\r\n",
                add_commas(getCurPL(g, who)),
                pathway if same_zone else where,
            )
        count += 1
    if count == 0:
        send_to_char(g, ch, "You didn't detect anyone of notice.\r\n")
    else:
        send_to_char(g, ch, "{:d} powerlevels detected.\r\n", count)


_POINTED = act_msgs("", "$n points $s scouter at you.", "$n points $s scouter at $N.")


@ported("do_scouter")
def do_scouter(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if not char_has_arms(g, ch):
        send_to_char(g, ch, "You have no available arms!\r\n")
        return
    obj = char_get_equipment(ch, WEAR_EYE)
    if obj is None:
        send_to_char(g, ch, "You do not even have a scouter!")
        return
    if not arg:
        send_to_char(g, ch, "[Syntax] scouter < target | scan>\r\n")
        return
    reveal_hiding(g, ch, 3)
    if str_eq_nocase("scan", arg):
        _scouter_scan(g, ch, obj)
        return
    vict = find_char(g, ch, search_target(arg), find_flag.char_room, "They don't seem to be here.\r\n")
    if reject(vict, g, ch):
        return

    if char_is_android(vict):
        act_triple(g, _POINTED, ch, None, vict)
        _reading_top(g, ch)
        _reading_error(g, ch, _READING_PL)
        _reading_error(g, ch, _READING_KI)
        _reading_error(g, ch, _READING_ST)
        send_to_char(g, ch, _READING_EDGE)
        _reading_error(g, ch, _READING_EXTRA)
        send_to_char(g, ch, _READING_EDGE)
        send_to_char(g, ch, "@D`==================================|@n\r\n")
        return
    if _beyond_scouter(g, obj, vict):
        act_triple(g, _POINTED, ch, None, vict)
        perform_remove(g, ch, WEAR_EYE)
        send_to_char(g, ch, "Your scouter overloads and explodes!\r\n")
        act(g, "$n's scouter explodes!", False, ch, None, None, act_target(act_to.room))
        extract_obj(g, obj)
        save_char(g, ch)
        return
    # a long double: the quotient and the product each rounded to 64 bits
    percent: Fraction = long_double_times(long_double_div(max(getCurST(g, vict), 1), max(getMaxST(g, vict), 1)), 100)
    act_triple(g, _POINTED, ch, None, vict)
    _reading_top(g, ch)
    _reading_line(g, ch, _READING_PL, add_commas(getCurPL(g, vict)))
    if not char_is_npc(vict):
        _reading_line(g, ch, _READING_KI, add_commas(char_get_charge(vict)))
    else:
        _reading_line(
            g,
            ch,
            _READING_KI,
            add_commas(
                int32(char_get_mobcharge(vict) * rand_number(g, char_get_level(ch) * 50, char_get_level(ch) * 200))
            ),
        )
    tiredness = next((word for below, word in _STAMINAS if percent < below), "Energetic")
    _reading_line(g, ch, _READING_ST, tiredness)
    send_to_char(g, ch, _READING_EDGE)
    send_to_char(g, ch, "{} ", _READING_EXTRA)
    noticed = False
    for aff, what in _NOTICED:
        if not char_aff_flagged(vict, aff) if aff is not None else not char_plr_flagged(vict, player_flag.selfd):
            continue
        send_to_char(g, ch, "{}@Y{:>21}@n@D|@n\n", "@D|@1             " if noticed else "", what)
        noticed = True
    if not noticed:
        send_to_char(g, ch, "@Y{:>21}@n@D|@n\n", "None Detected.")
    send_to_char(g, ch, _READING_EDGE)
    send_to_char(g, ch, "@D`==================================|@n\r\n")

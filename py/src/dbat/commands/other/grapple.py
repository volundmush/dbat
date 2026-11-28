"""Grappling and other physical actions, as libs/dbat/src/commands/other/grapple.cpp (split from act.other.c):
grapple, trip, rip, drag, stop, escape, block and steal.

Whatever hurts someone (hurt) raises until fighting is ported (P5h)."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dbat.commands.cmdargs import find_char, reject
from dbat.commands.command import ported
from dbat.consts import (
    ADMLVL_GRGOD,
    ADMLVL_NONE,
    ITEM_KEY,
    LOG_NRM,
    NUM_WEARS,
    POS_RESTING,
    POS_SITTING,
    POS_SLEEPING,
    POS_STANDING,
    PULSE_2SEC,
    PULSE_3SEC,
    PULSE_4SEC,
    SECT_WATER_NOSWIM,
    SECT_WATER_SWIM,
    SKILL_ABSORB,
    SKILL_GRAPPLE,
    SKILL_SLEIGHT_OF_HAND,
    SKILL_SPOT,
    SKILL_TRIP,
    act_to,
    aff_flag,
    extra_flag,
    find_flag,
    mob_flag,
    player_flag,
)
from dbat.dg.dg_triggers import give_otrigger, receive_mtrigger
from dbat.entities.accessors import (
    char_get_absorbby,
    char_get_absorbing,
    char_get_admlevel,
    char_get_aff_abils_dex,
    char_get_aff_abils_intel,
    char_get_aff_abils_str,
    char_get_blocked,
    char_get_blocks,
    char_get_carry_items,
    char_get_carry_weight,
    char_get_drag,
    char_get_dragged,
    char_get_equipment,
    char_get_fighting,
    char_get_gold,
    char_get_grap,
    char_get_grappled,
    char_get_grappling,
    char_get_in_room,
    char_get_inventory,
    char_get_invis_level,
    char_get_position,
    char_get_skill_slots,
    char_set_absorbby,
    char_set_absorbing,
    char_set_blocked,
    char_set_blocks,
    char_set_drag,
    char_set_dragged,
    char_set_gold,
    char_set_grap,
    char_set_grappled,
    char_set_grappling,
    char_set_position,
    char_set_wait,
    obj_get_name,
    obj_get_short_description,
    obj_get_type_flag,
    obj_get_weight,
)
from dbat.entities.character_utils import (
    can_kill,
    char_aff_flagged,
    char_aff_set,
    char_can_carry_n,
    char_can_see_obj,
    char_get_carrying,
    char_get_level,
    char_get_name,
    char_get_pc_weight,
    char_get_skill,
    char_get_speedi,
    char_gold_carry,
    char_has_arms,
    char_is_icer,
    char_is_majin,
    char_is_npc,
    char_lose_tail,
    char_mob_flagged,
    char_plr_flagged,
    char_plr_set,
    char_set_skills_base,
    check_skill,
    decCurST,
    getCurCarriedWeight,
    getCurPL,
    getCurST,
    getEffMaxPL,
    getMaxCarryWeight,
    getMaxKI,
    getMaxST,
    improve_skill,
    init_skill,
    know_skill,
    playing_song,
    reveal_hiding,
    send_to_char,
)
from dbat.entities.object_utils import obj_extra_flagged
from dbat.entities.objects import obj_get_vnum
from dbat.entities.relocate import obj_from_char, obj_to_char, unequip_char
from dbat.entities.room_utils import room_sect
from dbat.net.messages import act, act_msgs, act_target, act_triple
from dbat.structs import GameWorld, char_data, obj_data, obj_vnum
from dbat.systems.combat import hurt
from dbat.systems.fight import set_fighting, stop_fighting
from dbat.systems.guild import slot_count
from dbat.systems.search import get_char_vis, get_obj_in_list_vis, isname, search_target
from dbat.util.args import take_arg
from dbat.util.cint import cdiv, nn
from dbat.util.formatting import str_format
from dbat.util.log import mudlog
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import add_commas, str_eq_nocase
from dbat.vnum import opt_ge, opt_le

__all__ = ["do_block", "do_drag", "do_escape", "do_grapple", "do_rip", "do_steal", "do_stop", "do_trip"]


def _speed_modifier(g: GameWorld, ch: char_data, vict: char_data) -> int:
    """How much ch's speed against vict's adds to their chance"""
    mine, theirs = float(char_get_speedi(g, ch)), float(char_get_speedi(g, vict))
    if mine > theirs * 2:
        return 5
    if mine > theirs:
        return 2
    if mine * 2 < theirs:
        return -5
    if mine < theirs:
        return -2
    return 0


@dataclass(frozen=True, slots=True)
class _zanzoken_msgs:
    """What's said when vict zanzokens away from something, and when ch's own zanzoken catches them anyway"""

    dodged: act_msgs
    caught: act_msgs


def _zanzoken_escape(g: GameWorld, ch: char_data, vict: char_data, msgs: _zanzoken_msgs, cost: int) -> bool:
    """An icer (sometimes) or anyone prepared with zanzoken slips away unless ch's own zanzoken is faster, which
    costs both theirs. Returns True if vict got away, having charged ch for trying."""
    if not (((not char_is_npc(vict) and char_is_icer(vict) and rand_number(g, 1, 30) >= 28) or char_aff_flagged(vict, aff_flag.zanzoken))
             and getCurST(g, vict) >= 1 and char_get_position(vict) != POS_SLEEPING):  # fmt: skip
        return False
    if not char_aff_flagged(ch, aff_flag.zanzoken) or char_get_speedi(g, ch) + rand_number(g, 1, 5) < char_get_speedi(
        g, vict
    ) + rand_number(g, 1, 5):
        reveal_hiding(g, ch, 0)
        act_triple(g, msgs.dodged, ch, None, vict)
        char_aff_set(ch, aff_flag.zanzoken, False)
        char_aff_set(vict, aff_flag.zanzoken, False)
        decCurST(g, ch, cost, 0)
        char_set_wait(ch, PULSE_4SEC)
        return True
    reveal_hiding(g, ch, 0)
    act_triple(g, msgs.caught, ch, None, vict)
    char_aff_set(vict, aff_flag.zanzoken, False)
    char_aff_set(ch, aff_flag.zanzoken, False)
    return False


def _release_grapple(holder: char_data, held: char_data) -> None:
    """Ends whatever hold holder has on held"""
    char_set_grap(holder, -1)
    char_set_grappling(holder, None)
    char_set_grappled(held, None)
    char_set_grap(held, -1)


def _release_absorb(holder: char_data, held: char_data) -> None:
    char_set_absorbing(holder, None)
    char_set_absorbby(held, None)


@dataclass(frozen=True, slots=True)
class _grapple_hold:
    """The holds grapple takes, by name"""

    name: str
    grap: int
    msgs: act_msgs
    revealed: bool  # whether ch comes out of hiding to do it


_GRAPPLE_HOLDS = (
    _grapple_hold(
        "hold",
        1,
        act_msgs(
            "@RYou rush at @r$N@R and manage to get $M in a hold from behind!@n",
            "@r$n@R rushes at YOU and manages to get you in a hold from behind!@n",
            "@r$n@R rushes at @r$N@R and manages to get $M in a hold from behind!@n",
            True,
        ),
        True,
    ),
    _grapple_hold(
        "choke",
        2,
        act_msgs(
            "@RYou rush at @r$N@R and manage to grab $S throat with both hands!@n",
            "@r$n@R rushes at YOU and manages to grab your throat with both hands!@n",
            "@r$n@R rushes at @r$N@R and manages to grab $S throat with both hands!@n",
            True,
        ),
        True,
    ),
    _grapple_hold(
        "wrap",
        4,
        act_msgs(
            "@MMoving quickly you stretch your body out and wrap it around the length of @c$N's@M body! You tighten your body until you begin crushing @c$N@M!",
            "@C$n@M quickly stretches out $s body and wraps it around @RYOU@M! You feel $s body begin to crush your own!@n",
            "@C$n@M quickly stretches out $s body and wraps it around @c$N@M! It appears that @c$N's@M body is being crushed slowly!@n",
            True,
        ),
        False,
    ),
    _grapple_hold(
        "grab",
        3,
        act_msgs(
            "@RYou rush at @r$N@R and manage to lock your arm onto $S!@n",
            "@r$n@R rushes at YOU and manages to lock $s arm onto your's!@n",
            "@r$n@R rushes at @r$N@R and manages to lock $s arm onto @r$N's@R!@n",
            True,
        ),
        True,
    ),
)

_OVERPOWERED = act_msgs(
    "@RYou try to grapple with @r$N@R, but $E manages to overpower you!@n",
    "@r$n@R tries to grapple with YOU, but you manage to overpower $m!@n",
    "@r$n@R tries to grapple with @r$N@R, but $E manages to overpower @r$n@R!@n",
    True,
)
_AVOIDED = act_msgs(
    "@RYou try to grapple with @r$N@R, but $E manages to avoid it!@n",
    "@r$n@R tries to grapple with YOU, but you manage to avoid it!@n",
    "@r$n@R tries to grapple with @r$N@R, but $E manages to avoid it!@n",
    True,
)
_GRAPPLE_ZANZOKEN = _zanzoken_msgs(
    act_msgs(
        "@C$N@c disappears, avoiding your grapple attempt before reappearing!@n",
        "@cYou disappear, avoiding @C$n's@c grapple attempt before reappearing!@n",
        "@C$N@c disappears, avoiding @C$n's@c grapple attempt before reappearing!@n",
    ),
    act_msgs(
        "@C$N@c disappears, trying to avoid your grapple but your zanzoken is faster!@n",
        "@cYou zanzoken to avoid the grapple attempt but @C$n's@c zanzoken is faster!@n",
        "@C$N@c disappears, trying to avoid @C$n's@c grapple attempt but @C$n's@c zanzoken is faster!@n",
    ),
)


def _grapple_tried(g: GameWorld, ch: char_data, cost: int) -> None:
    """The end of every attempt to grapple that gets as far as a try"""
    decCurST(g, ch, cost, 0)
    improve_skill(g, ch, SKILL_GRAPPLE, 1)
    char_set_wait(ch, PULSE_4SEC)


def _grapple_fails(g: GameWorld, ch: char_data, vict: char_data, msgs: act_msgs, cost: int) -> None:
    reveal_hiding(g, ch, 0)
    act_triple(g, msgs, ch, None, vict)
    _grapple_tried(g, ch, cost)


def _cannot_grapple(g: GameWorld, ch: char_data) -> str:
    """Why ch can't grapple at all just now, if they can't"""
    if char_plr_flagged(ch, player_flag.thandw):
        return "Your are too busy wielding your weapon with two hands!\r\n"
    if char_get_absorbing(g, ch):
        return "You are currently absorbing from someone!\r\n"
    if char_get_absorbby(g, ch):
        return "You are currently being absorbed by someone! Try 'escape'!\r\n"
    return ""


@ported("do_grapple")
def do_grapple(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if not know_skill(g, ch, SKILL_GRAPPLE) or playing_song(g, ch):
        return
    why = _cannot_grapple(g, ch)
    if why:
        send_to_char(g, ch, why)
        return
    held = char_get_grappling(g, ch)
    if held is not None:
        act_triple(
            g,
            act_msgs(
                "@RYou stop grappling with @r$N@R!@n",
                "@r$n@R stops grappling with @rYOU!!@n",
                "@r$n@R stops grappling with @r$N@R!@n",
                True,
            ),
            ch,
            None,
            held,
        )
        _release_grapple(ch, held)
        return
    if char_get_grappled(g, ch) is not None:
        send_to_char(g, ch, "You are currently a victim of grappling! Try 'escape' to break free!\r\n")
        return
    if not char_has_arms(g, ch):
        send_to_char(g, ch, "You have no available arms!\r\n")
        return

    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)
    if not arg or not arg2:
        send_to_char(g, ch, "Syntax: grapple (target) (hold | choke | grab)\r\n")
        return
    vict = get_char_vis(g, ch, search_target(arg), find_flag.char_room)
    if vict is None:
        vict = char_get_fighting(g, ch)
        if vict is None:
            send_to_char(g, ch, "That target isn't here.\r\n")
            return
    if not can_kill(g, ch, vict, None, 0):
        return
    refusal = ""
    if char_aff_flagged(vict, aff_flag.knocked):
        refusal = "They are unconcious. What would be the point?\r\n"
    elif char_get_grappled(g, vict) or char_get_absorbby(g, vict):
        refusal = "They are currently in someone else's grasp!\r\n"
    elif char_get_absorbing(g, vict):
        refusal = "They are currently absorbing from someone!\r\n"
    if refusal:
        send_to_char(g, ch, refusal)
        return
    hold = next((h for h in _GRAPPLE_HOLDS if str_eq_nocase(h.name, arg2)), None)
    if hold is None:
        send_to_char(g, ch, "Syntax: grapple (target) (hold | choke | grab | wrap)\r\n")
        return

    perc, prob = char_get_skill(ch, SKILL_GRAPPLE), axion_dice(g, 0)
    cost = cdiv(getMaxST(g, ch), 100)
    if getCurST(g, ch) < cost:
        send_to_char(g, ch, "You do not have enough stamina to grapple!\r\n")
        return
    if _zanzoken_escape(g, ch, vict, _GRAPPLE_ZANZOKEN, cost):
        return
    perc += _speed_modifier(g, ch, vict)
    if (getCurPL(g, ch) * 0.02 * char_get_aff_abils_str(ch) < getCurPL(g, vict) * 0.01 * char_get_aff_abils_str(vict)
            or (getCurPL(g, ch) * 0.01 * char_get_aff_abils_str(ch) < getCurPL(g, vict) * 0.01 * char_get_aff_abils_str(vict) and rand_number(g, 1, 4) == 1)):  # fmt: skip
        _grapple_fails(g, ch, vict, _OVERPOWERED, cost)
        return
    if perc < prob:
        _grapple_fails(g, ch, vict, _AVOIDED, cost)
        return
    if hold.grap == 3 and not char_has_arms(g, vict):
        send_to_char(g, ch, "They don't even have an arm to grab onto!\r\n")
        return
    if hold.grap == 4 and not char_is_majin(ch):
        send_to_char(g, ch, "Your body is not flexible enough to wrap around a target!\r\n")
        return
    if hold.revealed:
        reveal_hiding(g, ch, 0)
    act_triple(g, hold.msgs, ch, None, vict)
    char_set_grappling(ch, vict)
    char_set_grap(ch, hold.grap)
    char_set_grappled(vict, ch)
    char_set_grap(vict, hold.grap)
    _grapple_tried(g, ch, cost)


_TRIP_ZANZOKEN = _zanzoken_msgs(
    act_msgs(
        "@C$N@c disappears, avoiding your trip before reappearing!@n",
        "@cYou disappear, avoiding @C$n's@c trip before reappearing!@n",
        "@C$N@c disappears, avoiding @C$n's@c trip before reappearing!@n",
    ),
    act_msgs(
        "@C$N@c disappears, trying to avoid your trip but your zanzoken is faster!@n",
        "@cYou zanzoken to avoid the trip but @C$n's@c zanzoken is faster!@n",
        "@C$N@c disappears, trying to avoid @C$n's@c trip but @C$n's@c zanzoken is faster!@n",
    ),
)


@ported("do_trip")
def do_trip(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if not check_skill(g, ch, SKILL_TRIP) and not char_is_npc(ch):
        return
    cost = cdiv(getEffMaxPL(g, ch), 200)
    if cost > getCurST(g, ch):
        send_to_char(g, ch, "You don't have enough stamina.\r\n")
        return
    perc, prob = init_skill(g, ch, SKILL_TRIP), rand_number(g, 1, 114)
    if perc == 0:
        perc = char_get_level(ch) + rand_number(g, 1, 10)

    vict = get_char_vis(g, ch, search_target(arg), find_flag.char_room) if arg else None
    if vict is None:
        foe = char_get_fighting(g, ch)
        if foe is None or char_get_in_room(foe) != char_get_in_room(ch):
            send_to_char(g, ch, "That target isn't here.\r\n")
            return
        vict = foe
    if not can_kill(g, ch, vict, None, 0):
        return
    refusal = ""
    if char_aff_flagged(vict, aff_flag.flying):
        refusal = "They are flying and are not on their feet!\r\n"
    elif char_get_position(vict) == POS_SITTING:
        refusal = "They are not on their feet!\r\n"
    elif char_plr_flagged(vict, player_flag.healt):
        refusal = "They are inside a healing tank!\r\n"
    if refusal:
        send_to_char(g, ch, refusal)
        return
    perc += _speed_modifier(g, ch, vict)
    if _zanzoken_escape(g, ch, vict, _TRIP_ZANZOKEN, cost):
        return

    reveal_hiding(g, ch, 0)
    if perc < prob:
        act_triple(
            g,
            act_msgs(
                "@mYou move to trip $N@m, but you screw up and $E keeps $S footing!@n",
                "@m$n@m moves to trip YOU, but $e screws up and you manage to keep your footing!@n",
                "@m$n@m moves to trip $N@m, but $e screws up and $N@m manages to keep $S footing!@n",
                True,
            ),
            ch,
            None,
            vict,
        )
        improve_skill(g, ch, SKILL_TRIP, 0)
        decCurST(g, ch, cost, 0)
        char_set_wait(ch, PULSE_4SEC)
        if char_get_fighting(g, ch) is not vict:
            set_fighting(g, ch, vict)
        if char_get_fighting(g, vict) is not ch:
            set_fighting(g, vict, ch)
        return
    act_triple(
        g,
        act_msgs(
            "@mYou move to trip $N@m, and manage to knock $M off $S feet!@n",
            "@m$n@m moves to trip YOU, and manages to knock you off your feet!@n",
            "@m$n@m moves to trip $N@m, and manages to knock $N@m off $S feet!@n",
            True,
        ),
        ch,
        None,
        vict,
    )
    improve_skill(g, ch, SKILL_TRIP, 0)
    decCurST(g, ch, cost, 0)
    char_set_position(vict, POS_SITTING)
    char_set_wait(ch, PULSE_4SEC)
    if char_get_fighting(g, ch) is None:
        set_fighting(g, ch, vict)
    if char_get_fighting(g, vict) is None:
        set_fighting(g, vict, ch)


@ported("do_rip")
def do_rip(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if char_is_npc(ch):
        return
    if not arg:
        send_to_char(g, ch, "Rip the tail off who?\r\n")
        return
    vict = find_char(g, ch, search_target(arg), find_flag.char_room, "That target isn't here.\r\n")
    if reject(vict, g, ch):
        return
    if not char_plr_flagged(vict, player_flag.tail) and not char_plr_flagged(vict, player_flag.stail):
        send_to_char(g, ch, "They do not have a tail to rip off!\r\n")
        return
    if ch is vict:
        reveal_hiding(g, ch, 0)
        act(g, "@rYou grab your own tail and yank it off!@n", True, ch, None, None, act_target(act_to.actor))
        act(g, "@R$n@r grabs $s own tail and yanks it off!@n", True, ch, None, None, act_target(act_to.room))
        char_lose_tail(g, vict)
        return
    if getCurST(g, ch) < cdiv(getMaxST(g, ch), 20):
        send_to_char(g, ch, "You are too tired to manage to grab their tail!\r\n")
        return
    if char_get_position(ch) <= POS_SLEEPING:  # reaching over in their sleep; quirk: costs stamina by their max ki
        decCurST(g, ch, cdiv(getMaxKI(g, ch), 20), 0)
        reveal_hiding(g, ch, 0)
        act_triple(
            g,
            act_msgs(
                "@rYou reach and grab @R$N's@r tail! With a powerful tug you pull it off!@n",
                "@RYou feel your tail pulled off!@n",
                "@R$n@R reaches and grabs @R$N's@r tail! With a powerful tug $e pulls it off!@n",
                True,
            ),
            ch,
            None,
            vict,
        )
        char_lose_tail(g, vict)
        return
    decCurST(g, ch, cdiv(getMaxST(g, ch), 20), 0)
    reveal_hiding(g, ch, 0)
    if char_get_speedi(g, ch) <= char_get_speedi(g, vict):
        act_triple(
            g,
            act_msgs(
                "@rYou rush at @R$N@r and try to grab $S tail, but fail!@n",
                "@R$n@r rushes at YOU and tries to grab your tail, but fails!@n",
                "@R$n@R rushes at @R$N@r and tries to grab $S tail, but fails!@n",
                True,
            ),
            ch,
            None,
            vict,
        )
    elif getCurPL(g, ch) > getCurPL(g, vict) * 2:
        act_triple(
            g,
            act_msgs(
                "@rYou rush at @R$N@r and grab $S tail! With a powerful tug you pull it off!@n",
                "@R$n@r rushes at YOU and grabs your tail! With a powerful tug $e pulls it off!@n",
                "@R$n@R rushes at @R$N@r and grab $S tail! With a powerful tug $e pulls it off!@n",
                True,
            ),
            ch,
            None,
            vict,
        )
        char_lose_tail(g, vict)
    else:
        act_triple(
            g,
            act_msgs(
                "@rYou rush at @R$N@r and grab $S tail! You are too weak to pull it off though!@n",
                "@R$n@r rushes at YOU and grabs your tail! $e is too weak to pull it off though!@n",
                "@R$n@R rushes at @R$N@r and grab $S tail! $e is too weak to pull it off though!@n",
                True,
            ),
            ch,
            None,
            vict,
        )


@ported("do_drag")
def do_drag(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if char_is_npc(ch):
        return
    dragged = char_get_drag(g, ch)
    if dragged is not None:
        char_set_drag(ch, None)
        char_set_dragged(dragged, None)
        act(g, "@wYou stop dragging @C$N@W.@n", True, ch, None, dragged, act_target(act_to.actor))
        act(g, "@C$n@W stops dragging @c$N@W.@n", True, ch, None, dragged, act_target(act_to.room))
        return
    refusal = ""
    if char_plr_flagged(ch, player_flag.piloting):
        refusal = "You are busy piloting a ship!\r\n"
    elif char_get_carrying(g, ch):
        refusal = "You are busy carrying someone at the moment.\r\n"
    elif not arg:
        refusal = "Who do you want to drag?\r\n"
    elif char_get_fighting(g, ch):
        refusal = "You are a bit busy fighting right now!\r\n"
    elif room_sect(g, char_get_in_room(ch)) in (SECT_WATER_NOSWIM, SECT_WATER_SWIM):
        refusal = "You decide to not be a tugboat instead.\r\n"
    if refusal:
        send_to_char(g, ch, refusal)
        return
    vict = find_char(g, ch, search_target(arg), find_flag.char_room, "Drag who?\r\n")
    if reject(vict, g, ch):
        return
    if vict is ch:
        refusal = "You can't drag yourself.\r\n"
    elif char_get_dragged(g, vict):
        refusal = "They are already being dragged!\r\n"
    elif char_is_npc(vict) and char_mob_flagged(vict, mob_flag.nokill):
        refusal = "They are not to be touched!\r\n"
    if refusal:
        send_to_char(g, ch, refusal)
        return
    reveal_hiding(g, ch, 0)
    if char_get_position(vict) != POS_SLEEPING:
        act_triple(
            g,
            act_msgs(
                "@wYou try to grab and pull @C$N@W with you, but $E resists!@n",
                "@C$n@W tries to grab and pull you! However you resist!@n",
                "@C$n@W tries to grab and pull @c$N@W but $E resists!@n",
                True,
            ),
            ch,
            None,
            vict,
        )
        if char_is_npc(vict) and not char_get_fighting(g, vict):
            set_fighting(g, vict, ch)
        return
    if char_get_pc_weight(g, vict) + char_get_carry_weight(vict) > getMaxCarryWeight(g, ch):
        act(
            g,
            "@wYou try to grab and pull @C$N@W with you, but $E is too heavy!@n",
            True,
            ch,
            None,
            vict,
            act_target(act_to.actor),
        )
        act(
            g,
            "@C$n@W tries to grab and pull @c$N@W but $E is too heavy!@n",
            True,
            ch,
            None,
            vict,
            act_target(act_to.room),
        )
        return
    act_triple(
        g,
        act_msgs("@wYou grab and start dragging @C$N@W.@n", "", "@C$n@W grabs and starts dragging @c$N@W.@n", True),
        ch,
        None,
        vict,
    )
    char_set_drag(ch, vict)
    char_set_dragged(vict, ch)
    # quirk: the roll is never 0, so whoever isn't knocked out or magically asleep always feels it
    if (
        not char_aff_flagged(vict, aff_flag.knocked)
        and not char_aff_flagged(vict, aff_flag.sleep)
        and rand_number(g, 1, 3)
    ):
        send_to_char(g, vict, "You feel your sleeping body being moved.\r\n")
        if char_is_npc(vict) and not char_get_fighting(g, vict):
            set_fighting(g, vict, ch)


@ported("do_stop")
def do_stop(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch):
        return
    if not char_get_fighting(g, ch):
        send_to_char(g, ch, "You are not even fighting!\r\n")
        return
    act(g, "@CYou move out of your fighting posture.@n", True, ch, None, None, act_target(act_to.actor))
    act(g, "@c$n@C moves out of $s fighting posture.@n", True, ch, None, None, act_target(act_to.room))
    stop_fighting(g, ch)
    char_set_wait(ch, PULSE_2SEC)


# Said by the holder (ch of the act) of the held (its victim): to the rest of the room, the held, then the holder
_BROKE_LOOSE = act_msgs(
    "@c$N@W manages to break loose of your hold!@n",
    "@WYou manage to break loose of @C$n's@W hold!@n",
    "@c$N@W manages to break loose of @C$n's@W hold!@n",
    True,
)
_STRUGGLES = act_msgs(
    "@c$N@W struggles to break loose of your hold!@n",
    "@WYou struggle to break loose of @C$n's@W hold!@n",
    "@c$N@W struggles to break loose of @C$n's@W hold!@n",
    True,
)


def _tell_of_hold(g: GameWorld, m: act_msgs, holder: char_data, held: char_data) -> None:
    act(g, m.to_room, m.hide, holder, None, held, act_target(act_to.notvict))
    act(g, m.to_vict, m.hide, holder, None, held, act_target(act_to.vict))
    act(g, m.to_char, m.hide, holder, None, held, act_target(act_to.actor))


def _struggle(
    g: GameWorld,
    ch: char_data,
    holder: char_data,
    holder_now: Callable[[], char_data | None],
    release: Callable[[char_data], None],
) -> None:
    """After a failed try, a one in three chance of hurting the holder enough to break free if it knocks them out"""
    _tell_of_hold(g, _STRUGGLES, holder, ch)
    if rand_number(g, 1, 3) == 3:
        hurt(g, 0, 0, ch, holder, None, int(getEffMaxPL(g, ch) * 0.025), 0)
        # the blow can end the hold itself, knocking out or killing the holder; it used to crash here then
        still = holder_now()
        if still is not None and still.position == POS_SLEEPING:
            _tell_of_hold(g, _BROKE_LOOSE, still, ch)
            release(still)
    char_set_wait(ch, PULSE_2SEC)


def _fight_back(g: GameWorld, ch: char_data, holder: char_data) -> None:
    if char_get_fighting(g, ch) is None:
        set_fighting(g, ch, holder)
    if char_get_fighting(g, holder) is None:
        set_fighting(g, holder, ch)


@ported("do_escape")
def do_escape(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if not char_get_absorbby(g, ch) and not char_get_grappled(g, ch):
        send_to_char(g, ch, "You are not in anyone's grasp!\r\n")
        return
    num = char_get_aff_abils_str(ch)
    offender = nn(char_get_absorbby(g, ch) or char_get_grappled(g, ch))
    opl, dpl = getCurPL(g, offender), getCurPL(g, ch)
    absorbby = char_get_absorbby(g, ch)
    skill = (
        char_get_skill(absorbby, SKILL_ABSORB)
        if absorbby is not None
        else char_get_skill(nn(char_get_grappled(g, ch)), SKILL_GRAPPLE)
    )

    if dpl > opl * 10:
        num += rand_number(g, 10, 15)
    elif dpl > opl * 5:
        num += rand_number(g, 6, 10)
    elif dpl > opl * 2:
        num += rand_number(g, 4, 8)
    elif dpl > opl:
        num += rand_number(g, 2, 5)
    elif dpl * 10 <= opl:
        skill -= rand_number(g, 10, 15)
    elif dpl * 5 <= opl:
        skill -= rand_number(g, 6, 10)
    elif dpl * 2 <= opl:
        skill -= rand_number(g, 4, 8)
    elif dpl < opl:
        skill -= rand_number(g, 2, 5)
    escaped = (skill - num) < axion_dice(g, 0)

    absorber = char_get_absorbby(g, ch)
    if absorber is not None:
        if escaped:
            _tell_of_hold(g, _BROKE_LOOSE, absorber, ch)
            _fight_back(g, ch, absorber)
            _release_absorb(absorber, ch)
        else:
            _struggle(g, ch, absorber, lambda: char_get_absorbby(g, ch), lambda holder: _release_absorb(holder, ch))

    grappler = char_get_grappled(g, ch)
    if grappler is not None:
        if not escaped:
            _struggle(g, ch, grappler, lambda: char_get_grappled(g, ch), lambda holder: _release_grapple(holder, ch))
            return
        if char_get_grap(grappler) == 4:
            act_triple(
                g,
                act_msgs(
                    "@c$N@M flexes with all $S might and causes your body to explode outward into gooey chunks!@n",
                    "@MYou flex with all your might and cause @C$n's@M body to explode outward into gooey chunks!@n",
                    "@c$N@M flexes with all $S might and causes @C$n's@M body to explode outward into gooey chunks!@n",
                    True,
                ),
                grappler,
                None,
                ch,
            )
            act(g, "@MYou reform your body mere moments later.@n", True, grappler, None, None, act_target(act_to.actor))
            act(g, "@C$n@M reforms $s body mere moments later.", True, grappler, None, None, act_target(act_to.room))
        else:
            _tell_of_hold(g, _BROKE_LOOSE, grappler, ch)
        _fight_back(g, ch, grappler)
        _release_grapple(grappler, ch)


def _stop_blocking(g: GameWorld, ch: char_data, blocked: char_data) -> None:
    act_triple(
        g,
        act_msgs(
            "@wYou stop blocking @c$N@w.@n", "@C$n@w stops blocking you.@n", "@C$n@w stops blocking @c$N@w.@n", True
        ),
        ch,
        None,
        blocked,
    )
    char_set_blocked(blocked, None)
    char_set_blocks(ch, None)


@ported("do_block")
def do_block(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if char_is_npc(ch):
        return
    blocking = char_get_blocks(g, ch)
    if not arg:
        if blocking is not None:
            _stop_blocking(g, ch, blocking)
        else:
            send_to_char(g, ch, "You want to block who?\r\n")
        return
    vict = find_char(g, ch, search_target(arg), find_flag.char_room, "You do not see the target here.\r\n")
    if reject(vict, g, ch):
        return
    refusal = ""
    if blocking is vict:
        refusal = "They are already blocked by you!\r\n"
    elif ch is vict:
        refusal = "You can't block yourself, are you mental?\r\n"
    elif char_get_blocked(g, vict):
        refusal = "They are already blocked by someone else!\r\n"
    if refusal:
        send_to_char(g, ch, refusal)
        return
    if blocking is not None:
        _stop_blocking(g, ch, blocking)
    char_set_blocks(ch, vict)
    char_set_blocked(vict, ch)
    reveal_hiding(g, ch, 0)
    act_triple(
        g,
        act_msgs(
            "@wYou start blocking @c$N's@w escape.@n",
            "@C$n@w starts blocking your escape.@n",
            "@C$n@w starts blocking @c$N's@w escape.@n",
            True,
        ),
        ch,
        None,
        vict,
    )


def _between(v: obj_vnum | None, low: int, high: int) -> bool:
    return opt_ge(v, obj_vnum(low)) and opt_le(v, obj_vnum(high))


def _unstealable(g: GameWorld, obj: obj_data, worn: bool) -> str:
    """Why obj can't be stolen, if it can't; worn things are checked a little differently"""
    cant, keys = "You can't steal that!\r\n", "No stealing keys!\r\n"
    vnum = obj_get_vnum(g, obj)
    # quirk: only worn things are kept safe by these two ranges
    if opt_ge(vnum, obj_vnum(20000)) or (worn and (_between(vnum, 18800, 18999) or _between(vnum, 19100, 19199))):
        return cant
    # quirk: a worn key is called a key, a carried one that can't be stolen isn't
    if worn and obj_get_type_flag(obj) == ITEM_KEY:
        return keys
    if obj_extra_flagged(obj, extra_flag.nosteal):
        return cant
    if obj_get_type_flag(obj) == ITEM_KEY:
        return keys
    return ""


def _cannot_take(g: GameWorld, ch: char_data, vict: char_data, obj: obj_data, worn: bool) -> str:
    """Why ch can't take obj from vict, if they can't"""
    if not give_otrigger(g, obj, vict, ch) or not receive_mtrigger(g, ch, vict, obj):
        return "Impossible!\r\n"
    why = _unstealable(g, obj, worn)
    if why:
        return why
    if obj_get_weight(obj) + getCurCarriedWeight(ch) > getMaxCarryWeight(g, ch):
        return "You can't carry that much weight.\r\n"
    if char_get_carry_items(ch) + 1 > char_can_carry_n(ch):
        return "You don't have the room for it right now!\r\n"
    return ""


def _caught_stealing(g: GameWorld, ch: char_data, vict: char_data, stands: bool) -> None:
    """Caught at it: ch waits, an npc fights, and both learn from it"""
    char_set_wait(ch, PULSE_3SEC)
    if char_is_npc(vict):
        if stands:
            char_set_position(vict, POS_STANDING)
        set_fighting(g, vict, ch)
    improve_skill(g, ch, SKILL_SLEIGHT_OF_HAND, 2)
    improve_skill(g, vict, SKILL_SPOT, 1)


def _theft_logged(g: GameWorld, ch: char_data, vict: char_data, what: str) -> None:
    if char_is_npc(vict):
        return
    char_plr_set(vict, player_flag.stolen, True)
    mudlog(
        g,
        LOG_NRM,
        max(ADMLVL_GRGOD, char_get_invis_level(g, ch)),
        True,
        "THEFT: {} has stolen {}@n from {}",
        char_get_name(ch),
        what,
        char_get_name(vict),
    )


def _steal_zenni(g: GameWorld, ch: char_data, vict: char_data, prob: int, perc: int) -> None:
    if prob <= perc:
        reveal_hiding(g, ch, 0)
        act_triple(
            g,
            act_msgs(
                "@rYou are caught trying to steal zenni from @R$N@r!@n",
                "@rYou catch @R$n's@r hand trying to snatch your zenni!@n",
                "@R$N@r catches @R$n's@r hand trying to snatch $S zenni!@n",
                True,
            ),
            ch,
            None,
            vict,
        )
        _caught_stealing(g, ch, vict, False)
        return
    if char_get_gold(vict) <= 0:
        send_to_char(g, ch, "It appears like they are broke...\r\n")
        return
    gold = cdiv(char_get_gold(vict), 100) * rand_number(g, 1, 10) if char_get_gold(vict) > 100 else char_get_gold(vict)
    if gold + char_get_gold(ch) > char_gold_carry(ch):
        send_to_char(g, ch, "You can't hold that much more zenni on your person!\r\n")
        return
    char_set_gold(vict, char_get_gold(vict) - gold)
    char_set_gold(ch, char_get_gold(ch) + gold)
    _theft_logged(g, ch, vict, str_format("{} zenni", add_commas(gold)))
    if gold > 1:
        send_to_char(g, ch, "Bingo!  You got {:d} zenni.\r\n", gold)
    else:
        send_to_char(g, ch, "You manage to swipe a solitary zenni.\r\n")
    if axion_dice(g, 0) > prob:
        send_to_char(g, ch, "You think that your movements might have been a bit obvious.\r\n")
        reveal_hiding(g, ch, 0)
        act(g, "@R$n@r just stole zenni from @R$N@r!@n", True, ch, None, vict, act_target(act_to.room))
        send_to_char(g, vict, "You feel like something may be missing...\r\n")
        if char_is_npc(vict) and rand_number(g, 1, 3) == 3:
            set_fighting(g, vict, ch)
        improve_skill(g, vict, SKILL_SPOT, 1)
    improve_skill(g, ch, SKILL_SLEIGHT_OF_HAND, 1)


def _steal_worn(g: GameWorld, ch: char_data, vict: char_data, arg: str, prob: int, perc: int) -> None:
    """Something vict wears, which can only be taken while they sleep"""
    eq_pos = 0
    while eq_pos < NUM_WEARS:
        worn = char_get_equipment(vict, eq_pos)
        if worn is not None and isname(arg, obj_get_name(worn)) and char_can_see_obj(g, ch, worn):
            break
        eq_pos += 1
    if eq_pos == NUM_WEARS:
        act(g, "$E isn't wearing that item.", False, ch, None, vict, act_target(act_to.actor))
        return
    obj = nn(char_get_equipment(vict, eq_pos))
    if char_get_position(vict) > POS_SLEEPING:
        send_to_char(g, ch, "Steal worn equipment from them while they are awake? That's a stupid idea...\r\n")
        return
    why = _cannot_take(g, ch, vict, obj, True)
    if why:
        send_to_char(g, ch, why)
        return
    if prob <= perc:
        reveal_hiding(g, ch, 0)
        char_set_position(vict, POS_SITTING)
        act_triple(
            g,
            act_msgs(
                "@rYou are caught trying to steal $p@r from @R$N@r!@n",
                "@rYou feel your body being shifted while you sleep and wake up to find @R$n@r trying to steal $p@r from you!@n",
                "@R$N@r catches @R$n's@r trying to $p@r from $M during $S sleep!@n",
                True,
            ),
            ch,
            obj,
            vict,
        )
        _caught_stealing(g, ch, vict, True)
        return
    act(g, "You unequip $p and steal it.", False, ch, obj, vict, act_target(act_to.actor))
    if axion_dice(g, 0) > prob:
        send_to_char(g, ch, "You think that your movements might have been a bit obvious.\r\n")
        reveal_hiding(g, ch, 0)
        act(g, "@R$n@r just stole $p@r from @R$N@r!@n", True, ch, obj, vict, act_target(act_to.room))
        send_to_char(g, vict, "You feel your body being disturbed.\r\n")
        improve_skill(g, vict, SKILL_SPOT, 1)
    # quirk: unlike anything else stolen, this isn't logged and doesn't mark the victim
    obj_to_char(g, unequip_char(g, vict, eq_pos), ch)
    improve_skill(g, ch, SKILL_SLEIGHT_OF_HAND, 1)


def _steal_carried(g: GameWorld, ch: char_data, vict: char_data, obj: obj_data, prob: int, perc: int) -> None:
    why = _cannot_take(g, ch, vict, obj, False)
    if why:
        send_to_char(g, ch, why)
        return
    if prob <= perc:
        reveal_hiding(g, ch, 0)
        act_triple(
            g,
            act_msgs(
                "@rYou are caught trying to steal $p@r from @R$N@r!@n",
                "@rYou catch @R$n@r trying to steal $p@r from you!@n",
                "@R$N@r catches @R$n's@r trying to $p@r!@n",
                True,
            ),
            ch,
            obj,
            vict,
        )
        _caught_stealing(g, ch, vict, True)
        return
    act(g, "You steal $p from $N.", False, ch, obj, vict, act_target(act_to.actor))
    obj_from_char(g, obj)
    obj_to_char(g, obj, ch)
    _theft_logged(g, ch, vict, obj_get_short_description(obj))
    if axion_dice(g, 0) > prob:
        reveal_hiding(g, ch, 0)
        send_to_char(g, ch, "You think that your movements might have been a bit obvious.\r\n")
        act(g, "@R$n@r just stole $p@r from @R$N@r!@n", True, ch, obj, vict, act_target(act_to.room))
        send_to_char(g, vict, "You feel like something may be missing...\r\n")
        if char_is_npc(vict) and rand_number(g, 1, 3) == 3:
            set_fighting(g, vict, ch)
        improve_skill(g, vict, SKILL_SPOT, 1)
    improve_skill(g, ch, SKILL_SLEIGHT_OF_HAND, 1)


@ported("do_steal")
def do_steal(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if not char_get_skill(ch, SKILL_SLEIGHT_OF_HAND):
        if slot_count(ch) + 1 > char_get_skill_slots(ch):
            send_to_char(g, ch, "You can't learn any more skills and thus can not steal right now!\r\n")
            return
        send_to_char(g, ch, "You learn the very veeeery basics of theft. Which is don't get caught.\r\n")
        char_set_skills_base(ch, SKILL_SLEIGHT_OF_HAND, 1)

    prob, perc = char_get_skill(ch, SKILL_SLEIGHT_OF_HAND), 0
    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)

    if playing_song(g, ch):
        return
    if not arg:
        send_to_char(g, ch, "An important basic of theft is actually having a victim!\r\n")
        return
    vict = find_char(g, ch, search_target(arg2), find_flag.char_room, "Steal what from who?\r\n")
    if reject(vict, g, ch):
        return
    if vict is ch:
        send_to_char(g, ch, "Come on now, that's rather stupid!\r\n")
        return
    if not can_kill(g, ch, vict, None, 0):
        return
    refusal = ""
    if char_get_level(ch) <= 8:
        refusal = "You are trapped inside the newbie shield until level 9 and can't piss off those bigger and better than you. Awww...\r\n"
    elif char_mob_flagged(vict, mob_flag.nokill) and char_get_admlevel(ch) == ADMLVL_NONE:
        refusal = "That isn't such a good idea...\r\n"
    elif getCurST(g, ch) < cdiv(getMaxST(g, ch), 40) + char_get_carry_weight(ch):
        refusal = "You do not have enough stamina.\r\n"
    if refusal:
        send_to_char(g, ch, refusal)
        return

    # How watchful vict is (perc) against how deft ch is (prob)
    if not char_is_npc(vict) and char_get_skill(vict, SKILL_SPOT):
        perc = char_get_skill(vict, SKILL_SPOT) + char_get_aff_abils_intel(vict)
    else:
        perc = rand_number(g, char_get_aff_abils_intel(vict), char_get_aff_abils_intel(vict) + 10)
        if char_is_npc(vict):
            perc = int(perc + char_get_level(vict) * 0.25)
    if char_get_position(vict) == POS_SITTING:
        perc -= 5
    if char_get_position(vict) == POS_RESTING:
        perc -= 10
    if char_get_position(vict) <= POS_SLEEPING:
        perc -= 25
    prob += char_get_aff_abils_dex(ch)
    perc += rand_number(g, -5, 5)
    prob += rand_number(g, -5, 5)

    awake = char_get_position(vict) != POS_SLEEPING
    if axion_dice(g, 0) > 100 and awake:  # Unlucky!
        reveal_hiding(g, ch, 0)
        act_triple(
            g,
            act_msgs(
                "@r$N@R just happens to glance in your direction! What terrible luck!@n",
                "@RYou just happen to glance behind you and spot @r$n@R trying to STEAL from you!@n",
                "@r$N@R just happens to glance in @r$n's@R direction and catches $m trying to STEAL!@n",
                True,
            ),
            ch,
            None,
            vict,
        )
        prob = -1000
    if prob + 20 < perc and awake:  # Critical failure!
        reveal_hiding(g, ch, 0)
        act_triple(
            g,
            act_msgs(
                "@rYou are caught trying to stick your hand in @R$N's@r possessions!@n",
                "@rYou catch @R$n@r trying to rummage through your possessions!@n",
                "@R$n@R is caught by @R$N@r as $e sticks $s hand in @R$N's@r possessions!@n",
                True,
            ),
            ch,
            None,
            vict,
        )
        char_set_wait(ch, PULSE_3SEC)
        if char_is_npc(vict):
            set_fighting(g, vict, ch)
        improve_skill(g, vict, SKILL_SPOT, 1)
        return
    if str_eq_nocase(arg, "zenni"):
        _steal_zenni(g, ch, vict, prob, perc)
        return
    t = search_target(arg)
    obj = get_obj_in_list_vis(g, ch, t, char_get_inventory(vict))
    if obj is not None:
        _steal_carried(g, ch, vict, obj, prob, perc)
    else:
        _steal_worn(g, ch, vict, t.name, prob, perc)  # the name as the finder left it, without any "2."

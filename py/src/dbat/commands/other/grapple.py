"""Grappling and other physical actions, as libs/dbat/src/commands/other/grapple.cpp (split from act.other.c):
grapple, trip, rip, drag, stop, escape, block and steal.

Whatever hurts someone (hurt) raises until fighting is ported (P5h)."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dbat.commands.base import Command, Name
from dbat.commands.cmdargs import find_char, reject
from dbat.consts import (
    ADMLVL_GRGOD,
    ADMLVL_NONE,
    ITEM_KEY,
    LOG_NRM,
    NUM_WEARS,
    POS_FIGHTING,
    POS_RESTING,
    POS_SITTING,
    POS_SLEEPING,
    POS_STANDING,
    PULSE_2SEC,
    PULSE_3SEC,
    PULSE_4SEC,
    SECT_WATER_NOSWIM,
    SECT_WATER_SWIM,
    AffFlag,
    ExtraFlag,
    FindFlag,
    MobFlag,
    PlayerFlag,
    act_to,
)
from dbat.entities import Character, Object
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.objects import obj_get_vnum
from dbat.entities.room_utils import room_sect
from dbat.net.messages import act, act_msgs, act_target, act_triple
from dbat.races import Race
from dbat.skills import Skill
from dbat.structs import GameWorld, obj_vnum
from dbat.systems.combat import hurt
from dbat.systems.fight import set_fighting, stop_fighting
from dbat.systems.guild import slot_count
from dbat.systems.search import get_char_vis, get_obj_in_list_vis, isname, search_target
from dbat.util.args import take_arg
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mudlog
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import add_commas, str_eq_nocase
from dbat.vnum import opt_ge, opt_le
lazy from dbat.dg import events

__all__ = ["CmdBlock", "CmdDrag", "CmdEscape", "CmdGrapple", "CmdRip", "CmdSteal", "CmdStop", "CmdTrip"]


def _speed_modifier(g: GameWorld, ch: Character, vict: Character) -> int:
    """How much ch's speed against vict's adds to their chance"""
    mine, theirs = float(ch.speed()), float(vict.speed())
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


def _zanzoken_escape(g: GameWorld, ch: Character, vict: Character, msgs: _zanzoken_msgs, cost: int) -> bool:
    """An icer (sometimes) or anyone prepared with zanzoken slips away unless ch's own zanzoken is faster, which
    costs both theirs. Returns True if vict got away, having charged ch for trying."""
    if not (((not vict.is_npc() and vict.race is Race.ICER and rand_number(g, 1, 30) >= 28) or has_flag(vict, AffFlag.ZANZOKEN))
             and vict.current_stamina() >= 1 and vict.position != POS_SLEEPING):  # fmt: skip
        return False
    if not has_flag(ch, AffFlag.ZANZOKEN) or ch.speed() + rand_number(g, 1, 5) < vict.speed() + rand_number(g, 1, 5):
        ch.reveal_hiding(0)
        act_triple(g, msgs.dodged, ch, None, vict)
        set_flag(ch, AffFlag.ZANZOKEN, False)
        set_flag(vict, AffFlag.ZANZOKEN, False)
        ch.lose_stamina(cost, 0)
        ch.wait = PULSE_4SEC
        return True
    ch.reveal_hiding(0)
    act_triple(g, msgs.caught, ch, None, vict)
    set_flag(vict, AffFlag.ZANZOKEN, False)
    set_flag(ch, AffFlag.ZANZOKEN, False)
    return False


def _release_grapple(holder: Character, held: Character) -> None:
    """Ends whatever hold holder has on held"""
    holder.grap = -1
    holder.grappling = None
    held.grappled = None
    held.grap = -1


def _release_absorb(holder: Character, held: Character) -> None:
    holder.absorbing = None
    held.absorbby = None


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


def _grapple_tried(g: GameWorld, ch: Character, cost: int) -> None:
    """The end of every attempt to grapple that gets as far as a try"""
    ch.lose_stamina(cost, 0)
    ch.improve_skill(Skill.GRAPPLE, 1)
    ch.wait = PULSE_4SEC


def _grapple_fails(g: GameWorld, ch: Character, vict: Character, msgs: act_msgs, cost: int) -> None:
    ch.reveal_hiding(0)
    act_triple(g, msgs, ch, None, vict)
    _grapple_tried(g, ch, cost)


def _cannot_grapple(g: GameWorld, ch: Character) -> str:
    """Why ch can't grapple at all just now, if they can't"""
    if has_flag(ch, PlayerFlag.THANDW):
        return "Your are too busy wielding your weapon with two hands!\r\n"
    if ch.absorbing:
        return "You are currently absorbing from someone!\r\n"
    if ch.absorbby:
        return "You are currently being absorbed by someone! Try 'escape'!\r\n"
    return ""


class CmdGrapple(Command):
    names = (Name("grapple", "grapp"),)
    min_position = POS_FIGHTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if not ch.knows_skill(Skill.GRAPPLE) or ch.is_playing_song():
            return
        why = _cannot_grapple(g, ch)
        if why:
            ch.send(why)
            return
        held = ch.grappling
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
        if ch.grappled is not None:
            ch.send("You are currently a victim of grappling! Try 'escape' to break free!\r\n")
            return
        if not ch.has_arms():
            ch.send("You have no available arms!\r\n")
            return

        arg, rest = take_arg(argument)
        arg2, rest = take_arg(rest)
        if not arg or not arg2:
            ch.send("Syntax: grapple (target) (hold | choke | grab)\r\n")
            return
        vict = get_char_vis(g, ch, search_target(arg), FindFlag.CHAR_ROOM)
        if vict is None:
            vict = ch.fighting
            if vict is None:
                ch.send("That target isn't here.\r\n")
                return
        if not ch.can_kill(vict, None, 0):
            return
        refusal = ""
        if has_flag(vict, AffFlag.KNOCKED):
            refusal = "They are unconcious. What would be the point?\r\n"
        elif vict.grappled or vict.absorbby:
            refusal = "They are currently in someone else's grasp!\r\n"
        elif vict.absorbing:
            refusal = "They are currently absorbing from someone!\r\n"
        if refusal:
            ch.send(refusal)
            return
        hold = next((h for h in _GRAPPLE_HOLDS if str_eq_nocase(h.name, arg2)), None)
        if hold is None:
            ch.send("Syntax: grapple (target) (hold | choke | grab | wrap)\r\n")
            return

        perc, prob = ch.skill(Skill.GRAPPLE), axion_dice(g, 0)
        cost = ch.maximum_stamina() // 100
        if ch.current_stamina() < cost:
            ch.send("You do not have enough stamina to grapple!\r\n")
            return
        if _zanzoken_escape(g, ch, vict, _GRAPPLE_ZANZOKEN, cost):
            return
        perc += _speed_modifier(g, ch, vict)
        if (ch.current_power_level() * 0.02 * ch.aff_abils.str < vict.current_power_level() * 0.01 * vict.aff_abils.str
                or (ch.current_power_level() * 0.01 * ch.aff_abils.str < vict.current_power_level() * 0.01 * vict.aff_abils.str and rand_number(g, 1, 4) == 1)):  # fmt: skip
            _grapple_fails(g, ch, vict, _OVERPOWERED, cost)
            return
        if perc < prob:
            _grapple_fails(g, ch, vict, _AVOIDED, cost)
            return
        if hold.grap == 3 and not vict.has_arms():
            ch.send("They don't even have an arm to grab onto!\r\n")
            return
        if hold.grap == 4 and ch.race is not Race.MAJIN:
            ch.send("Your body is not flexible enough to wrap around a target!\r\n")
            return
        if hold.revealed:
            ch.reveal_hiding(0)
        act_triple(g, hold.msgs, ch, None, vict)
        ch.grappling = vict
        ch.grap = hold.grap
        vict.grappled = ch
        vict.grap = hold.grap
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


class CmdTrip(Command):
    names = ("trip",)
    min_position = POS_FIGHTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if not ch.check_skill(Skill.TRIP) and not ch.is_npc():
            return
        cost = ch.effective_maximum_power_level() // 200
        if cost > ch.current_stamina():
            ch.send("You don't have enough stamina.\r\n")
            return
        perc, prob = ch.skill_for_attempt(Skill.TRIP), rand_number(g, 1, 114)
        if perc == 0:
            perc = ch.total_level() + rand_number(g, 1, 10)

        vict = get_char_vis(g, ch, search_target(arg), FindFlag.CHAR_ROOM) if arg else None
        if vict is None:
            foe = ch.fighting
            if foe is None or foe.in_room != ch.in_room:
                ch.send("That target isn't here.\r\n")
                return
            vict = foe
        if not ch.can_kill(vict, None, 0):
            return
        refusal = ""
        if has_flag(vict, AffFlag.FLYING):
            refusal = "They are flying and are not on their feet!\r\n"
        elif vict.position == POS_SITTING:
            refusal = "They are not on their feet!\r\n"
        elif has_flag(vict, PlayerFlag.HEALT):
            refusal = "They are inside a healing tank!\r\n"
        if refusal:
            ch.send(refusal)
            return
        perc += _speed_modifier(g, ch, vict)
        if _zanzoken_escape(g, ch, vict, _TRIP_ZANZOKEN, cost):
            return

        ch.reveal_hiding(0)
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
            ch.improve_skill(Skill.TRIP, 0)
            ch.lose_stamina(cost, 0)
            ch.wait = PULSE_4SEC
            if ch.fighting is not vict:
                set_fighting(g, ch, vict)
            if vict.fighting is not ch:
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
        ch.improve_skill(Skill.TRIP, 0)
        ch.lose_stamina(cost, 0)
        vict.position = POS_SITTING
        ch.wait = PULSE_4SEC
        if ch.fighting is None:
            set_fighting(g, ch, vict)
        if vict.fighting is None:
            set_fighting(g, vict, ch)


class CmdRip(Command):
    names = (Name("rip", "ri"),)

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if ch.is_npc():
            return
        if not arg:
            ch.send("Rip the tail off who?\r\n")
            return
        vict = find_char(g, ch, search_target(arg), FindFlag.CHAR_ROOM, "That target isn't here.\r\n")
        if reject(vict, g, ch):
            return
        if not has_flag(vict, PlayerFlag.TAIL) and not has_flag(vict, PlayerFlag.STAIL):
            ch.send("They do not have a tail to rip off!\r\n")
            return
        if ch is vict:
            ch.reveal_hiding(0)
            act(g, "@rYou grab your own tail and yank it off!@n", True, ch, None, None, act_target(act_to.actor))
            act(g, "@R$n@r grabs $s own tail and yanks it off!@n", True, ch, None, None, act_target(act_to.room))
            vict.lose_tail()
            return
        if ch.current_stamina() < ch.maximum_stamina() // 20:
            ch.send("You are too tired to manage to grab their tail!\r\n")
            return
        if ch.position <= POS_SLEEPING:  # reaching over in their sleep; quirk: costs stamina by their max ki
            ch.lose_stamina(ch.maximum_ki() // 20, 0)
            ch.reveal_hiding(0)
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
            vict.lose_tail()
            return
        ch.lose_stamina(ch.maximum_stamina() // 20, 0)
        ch.reveal_hiding(0)
        if ch.speed() <= vict.speed():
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
        elif ch.current_power_level() > vict.current_power_level() * 2:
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
            vict.lose_tail()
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


class CmdDrag(Command):
    names = (Name("drag", "dra"),)
    min_position = POS_STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if ch.is_npc():
            return
        dragged = ch.drag
        if dragged is not None:
            ch.drag = None
            dragged.dragged = None
            act(g, "@wYou stop dragging @C$N@W.@n", True, ch, None, dragged, act_target(act_to.actor))
            act(g, "@C$n@W stops dragging @c$N@W.@n", True, ch, None, dragged, act_target(act_to.room))
            return
        refusal = ""
        if has_flag(ch, PlayerFlag.PILOTING):
            refusal = "You are busy piloting a ship!\r\n"
        elif ch.carried_character():
            refusal = "You are busy carrying someone at the moment.\r\n"
        elif not arg:
            refusal = "Who do you want to drag?\r\n"
        elif ch.fighting:
            refusal = "You are a bit busy fighting right now!\r\n"
        elif room_sect(g, ch.in_room) in (SECT_WATER_NOSWIM, SECT_WATER_SWIM):
            refusal = "You decide to not be a tugboat instead.\r\n"
        if refusal:
            ch.send(refusal)
            return
        vict = find_char(g, ch, search_target(arg), FindFlag.CHAR_ROOM, "Drag who?\r\n")
        if reject(vict, g, ch):
            return
        if vict is ch:
            refusal = "You can't drag yourself.\r\n"
        elif vict.dragged:
            refusal = "They are already being dragged!\r\n"
        elif vict.is_npc() and has_flag(vict, MobFlag.NOKILL):
            refusal = "They are not to be touched!\r\n"
        if refusal:
            ch.send(refusal)
            return
        ch.reveal_hiding(0)
        if vict.position != POS_SLEEPING:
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
            if vict.is_npc() and not vict.fighting:
                set_fighting(g, vict, ch)
            return
        if vict.pc_weight() + vict.carry_weight > ch.maximum_carry_weight():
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
        ch.drag = vict
        vict.dragged = ch
        # quirk: the roll is never 0, so whoever isn't knocked out or magically asleep always feels it
        if not has_flag(vict, AffFlag.KNOCKED) and not has_flag(vict, AffFlag.SLEEP) and rand_number(g, 1, 3):
            vict.send("You feel your sleeping body being moved.\r\n")
            if vict.is_npc() and not vict.fighting:
                set_fighting(g, vict, ch)


class CmdStop(Command):
    names = (Name("stop", "sto"),)
    min_position = POS_STANDING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if ch.is_npc():
            return
        if not ch.fighting:
            ch.send("You are not even fighting!\r\n")
            return
        act(g, "@CYou move out of your fighting posture.@n", True, ch, None, None, act_target(act_to.actor))
        act(g, "@c$n@C moves out of $s fighting posture.@n", True, ch, None, None, act_target(act_to.room))
        stop_fighting(g, ch)
        ch.wait = PULSE_2SEC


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


def _tell_of_hold(g: GameWorld, m: act_msgs, holder: Character, held: Character) -> None:
    act(g, m.to_room, m.hide, holder, None, held, act_target(act_to.notvict))
    act(g, m.to_vict, m.hide, holder, None, held, act_target(act_to.vict))
    act(g, m.to_char, m.hide, holder, None, held, act_target(act_to.actor))


def _struggle(
    g: GameWorld,
    ch: Character,
    holder: Character,
    holder_now: Callable[[], Character | None],
    release: Callable[[Character], None],
) -> None:
    """After a failed try, a one in three chance of hurting the holder enough to break free if it knocks them out"""
    _tell_of_hold(g, _STRUGGLES, holder, ch)
    if rand_number(g, 1, 3) == 3:
        hurt(g, 0, 0, ch, holder, None, int(ch.effective_maximum_power_level() * 0.025), 0)
        # the blow can end the hold itself, knocking out or killing the holder; it used to crash here then
        still = holder_now()
        if still is not None and still.position == POS_SLEEPING:
            _tell_of_hold(g, _BROKE_LOOSE, still, ch)
            release(still)
    ch.wait = PULSE_2SEC


def _fight_back(g: GameWorld, ch: Character, holder: Character) -> None:
    if ch.fighting is None:
        set_fighting(g, ch, holder)
    if holder.fighting is None:
        set_fighting(g, holder, ch)


class CmdEscape(Command):
    names = (Name("escape", "esca"),)
    min_position = POS_RESTING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if not ch.absorbby and not ch.grappled:
            ch.send("You are not in anyone's grasp!\r\n")
            return
        num = ch.aff_abils.str
        offender = nn(ch.absorbby or ch.grappled)
        opl, dpl = offender.current_power_level(), ch.current_power_level()
        absorbby = ch.absorbby
        skill = absorbby.skill(Skill.ABSORB) if absorbby is not None else nn(ch.grappled).skill(Skill.GRAPPLE)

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

        absorber = ch.absorbby
        if absorber is not None:
            if escaped:
                _tell_of_hold(g, _BROKE_LOOSE, absorber, ch)
                _fight_back(g, ch, absorber)
                _release_absorb(absorber, ch)
            else:
                _struggle(g, ch, absorber, lambda: ch.absorbby, lambda holder: _release_absorb(holder, ch))

        grappler = ch.grappled
        if grappler is not None:
            if not escaped:
                _struggle(g, ch, grappler, lambda: ch.grappled, lambda holder: _release_grapple(holder, ch))
                return
            if grappler.grap == 4:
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
                act(
                    g,
                    "@MYou reform your body mere moments later.@n",
                    True,
                    grappler,
                    None,
                    None,
                    act_target(act_to.actor),
                )
                act(
                    g, "@C$n@M reforms $s body mere moments later.", True, grappler, None, None, act_target(act_to.room)
                )
            else:
                _tell_of_hold(g, _BROKE_LOOSE, grappler, ch)
            _fight_back(g, ch, grappler)
            _release_grapple(grappler, ch)


def _stop_blocking(g: GameWorld, ch: Character, blocked: Character) -> None:
    act_triple(
        g,
        act_msgs(
            "@wYou stop blocking @c$N@w.@n", "@C$n@w stops blocking you.@n", "@C$n@w stops blocking @c$N@w.@n", True
        ),
        ch,
        None,
        blocked,
    )
    blocked.blocked = None
    ch.blocks = None


class CmdBlock(Command):
    names = ("block",)
    min_position = POS_FIGHTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if ch.is_npc():
            return
        blocking = ch.blocks
        if not arg:
            if blocking is not None:
                _stop_blocking(g, ch, blocking)
            else:
                ch.send("You want to block who?\r\n")
            return
        vict = find_char(g, ch, search_target(arg), FindFlag.CHAR_ROOM, "You do not see the target here.\r\n")
        if reject(vict, g, ch):
            return
        refusal = ""
        if blocking is vict:
            refusal = "They are already blocked by you!\r\n"
        elif ch is vict:
            refusal = "You can't block yourself, are you mental?\r\n"
        elif vict.blocked:
            refusal = "They are already blocked by someone else!\r\n"
        if refusal:
            ch.send(refusal)
            return
        if blocking is not None:
            _stop_blocking(g, ch, blocking)
        ch.blocks = vict
        vict.blocked = ch
        ch.reveal_hiding(0)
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


def _unstealable(g: GameWorld, obj: Object, worn: bool) -> str:
    """Why obj can't be stolen, if it can't; worn things are checked a little differently"""
    cant, keys = "You can't steal that!\r\n", "No stealing keys!\r\n"
    vnum = obj_get_vnum(g, obj)
    # quirk: only worn things are kept safe by these two ranges
    if opt_ge(vnum, obj_vnum(20000)) or (worn and (_between(vnum, 18800, 18999) or _between(vnum, 19100, 19199))):
        return cant
    # quirk: a worn key is called a key, a carried one that can't be stolen isn't
    if worn and obj.type_flag == ITEM_KEY:
        return keys
    if has_flag(obj, ExtraFlag.NOSTEAL):
        return cant
    if obj.type_flag == ITEM_KEY:
        return keys
    return ""


def _cannot_take(g: GameWorld, ch: Character, vict: Character, obj: Object, worn: bool) -> str:
    """Why ch can't take obj from vict, if they can't"""
    if not events.give(obj, vict, ch):
        return "Impossible!\r\n"
    why = _unstealable(g, obj, worn)
    if why:
        return why
    if obj.weight + ch.carried_weight() > ch.maximum_carry_weight():
        return "You can't carry that much weight.\r\n"
    if ch.carry_items + 1 > ch.maximum_carried_items():
        return "You don't have the room for it right now!\r\n"
    return ""


def _caught_stealing(g: GameWorld, ch: Character, vict: Character, stands: bool) -> None:
    """Caught at it: ch waits, an npc fights, and both learn from it"""
    ch.wait = PULSE_3SEC
    if vict.is_npc():
        if stands:
            vict.position = POS_STANDING
        set_fighting(g, vict, ch)
    ch.improve_skill(Skill.SLEIGHT_OF_HAND, 2)
    vict.improve_skill(Skill.SPOT, 1)


def _theft_logged(g: GameWorld, ch: Character, vict: Character, what: str) -> None:
    if vict.is_npc():
        return
    set_flag(vict, PlayerFlag.STOLEN, True)
    mudlog(
        g,
        LOG_NRM,
        max(ADMLVL_GRGOD, ch.invis_level),
        True,
        "THEFT: {} has stolen {}@n from {}",
        ch.display_name(),
        what,
        vict.display_name(),
    )


def _steal_zenni(g: GameWorld, ch: Character, vict: Character, prob: int, perc: int) -> None:
    if prob <= perc:
        ch.reveal_hiding(0)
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
    if vict.gold <= 0:
        ch.send("It appears like they are broke...\r\n")
        return
    gold = vict.gold // 100 * rand_number(g, 1, 10) if vict.gold > 100 else vict.gold
    if gold + ch.gold > ch.maximum_gold():
        ch.send("You can't hold that much more zenni on your person!\r\n")
        return
    vict.gold = vict.gold - gold
    ch.gold = ch.gold + gold
    _theft_logged(g, ch, vict, str_format("{} zenni", add_commas(gold)))
    if gold > 1:
        ch.send("Bingo!  You got {:d} zenni.\r\n", gold)
    else:
        ch.send("You manage to swipe a solitary zenni.\r\n")
    if axion_dice(g, 0) > prob:
        ch.send("You think that your movements might have been a bit obvious.\r\n")
        ch.reveal_hiding(0)
        act(g, "@R$n@r just stole zenni from @R$N@r!@n", True, ch, None, vict, act_target(act_to.room))
        vict.send("You feel like something may be missing...\r\n")
        if vict.is_npc() and rand_number(g, 1, 3) == 3:
            set_fighting(g, vict, ch)
        vict.improve_skill(Skill.SPOT, 1)
    ch.improve_skill(Skill.SLEIGHT_OF_HAND, 1)


def _steal_worn(g: GameWorld, ch: Character, vict: Character, arg: str, prob: int, perc: int) -> None:
    """Something vict wears, which can only be taken while they sleep"""
    eq_pos = 0
    while eq_pos < NUM_WEARS:
        worn = vict.worn[eq_pos]
        if worn is not None and isname(arg, worn.name) and ch.can_see_object(worn):
            break
        eq_pos += 1
    if eq_pos == NUM_WEARS:
        act(g, "$E isn't wearing that item.", False, ch, None, vict, act_target(act_to.actor))
        return
    obj = nn(vict.worn[eq_pos])
    if vict.position > POS_SLEEPING:
        ch.send("Steal worn equipment from them while they are awake? That's a stupid idea...\r\n")
        return
    why = _cannot_take(g, ch, vict, obj, True)
    if why:
        ch.send(why)
        return
    if prob <= perc:
        ch.reveal_hiding(0)
        vict.position = POS_SITTING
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
        ch.send("You think that your movements might have been a bit obvious.\r\n")
        ch.reveal_hiding(0)
        act(g, "@R$n@r just stole $p@r from @R$N@r!@n", True, ch, obj, vict, act_target(act_to.room))
        vict.send("You feel your body being disturbed.\r\n")
        vict.improve_skill(Skill.SPOT, 1)
    # quirk: unlike anything else stolen, this isn't logged and doesn't mark the victim
    ch.inventory.add(vict.equipment.unequip(eq_pos))
    ch.improve_skill(Skill.SLEIGHT_OF_HAND, 1)


def _steal_carried(g: GameWorld, ch: Character, vict: Character, obj: Object, prob: int, perc: int) -> None:
    why = _cannot_take(g, ch, vict, obj, False)
    if why:
        ch.send(why)
        return
    if prob <= perc:
        ch.reveal_hiding(0)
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
    obj.leave()
    ch.inventory.add(obj)
    _theft_logged(g, ch, vict, obj.short_description)
    if axion_dice(g, 0) > prob:
        ch.reveal_hiding(0)
        ch.send("You think that your movements might have been a bit obvious.\r\n")
        act(g, "@R$n@r just stole $p@r from @R$N@r!@n", True, ch, obj, vict, act_target(act_to.room))
        vict.send("You feel like something may be missing...\r\n")
        if vict.is_npc() and rand_number(g, 1, 3) == 3:
            set_fighting(g, vict, ch)
        vict.improve_skill(Skill.SPOT, 1)
    ch.improve_skill(Skill.SLEIGHT_OF_HAND, 1)


class CmdSteal(Command):
    names = (Name("steal", "ste"),)
    min_position = POS_STANDING
    min_level = 1

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if not ch.skill(Skill.SLEIGHT_OF_HAND):
            if slot_count(ch) + 1 > ch.skill_slots:
                ch.send("You can't learn any more skills and thus can not steal right now!\r\n")
                return
            ch.send("You learn the very veeeery basics of theft. Which is don't get caught.\r\n")
            ch.set_skill_base(Skill.SLEIGHT_OF_HAND, 1)

        prob, perc = ch.skill(Skill.SLEIGHT_OF_HAND), 0
        arg, rest = take_arg(argument)
        arg2, rest = take_arg(rest)

        if ch.is_playing_song():
            return
        if not arg:
            ch.send("An important basic of theft is actually having a victim!\r\n")
            return
        vict = find_char(g, ch, search_target(arg2), FindFlag.CHAR_ROOM, "Steal what from who?\r\n")
        if reject(vict, g, ch):
            return
        if vict is ch:
            ch.send("Come on now, that's rather stupid!\r\n")
            return
        if not ch.can_kill(vict, None, 0):
            return
        refusal = ""
        if ch.total_level() <= 8:
            refusal = "You are trapped inside the newbie shield until level 9 and can't piss off those bigger and better than you. Awww...\r\n"
        elif has_flag(vict, MobFlag.NOKILL) and ch.admlevel == ADMLVL_NONE:
            refusal = "That isn't such a good idea...\r\n"
        elif ch.current_stamina() < ch.maximum_stamina() // 40 + ch.carry_weight:
            refusal = "You do not have enough stamina.\r\n"
        if refusal:
            ch.send(refusal)
            return

        # How watchful vict is (perc) against how deft ch is (prob)
        if not vict.is_npc() and vict.skill(Skill.SPOT):
            perc = vict.skill(Skill.SPOT) + vict.aff_abils.intel
        else:
            perc = rand_number(g, vict.aff_abils.intel, vict.aff_abils.intel + 10)
            if vict.is_npc():
                perc = int(perc + vict.total_level() * 0.25)
        if vict.position == POS_SITTING:
            perc -= 5
        if vict.position == POS_RESTING:
            perc -= 10
        if vict.position <= POS_SLEEPING:
            perc -= 25
        prob += ch.aff_abils.dex
        perc += rand_number(g, -5, 5)
        prob += rand_number(g, -5, 5)

        awake = vict.position != POS_SLEEPING
        if axion_dice(g, 0) > 100 and awake:  # Unlucky!
            ch.reveal_hiding(0)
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
            ch.reveal_hiding(0)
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
            ch.wait = PULSE_3SEC
            if vict.is_npc():
                set_fighting(g, vict, ch)
            vict.improve_skill(Skill.SPOT, 1)
            return
        if str_eq_nocase(arg, "zenni"):
            _steal_zenni(g, ch, vict, prob, perc)
            return
        t = search_target(arg)
        obj = get_obj_in_list_vis(g, ch, t, vict.carrying)
        if obj is not None:
            _steal_carried(g, ch, vict, obj, prob, perc)
        else:
            _steal_worn(g, ch, vict, t.name, prob, perc)  # the name as the finder left it, without any "2."

"""Scouters, SNET, telepathy and eavesdropping, as libs/dbat/src/commands/other/scouter.cpp (split from act.other.c):
telepathy, eavesdrop, snet, scouter, and check_eq (the training commands' check for what ch can still wear)."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dataclasses import dataclass

from dbat.commands.base import Command, Name
from dbat.commands.cmdargs import find_char, reject
from dbat.commands.informative.help import add_history
from dbat.commands.informative.look import look_at_room
from dbat.commands.objects import perform_remove
from dbat.consts import (
    AdminLevel,
    AffFlag,
    BonusTrait,
    ConnectionState,
    Direction,
    ExitFlag,
    ExtraFlag,
    FindFlag,
    History,
    Limb,
    PlayerFlag,
    Position,
    RoomFlag,
    SearchResult,
    WearSlot,
    act_to,
)
from dbat.entities import Character, Object
from dbat.entities.character_utils import (
    planet_check,
)
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.objects import obj_get_vnum
from dbat.net.messages import act, act_msgs, act_target, act_triple
from dbat.races import Race
from dbat.skills import Skill
from dbat.storage.players import intro_known, save_player
from dbat.structs import obj_vnum, room_vnum
from dbat.systems.graph import find_first_step
from dbat.systems.search import search_target
from dbat.util.args import skip_spaces, take_arg, take_word
from dbat.util.formatting import str_format
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import CAP, add_commas, fname, parse_int, str_eq_nocase
from dbat.vnum import opt_ge, opt_gt, opt_le
lazy from dbat.net.session import GameSession

__all__ = ["CmdEavesdrop", "CmdScouter", "CmdSnet", "CmdTelepathy", "check_eq"]

_SENSELESS = "Oh that makes a lot of sense...\r\n"
_ARTIFICIAL = "You can't touch the mind of such an artificial being.\r\n"
_MINDLESS = "You can't touch the mind of such a thing.\r\n"


def _telepathy_cost(ch: Character) -> None:
    """What any use of telepathy costs"""
    ch.lose_ki(ch.maximum_ki() // 40, 0)


def _telepathy_far(ch: Character, target: str) -> None:
    """telepathy far: looking at the room vict is in through their eyes"""
    if ch.is_npc():
        return
    vict = find_char(ch, search_target(target), FindFlag.CHAR_WORLD, "Look through who's eyes?\r\n")
    if reject(vict, ch):
        return
    refusal = ""
    if vict is ch:
        refusal = _SENSELESS
    elif vict.is_npc():
        refusal = _MINDLESS
    elif vict.admlevel > ch.admlevel:
        refusal = "Their mental power oustrips your's by unfathomable measurements!\r\n"
    elif has_flag(ch, AffFlag.SHOCKED):
        refusal = "Your mind has been shocked by telepathic feedback! You are not able to use telepathy right now.\r\n"
    elif vict.race is Race.ANDROID:
        refusal = _ARTIFICIAL
    elif vict.skill(Skill.TELEPATHY) + vict.aff_abils.intel > ch.skill(Skill.TELEPATHY) + ch.aff_abils.intel:
        refusal = "They throw off your attempt with their own telepathic abilities!\r\n"
    elif ch.in_room == vict.in_room:
        refusal = "They are in the same room as you!\r\n"
    elif has_flag(vict, AffFlag.BLIND):
        refusal = "They are blind!\r\n"
    elif has_flag(vict, PlayerFlag.EYEC):
        refusal = "Their eyes are closed!\r\n"
    if refusal:
        ch.send(refusal)
        return
    look_at_room(vict.in_room, ch, 0)
    ch.send("You see all this through their eyes!\r\n")
    if vict.aff_abils.intel > ch.aff_abils.intel:
        ch.send("You feel like someone was using your mind for something...\r\n")
    _telepathy_cost(ch)


def _telepathy_link(ch: Character, target: str) -> None:
    """telepathy link: breaking the link ch has, or making one with vict"""
    g = ch.world
    if ch.is_npc():
        return
    linked = ch.mindlink
    if linked is not None:
        act_triple(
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
        linked.mindlink = None
        ch.mindlink = None
        ch.linker = False
        return
    vict = find_char(ch, search_target(target), FindFlag.CHAR_WORLD, "Link with the mind of who?\r\n")
    if reject(vict, ch):
        return
    refusal = ""
    if vict is ch:
        refusal = _SENSELESS
    elif vict.is_npc():
        refusal = _MINDLESS
    elif vict.race is Race.ANDROID:
        refusal = _ARTIFICIAL
    elif vict.skill(Skill.TELEPATHY):
        refusal = "Kinda pointless when you are both telepathic huh?\r\n"
    elif vict.mindlink is not None:
        refusal = "Someone else is already telepathically linked with them.\r\n"
    if refusal:
        ch.send(refusal)
        return
    if ch.skill(Skill.TELEPATHY) < axion_dice(g, int(vict.aff_abils.intel * 0.1)):
        act(
            "@R$n@r tried to link $s mind with yours, but you manage to force a break in the link!@n",
            False,
            ch,
            None,
            vict,
            act_target(act_to.vict),
        )
        act(
            "@R$N@r manages to sense the intrusion and with $S intelligence push you out!@n",
            False,
            ch,
            None,
            vict,
            act_target(act_to.actor),
        )
        return
    act_triple(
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
    vict.send("@wIf this is undesirable, Try: meditate break@n\r\n")
    vict.mindlink = ch
    ch.mindlink = vict
    ch.linker = True


# The word for an alignment: the first whose bound it is above
_ALIGNMENTS: tuple[tuple[int, str], ...] = (
    (999, "Saint         "), (750, "Extremely Good"), (500, "Really Good   "), (250, "Good          "),
    (100, "Pretty Good   "), (50, "Sorta Good    "), (-50, "Neutral       "), (-100, "Sorta Evil    "),
    (-500, "Pretty Evil   "), (-751, "Evil          "), (-(2**31), "Extremely Evil"),  # INT_MIN
)  # fmt: skip


def _telepathy_read(ch: Character, target: str) -> None:
    """telepathy read: what vict, in the room, is"""
    g = ch.world
    vict = find_char(ch, search_target(target), FindFlag.CHAR_ROOM, "Read the mind of who?\r\n")
    if reject(vict, ch):
        return
    if vict is ch:
        ch.send(_SENSELESS)
        return
    if vict.race is Race.ANDROID:
        ch.send(_ARTIFICIAL)
        return
    if axion_dice(g, 0) > ch.skill(Skill.TELEPATHY):
        _telepathy_cost(ch)
        act(
            "@wYou attempt to read $N's@w mind, but fail to see it clearly.@n",
            True,
            ch,
            None,
            vict,
            act_target(act_to.actor),
        )
        if rand_number(g, 1, 15) >= 14 and not has_flag(ch, AffFlag.SHOCKED):
            act("@MYour mind has been shocked!@n", True, ch, None, None, act_target(act_to.actor))
            set_flag(ch, AffFlag.SHOCKED, True)
        else:
            ch.improve_skill(Skill.TELEPATHY, 0)
        return
    if vict.skill(Skill.TELEPATHY) >= ch.skill(Skill.TELEPATHY) and rand_number(g, 1, 2) == 2:
        _telepathy_cost(ch)
        act_triple(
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
        ch.improve_skill(Skill.TELEPATHY, 0)
        return
    ch.send("@wYou peer into their mind:\r\n")
    _telepathy_cost(ch)
    ch.send("@GName      @D: @W{}@n\r\n", vict.display_name())
    ch.send("@GRace      @D: @W{}@n\r\n", vict.true_race_name())
    ch.send("@GSensei    @D: @W{}@n\r\n", vict.sensei_name())
    ch.send("@GStr       @D: @W{:d}@n\r\n", vict.aff_abils.str)
    ch.send("@GCon       @D: @W{:d}@n\r\n", vict.aff_abils.con)
    ch.send("@GInt       @D: @W{:d}@n\r\n", vict.aff_abils.intel)
    ch.send("@GWis       @D: @W{:d}@n\r\n", vict.aff_abils.wis)
    ch.send("@GSpd       @D: @W{:d}@n\r\n", vict.aff_abils.cha)
    ch.send("@GAgi       @D: @W{:d}@n\r\n", vict.aff_abils.dex)
    ch.send("@GZenni     @D: @W{}@n\r\n", add_commas(vict.gold))
    ch.send("@GBank Zenni@D: @W{}@n\r\n", add_commas(vict.bank_gold))
    alignment = vict.alignment
    ch.send("@GAlignment @D: @w{}@n\r\n", next(word for above, word in _ALIGNMENTS if alignment > above))
    ch.improve_skill(Skill.TELEPATHY, 0)


def _telepathy_send(ch: Character, target: str, message: str, argument: str) -> None:
    """telepathy (target) (message), or to whoever ch is linked with, all of what they typed"""
    g = ch.world
    vict = ch.mindlink
    if vict is None:
        found = find_char(ch, search_target(target), FindFlag.CHAR_WORLD, "Send your thoughts to who?\r\n")
        if reject(found, ch):
            return
        vict = found
    else:
        message = argument
    if vict is ch:
        ch.send(_SENSELESS)
        return
    if vict.race is Race.ANDROID:
        ch.send(_ARTIFICIAL)
        return
    ch.send("@WYou tell @c{}@W telepathically, @w'@C{}@w'@n\r\n", vict.display_name(), message)
    vict.send("@c{}@W talks to you telepathically, @w'@C{}@w'@n\r\n", ch.display_name(), message)
    g.send_to_imm(
        str_format(
            "@GTELEPATHY: @C{}@G telepaths @c{}, @W'@w{}@W'@n",
            ch.display_name() if ch.admlevel >= AdminLevel.IMMORTAL else ch.account_name(),
            vict.display_name() if vict.admlevel >= AdminLevel.IMMORTAL else vict.account_name(),
            message,
        ),
    )
    _telepathy_cost(ch)


class CmdTelepathy(Command):
    names = (Name("telepathy", "telepa"),)

    def execute(self) -> None:
        ch, argument = self.ch, self.args
        arg, rest = take_word(argument)
        arg2 = skip_spaces(rest)

        if not ch.knows_skill(Skill.TELEPATHY):
            return
        if ch.in_arena():
            ch.send("Lol, no.\r\n")
            return
        if not arg:
            ch.send(
                "Syntax: telepathy [ read ] (target)\r\n        telepathy [ link ] (target)\r\n        telepathy [  far ] (target)\r\n        telepathy (target) (message)\r\n"
            )
            return
        if ch.current_ki() < ch.maximum_ki() // 40:
            ch.send("You do not have enough ki to focus your mental abilities.\r\n")
            return
        if arg == "far":
            _telepathy_far(ch, arg2)
        elif arg == "link":
            _telepathy_link(ch, arg2)
        elif arg == "read":
            _telepathy_read(ch, arg2)
        else:
            _telepathy_send(ch, arg, arg2, argument)


class CmdEavesdrop(Command):
    names = (Name("eavesdrop", "eaves"),)
    min_position = Position.RESTING

    def execute(self) -> None:
        ch, argument = self.ch, self.args
        buf, _ = take_arg(argument)

        if opt_gt(ch.listenroom, room_vnum(0)):
            ch.send("You stop eavesdropping.\r\n")
            ch.listenroom = room_vnum(0)
            ch.eavesdir = None
            return
        if not buf:
            ch.send("In which direction would you like to eavesdrop?\r\n")
            return
        dir_ = Direction.find(buf, abbreviations=False)
        if dir_ is None:
            ch.send("Which directions is that?\r\n")
            return
        if not ch.knows_skill(Skill.EAVESDROP):
            return
        ex = ch.exit(dir_)
        if ex is None:
            ch.send("There is not a room there...\r\n")
        elif ExitFlag.CLOSED in ex.exit_info and ex.keyword:
            ch.send("The {} is closed.\r\n", fname(ex.keyword))
        else:
            ch.listenroom = ex.to_room
            ch.eavesdir = dir_
            ch.send("Okay.\r\n")


def check_eq(ch: Character) -> None:
    """Takes off the first thing ch can no longer wear: broken, or held by an arm they've lost"""
    for i in WearSlot:
        obj = ch.equipment[i]
        if obj is None:
            continue
        if has_flag(obj, ExtraFlag.BROKEN):
            to_char = "@W$p@W falls apart and you remove it.@n"
            to_room = "@W$p@W falls apart and @C$n@W remove it.@n"
        elif obj is ch.equipment[WearSlot.WIELD] and ch.limb(Limb.RIGHT_ARM) <= 0:
            to_char = "@WWithout your right arm you let go of @c$p@W!@n"
            to_room = "@C$n@W lets go of @c$p@W!@n"
        elif obj is ch.equipment[WearSlot.OFFHAND] and ch.limb(Limb.LEFT_ARM) <= 0:
            to_char = "@WWithout your left arm you let go of @c$p@W!@n"
            to_room = "@C$n@W lets go of @c$p@W!@n"
        else:
            continue
        act(to_char, False, ch, obj, None, act_target(act_to.actor))
        act(to_room, False, ch, obj, None, act_target(act_to.room))
        perform_remove(ch, i)
        return


def _has_scanner(ch: Character) -> bool:
    return any(obj_get_vnum(obj) == obj_vnum(13600) for obj in ch.inventory)


def _in_pocket_dimension(room: room_vnum | None) -> bool:
    return opt_ge(room, room_vnum(19800)) and opt_le(room, room_vnum(19899))


def _snet_blocked(ch: Character) -> str:
    """Where a scouter's message can't come from"""
    g = ch.world
    room = ch.in_room
    if has_flag(g.room(room), RoomFlag.HBTC):
        return "This is a different dimension!\r\n"
    if ch.in_arena():
        return "Lol, no.\r\n"
    if has_flag(g.room(room), RoomFlag.PAST):
        return "This is the past, you can't talk on scouter net!\r\n"
    if has_flag(g.room(room), RoomFlag.HELL):
        return "The fire eats your transmission!\r\n"
    if _in_pocket_dimension(room):
        return "Your signal will not be able to escape the walls of the pocket dimension.\r\n"
    return ""


def _snet_reaches(ch: Character, d: GameSession) -> bool:
    """Whether a mortal with a scouter is where ch's message can reach them"""
    g = ch.world
    assert d.character is not None
    from_, there = ch.in_room, d.character.in_room
    if d.state != ConnectionState.PLAYING or there == from_:
        return False
    if has_flag(g.room(there), RoomFlag.HBTC) or has_flag(g.room(there), RoomFlag.PAST):
        return False
    # the afterlife only hears the afterlife, and the living only the living
    if has_flag(g.room(there), RoomFlag.RHELL) != has_flag(g.room(from_), RoomFlag.RHELL) or has_flag(
        g.room(there), RoomFlag.AL
    ) != has_flag(g.room(from_), RoomFlag.AL):
        return False
    if d.character.position == Position.SLEEPING:
        return False
    return not _in_pocket_dimension(there)


_BAND, _BROADCAST, _CALL = range(3)


@dataclass(slots=True)
class _Transmission:
    """What is said on the scouter net: on ch's frequency (a band), to every scouter ("*"), or a call to one scouter
    by its number."""

    kind: int
    arg: str
    arg2: str
    call: int
    freq: int
    voice: str

    def said(self) -> str:
        """quirk: CAP() capitalises arg itself, so on a band ch's own echo is capitalised only if someone heard it"""
        if self.kind == _BAND:
            self.arg = CAP(self.arg)
            return str_format("{} {}", self.arg, self.arg2)
        self.arg2 = CAP(self.arg2)
        return self.arg2

    def band(self) -> str:
        return str_format("@D[@WSNET FREQ@D: @Y{:d}@D]", self.freq)

    def broadcast(self) -> str:
        return str_format("@D[@WSNET FREQ@D: @Y{:d} @mBroadcast@D]", self.freq)


class CmdSnet(Command):
    names = ("snet",)
    priority = 20
    min_position = Position.RESTING

    def execute(self) -> None:
        ch, argument = self.ch, self.args
        arg, rest = take_word(argument)
        arg2 = skip_spaces(rest)

        blocked = _snet_blocked(ch)
        if blocked:
            ch.send(blocked)
            return
        obj = ch.equipment[WearSlot.EYE]
        if obj is None:
            ch.send("You do not have a scouter on.\r\n")
            return
        if not arg:
            ch.send("[Syntax] snet < [1-999] | check | #(scouter number) | * message | message>\r\n")
            return

        call = -1
        if "#" in arg:
            arg = arg.replace("#", "")
            call = parse_int(arg)
            if call <= -1:
                ch.send("Call what personal scouter number?\r\n")
                return
        if str_eq_nocase(arg, "check"):
            ch.send("Your personal scouter number is: {:d}\r\n", ch.id)
            return
        channel = parse_int(arg) if call <= -1 else 0
        if channel > 0:
            obj.scoutfreq = min(channel, 999)
            act(
                "@wYou push some buttons on $p@w and change its channel.", True, ch, obj, None, act_target(act_to.actor)
            )
            act(
                "@C$n@w pushes some buttons on $p@w and changes its channel.",
                True,
                ch,
                obj,
                None,
                act_target(act_to.room),
            )
            return
        if ch.has_bonus(BonusTrait.MUTE):
            ch.send("You are unable to speak though.\r\n")
            return
        if obj.scoutfreq == 0:
            obj.scoutfreq = 1
        kind = _CALL if call > -1 else _BROADCAST if str_eq_nocase(arg, "*") else _BAND
        t = _Transmission(kind, arg, arg2, call, obj.scoutfreq, ch.voice or "A generic voice")
        reached = _transmit(ch, t)
        _snet_echo(ch, t, reached)


def _transmit(ch: Character, t: _Transmission) -> bool:
    """t heard by every admin, and every scouter it reaches; whether a call reached its scouter."""
    g = ch.world
    reached = False
    for d in g.each_connection():
        who = d.character
        if who is None or who is ch:
            continue
        # It will always be heard and logged for admin.
        if who.admlevel >= AdminLevel.IMMORTAL:
            tag = (
                t.band()
                if t.kind == _BAND
                else t.broadcast()
                if t.kind == _BROADCAST
                else str_format("@D[@WCall to @R#@Y{:d}@D]", t.call)
            )
            hist = str_format("@C{} ({}) is heard, {} @G{}@n\r\n", t.voice, ch.display_name(), tag, t.said())
            who.send(hist)
            add_history(who, hist, History.SNET)
            continue
        if not _snet_reaches(ch, d):
            continue
        theirs = who.equipment[WearSlot.EYE]
        if theirs is None:
            continue
        if theirs.scoutfreq == 0:
            theirs.scoutfreq = 1
        if t.kind == _BAND and theirs.scoutfreq == t.freq:
            tag = t.band()
        elif t.kind == _BROADCAST:
            tag = t.broadcast()
        elif t.kind == _CALL and who.id == t.call:
            tag = str_format("@D[@R#@W{:d} @Ycalling YOU@D]", ch.id)
            reached = True
        else:
            continue
        hist = str_format(
            "@C{} is heard @W(@c{}@W), {} @G{}@n\r\n",
            t.voice,
            who.introduced_name(ch) if intro_known(who, ch) == 1 else "Unknown",
            tag,
            t.said(),
        )
        who.send("{}", hist)
        add_history(who, hist, History.SNET)
        if _has_scanner(who):
            who.send("@WScanner@D: @Y{}@n\r\n", ch.sense_location())
    return reached


def _snet_echo(ch: Character, t: _Transmission, reached: bool) -> None:
    """What ch hears of their own transmission, and the room of ch saying it; whether a call or the afterlife cut it
    short."""
    g = ch.world
    ch.reveal_hiding(3)
    if t.kind == _BAND:
        hist = str_format("@CYou {} @G{} {}@n\r\n", t.band(), t.arg, t.arg2)
    elif t.kind == _BROADCAST:
        t.arg2 = CAP(t.arg2)
        hist = str_format("@CYou {} @G{}@n\r\n", t.broadcast(), t.arg2)
    else:
        t.arg2 = CAP(t.arg2)
        hist = str_format("@CYou call @D[@R#@W{:d}@D] @G{}@n\r\n", t.call, t.arg2)
    ch.send("{}", hist)
    add_history(ch, hist, History.SNET)
    act(
        str_format("@C$n@W says into $s scouter, '@G@G{}@W'@n\r\n", t.said()),
        True,
        ch,
        None,
        None,
        act_target(act_to.room),
    )
    if t.kind == _CALL:
        if not reached:
            ch.send("@mThe transmission didn't reach them.@n\r\n")
    elif has_flag(g.room(ch.in_room), RoomFlag.RHELL) or has_flag(g.room(ch.in_room), RoomFlag.AL):
        ch.send("@mThe transmission only reaches those who are in the afterlife.@n\r\n")


# What each kind of scouter can't read without overloading
_SCOUTER_LIMITS = ((ExtraFlag.BSCOUTER, 150000), (ExtraFlag.MSCOUTER, 5000000), (ExtraFlag.ASCOUTER, 15000000))


def _beyond_scouter(scouter: Object, vict: Character) -> bool:
    return any(has_flag(scouter, flag) and vict.current_power_level() >= limit for flag, limit in _SCOUTER_LIMITS)


# The lines of a scouter's reading
_READING_EDGE = "@D|@1                                  @n@D|@n\r\n"
_READING_PL = "@D|@1@RP@r@1o@Rw@r@1e@1@Rr L@r@1e@Rv@r@1e@1@Rl@1@D:"
_READING_KI = "@D|@1@CC@c@1ha@1@Cr@c@1ge@1@Cd Ki @1@D:"
_READING_ST = "@D|@1@YS@y@1ta@1@Ym@y@1in@1@Ya    @1@D:"
_READING_EXTRA = "@D|@1@GE@g@1x@Gt@g@1r@Ga I@g@1nf@Go @D:"


def _reading_top(ch: Character) -> None:
    ch.send("@D,==================================|@n\r\n")
    ch.send(_READING_EDGE)
    ch.send("@D|@1@RReading target...                 @n@D|@n\r\n")
    ch.send(_READING_EDGE)


def _reading_line(ch: Character, label: str, value: str) -> None:
    ch.send("{} @Y{:>21}@n@D|@n\r\n", label, value)


def _reading_error(ch: Character, label: str) -> None:
    ch.send("{}                 @RERROR@n@D|@n\r\n", label)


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
_NOTICED: tuple[tuple[AffFlag | None, str], ...] = (
    (AffFlag.ZANZOKEN, "Zanzoken Prepared"),
    (AffFlag.HASS, "Accelerated Arms"),
    (AffFlag.HEALGLOW, "Healing Glow Prepared"),
    (AffFlag.POISON, "Poisoned"),
    (None, "Explosive Energy"),
)


def _scouter_scan(ch: Character, obj: Object) -> None:
    """scouter scan: everyone on ch's planet, and the way to them or where they are"""
    g = ch.world
    count = 0
    for d in g.each_connection():
        who = d.character
        if (
            d.state != ConnectionState.PLAYING
            or who is None
            or who is ch
            or who.race is Race.ANDROID
            or not planet_check(ch, who)
        ):
            continue
        pathway = ""
        dir_ = find_first_step(g, ch.in_room, who.in_room)
        if dir_ is SearchResult.ERROR:
            pathway = "@rERROR"
        elif dir_ is SearchResult.ALREADY_THERE:
            pathway = "@RHERE"
        elif (
            dir_ is SearchResult.NO_PATH
        ):  # quirk: these two are sent at once, and the reading after gets no way at all
            ch.send("@MUNKNOWN")
        else:
            ch.send("@G{}\r\n", dir_.label)
        same_zone = ch.zone_number() == who.zone_number()
        where = who.sense_location()
        if _beyond_scouter(obj, who):
            ch.send("@D<@GPowerlevel Detected@D:@w ?????????@D> @w---> @C{}@n\r\n", pathway if same_zone else where)
        else:
            ch.send(
                "@D<@GPowerlevel Detected@D: [@Y{}@D]@w ---> @C{}@n\r\n",
                add_commas(who.current_power_level()),
                pathway if same_zone else where,
            )
        count += 1
    if count == 0:
        ch.send("You didn't detect anyone of notice.\r\n")
    else:
        ch.send("{:d} powerlevels detected.\r\n", count)


_POINTED = act_msgs("", "$n points $s scouter at you.", "$n points $s scouter at $N.")


class CmdScouter(Command):
    names = (Name("scouter", "scou"),)
    min_position = Position.RESTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if not ch.has_arms():
            ch.send("You have no available arms!\r\n")
            return
        obj = ch.equipment[WearSlot.EYE]
        if obj is None:
            ch.send("You do not even have a scouter!")
            return
        if not arg:
            ch.send("[Syntax] scouter < target | scan>\r\n")
            return
        ch.reveal_hiding(3)
        if str_eq_nocase("scan", arg):
            _scouter_scan(ch, obj)
            return
        vict = self.find_char(search_target(arg), FindFlag.CHAR_ROOM, "They don't seem to be here.\r\n")
        if self.reject(vict):
            return

        if vict.race is Race.ANDROID:
            act_triple(_POINTED, ch, None, vict)
            _reading_top(ch)
            _reading_error(ch, _READING_PL)
            _reading_error(ch, _READING_KI)
            _reading_error(ch, _READING_ST)
            ch.send(_READING_EDGE)
            _reading_error(ch, _READING_EXTRA)
            ch.send(_READING_EDGE)
            ch.send("@D`==================================|@n\r\n")
            return
        if _beyond_scouter(obj, vict):
            act_triple(_POINTED, ch, None, vict)
            perform_remove(ch, WearSlot.EYE)
            ch.send("Your scouter overloads and explodes!\r\n")
            act("$n's scouter explodes!", False, ch, None, None, act_target(act_to.room))
            obj.extract()
            save_player(ch)
            return
        percent = max(vict.current_stamina(), 1) / max(vict.maximum_stamina(), 1) * 100
        act_triple(_POINTED, ch, None, vict)
        _reading_top(ch)
        _reading_line(ch, _READING_PL, add_commas(vict.current_power_level()))
        if not vict.is_npc():
            _reading_line(ch, _READING_KI, add_commas(vict.charge))
        else:
            _reading_line(
                ch,
                _READING_KI,
                add_commas(vict.mobcharge * rand_number(g, ch.total_level() * 50, ch.total_level() * 200)),
            )
        tiredness = next((word for below, word in _STAMINAS if percent < below), "Energetic")
        _reading_line(ch, _READING_ST, tiredness)
        ch.send(_READING_EDGE)
        ch.send("{} ", _READING_EXTRA)
        noticed = False
        for aff, what in _NOTICED:
            if not has_flag(vict, aff) if aff is not None else not has_flag(vict, PlayerFlag.SELFD):
                continue
            ch.send("{}@Y{:>21}@n@D|@n\n", "@D|@1             " if noticed else "", what)
            noticed = True
        if not noticed:
            ch.send("@Y{:>21}@n@D|@n\n", "None Detected.")
        ch.send(_READING_EDGE)
        ch.send("@D`==================================|@n\r\n")

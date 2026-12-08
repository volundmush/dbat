"""Limits and gains, as libs/dbat/src/systems/local_limits.cpp: experience, levels and conditions gained
(gain_exp(), gain_level(), gain_condition()), timed death traps, and point_update(), the heartbeat's every third of a
game hour: each character's conditions, regeneration (a base rate, the position, each vital's own modifiers), what
wears off or takes hold, the room's hazards and idling; then each object's decay."""

from __future__ import annotations

import os
import subprocess
from collections.abc import Callable
from dataclasses import dataclass, field

from dbat.combat.fighting import regrow_limbs, stop_fighting, update_position
from dbat.commands.other.rp import hint_system
from dbat.consts import (
    IMMLIST_FILE,
    VAL_HATCH_DEST,
    VAL_LIGHT_HOURS,
    VAL_LIGHT_TIME,
    WIZLIST_FILE,
    AdminLevel,
    AffFlag,
    BonusTrait,
    Condition,
    ConnectionState,
    Direction,
    ExtraFlag,
    FightPreference,
    ItemType,
    Limb,
    LogLevel,
    MobFlag,
    Mutation,
    ObjTrig,
    PlayerFlag,
    Position,
    PrefFlag,
    RoomFlag,
    Sector,
    Sky,
    WearSlot,
    act_to,
)
from dbat.entities import Character, Object
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.objects import obj_get_vnum
from dbat.entities.relocate import (
    char_to_room,
    obj_to_room,
)
from dbat.entities.room_utils import (
    cook_element,
    room_get_dmg,
    room_get_geffect,
    room_get_light,
    room_get_timed,
    room_sect,
    room_set_geffect,
    room_set_light,
    room_set_timed,
    room_sunken,
)
from dbat.net.messages import act, act_target
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.skills import Skill
from dbat.storage.players import save_player, write_aliases
from dbat.structs import GameWorld, id_list, obj_vnum, room_vnum
from dbat.systems.class_ import advance_level, level_exp
from dbat.systems.text_pages import reboot_wizlists
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import log_death_trap, mud_log, mudlog
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import add_commas
from dbat.vnum import opt_le, raw_or_none
lazy from dbat.combat.death import death_cry, die
lazy from dbat.combat.rewards import kill_gain
lazy from dbat.commands.movement import CmdFly, has_o2
lazy from dbat.commands.other.dragonballs import dball_count
lazy from dbat.dg import events
lazy from dbat.systems.auction import auction_obj
lazy from dbat.systems.rent import rent_out

__all__ = [
    "gain_condition",
    "gain_exp",
    "gain_exp_regardless",
    "gain_level",
    "point_update",
    "run_autowiz",
    "set_title",
    "timed_dt",
]


def set_title(ch: Character | None, title: str) -> None:
    """quirk: titles are disabled, and setting one only says so."""
    if ch is not None:
        ch.send("Title is disabled for the time being while Iovan works on a brand new and fancier title system.\r\n")


def run_autowiz(g: GameWorld) -> None:
    """Rewrites the wizlist and immlist with the autowiz program, if the config says to."""
    if g.config_info.autowiz.use_autowiz:
        cmd = str_format(
            "nice ../bin/autowiz {:d} {} {:d} {} {:d} &",
            g.config_info.autowiz.min_wizlist_lev,
            WIZLIST_FILE,
            AdminLevel.IMMORTAL,
            IMMLIST_FILE,
            os.getpid(),
        )
        mudlog(g, LogLevel.COMPLETE, AdminLevel.IMMORTAL, False, "Initiating autowiz.")
        subprocess.run(cmd, shell=True, check=False)  # the C++'s system(): a program of the game's own
        reboot_wizlists(g)


def timed_dt(g: GameWorld, ch: Character | None) -> None:
    """With no ch, every room's death-trap timer counted down and each player in a timed death trap checked (BY
    -WELCOR); with ch, ch's room's timer started, or its people killed if it has run out."""

    if ch is None:
        for rrnum in g.rooms.vnums():
            room_set_timed(g, rrnum, room_get_timed(g, rrnum) - (room_get_timed(g, rrnum) != -1))
        for vict in g.each_character():
            if vict.is_npc() or vict.in_room is None or not has_flag(g.room(vict.in_room), RoomFlag.TIMED_DT):
                continue
            timed_dt(g, vict)
        return

    if room_get_timed(g, ch.in_room) < 0:
        room_set_timed(g, ch.in_room, rand_number(g, 2, 5))
        return

    if room_get_timed(g, ch.in_room) == 0:
        for vict in g.room_people(ch.in_room):
            if vict.is_npc() or vict.admlevel >= AdminLevel.IMMORTAL:
                continue
            if has_flag(vict, PlayerFlag.NOTDEADYET):  # the dead already: extract_char() just sets it
                continue
            log_death_trap(vict)
            death_cry(vict)
            vict.extract()


def _mind_read(ch: Character, gain: int) -> tuple[int, int]:
    """Some of ch's gain taken by whoever reads ch's mind, if their levels are near enough: the gain left, and the
    amount read (0 for none)."""
    from dbat.net.messages import act, act_target

    reader = nn(ch.mindlink)
    if ch.total_level() + 20 < reader.total_level() or ch.total_level() - 20 > reader.total_level():
        reader.send("The level difference between the two of you is too great to gain from mind read.\r\n")
        return gain, 0
    act("@GYou've absorbed some new experiences from @W$n@G!@n", False, ch, None, reader, act_target(act_to.vict))
    read = int(gain * 0.12)
    gain -= read
    given = read if read != 0 else 1
    gain_exp(reader, given)
    act(
        "@RYou sense that @W$N@R has stolen some of your experiences with $S mind!@n",
        False,
        ch,
        None,
        reader,
        act_target(act_to.actor),
    )
    return gain, read


def gain_exp(ch: Character, gain: int) -> None:
    """Experience gained (or lost): capped, shared with a mind reader, and at level 100 turned into PL, ki and
    stamina instead."""
    g = ch.world
    gain = min(gain, 20000000)

    if ch.in_arena():
        ch.send("EXP CANCEL: You can not gain experience from the arena.\r\n")
        return

    if has_flag(ch, AffFlag.WUNJO):
        gain = int(gain + gain * 0.15)
    if has_flag(ch, PlayerFlag.IMMORTAL):
        gain = int(gain * 0.95)

    diff = int(gain * 0.15)

    if not ch.is_npc() and ch.total_level() < 1:
        return

    if ch.is_npc():
        # A kill pays at least 1, which can be more than the mob had.
        ch.exp = max(0, ch.exp + gain)
        return

    if gain > 0:
        gain = min(g.config_info.play.max_exp_gain, gain)  # put a cap on the max gain per kill
        obj = ch.equipment[WearSlot.SHOULDERS]
        if obj is not None and obj_get_vnum(obj) == obj_vnum(1127):
            spar = gain
            gain = int(gain + gain * 2.5)
            spar = gain - spar
            ch.send("@D[@BBooster EXP@W: @G+{}@D]\r\n", add_commas(spar))
        if ch.total_level() < 100:
            if ch.mindlink is not None and gain > 0 and not ch.linker:
                gain, _ = _mind_read(ch, gain)
            difff = level_exp(ch, ch.total_level() + 1) * 5
            if (
                ch.total_level() <= 90
                and (
                    level_exp(ch, ch.total_level() + 1) - (ch.exp + gain)
                    <= (level_exp(ch, ch.total_level() + 1) - difff)
                )
            ) or (ch.total_level() >= 91 and level_exp(ch, ch.total_level() + 1) - ch.exp <= -1):
                ch.send("@WYou -@RNEED@W- to @ylevel@W you can't hold any more experience.@n\r\n")
            else:
                ch.exp = ch.exp + gain
        if ch.total_level() < 100 and ch.exp >= level_exp(ch, ch.total_level() + 1):
            ch.send("@rYou have earned enough experience to gain a @ylevel@r.@n\r\n")

        if ch.total_level() == 100 and ch.admlevel < AdminLevel.IMMORTAL:
            if ch.race is Race.KANASSAN or ch.race is Race.DEMON:
                diff = int(diff * 1.3)
            if ch.race is Race.ANDROID:
                diff = int(diff * 1.2)
            if ch.mindlink is not None and gain > 0 and not ch.linker:
                gain, read = _mind_read(ch, gain)
                diff = int(diff - read * 0.15)
            if rand_number(g, 1, 5) >= 2:  # (the C++ told a human the full diff: L10)
                pl = int(diff * 0.8) if ch.race is Race.HUMAN else diff
                ch.gain_base_power_level(pl, False)
                ch.send("@D[@G+@Y{} @RPL@D]@n ", add_commas(pl))
            if rand_number(g, 1, 5) >= 2:  # (and a halfbreed: L10)
                sta = int(diff * 0.85) if ch.race is Race.HALFBREED else diff
                ch.gain_base_stamina(sta, False)
                ch.send("@D[@G+@Y{} @gSTA@D]@n ", add_commas(sta))
            if rand_number(g, 1, 5) >= 2:
                ch.gain_base_ki(diff, False)
                ch.send("@D[@G+@Y{} @CKi@D]@n", add_commas(diff))
    elif gain < 0:
        gain = max(-g.config_info.play.max_exp_loss, gain)  # Cap max exp lost per death
        ch.exp = ch.exp + gain
        if ch.exp < 0:
            ch.exp = 0


_HUNGRY = {1: "You are extremely hungry!\r\n", 9: "You are hungry!\r\n", 19: "You could use something to eat.\r\n"}
_THIRSTY = {
    1: "You are extremely thirsty!\r\n",
    9: "Your throat is pretty dry!\r\n",
    19: "You could use something to drink.\r\n",
}


def gain_condition(ch: Character, condition: Condition, value: int) -> None:
    """A player's hunger, thirst or drunkenness changed by value (held to 0 to 48), and what they feel of it."""
    if ch.is_npc() or ch.race is Race.ANDROID:
        return
    if ch.condition(condition) < 0:
        return
    if opt_le(ch.in_room, room_vnum(1)):
        return
    if has_flag(ch, PlayerFlag.WRITING):
        return

    intoxicated = ch.condition(Condition.DRUNK) > 0
    now = ch.condition(condition)
    if now >= 0:
        if value > 0:
            ch.set_condition(condition, 48 if now + value > 48 else now + value)
        else:
            ch.set_condition(condition, 0 if now + value < 0 else now + value)

    now = ch.condition(condition)
    if condition == Condition.HUNGER:
        said = next((says for first, says in _HUNGRY.items() if first <= now <= first + 2), None)
        if said is not None:
            ch.send(said)
    elif condition == Condition.THIRST:
        said = next((says for first, says in _THIRSTY.items() if first <= now <= first + 2), None)
        if said is not None:
            ch.send(said)
    elif condition == Condition.DRUNK and intoxicated and ch.condition(Condition.DRUNK) <= 0:
        ch.send("You are now sober.\r\n")


def gain_level(ch: Character, whichclass: Sensei | None) -> None:
    """ch a level up, if their experience is enough (in their own sensei's line, for None)."""
    g = ch.world
    if whichclass is None:
        whichclass = ch.sensei
    if ch.total_level() < 100 and ch.exp >= level_exp(ch, ch.total_level() + 1):
        ch.level = ch.level + 1
        advance_level(ch, whichclass)
        mudlog(
            g,
            LogLevel.BRIEF,
            max(AdminLevel.IMMORTAL, ch.invis_level),
            True,
            "{} advanced level to level {:d}.",
            ch.display_name(),
            ch.total_level(),
        )
        ch.send("You rise a level!\r\n")
        ch.exp = ch.exp - level_exp(ch, ch.total_level())
        write_aliases(ch)
        save_player(ch)


def gain_exp_regardless(ch: Character, gain: int) -> None:
    """Experience gained (or lost) past any cap: a player rising as many levels as it makes."""
    g = ch.world
    is_altered = False
    num_levels = 0

    gain = int(gain * float(g.config_info.play.exp_multiplier))
    ch.exp = ch.exp + gain
    if ch.exp < 0:
        ch.exp = 0

    if not ch.is_npc():
        while ch.total_level() < g.config_info.play.level_cap - 1 and ch.exp >= level_exp(ch, ch.total_level() + 1):
            ch.level = ch.level + 1
            num_levels += 1
            advance_level(ch, ch.sensei)
            is_altered = True

        if is_altered:
            mudlog(
                g,
                LogLevel.BRIEF,
                max(AdminLevel.IMMORTAL, ch.invis_level),
                True,
                "{} advanced {:d} level{} to level {:d}.",
                ch.display_name(),
                num_levels,
                "" if num_levels == 1 else "s",
                ch.total_level(),
            )
            if num_levels == 1:
                ch.send("You rise a level!\r\n")
            else:
                ch.send("You rise {:d} levels!\r\n", num_levels)


# ---- point_update(): the game hour's regeneration and timers (a third of an hour, in fact) ----

_SICK_FAIL = 2  # the extra odds against recovering from sickness


def _plus(gain: int, x: float) -> int:
    """gain += x, with x a float: the sum truncated back to an int."""
    return int(gain + x)


def _times(gain: int, x: float) -> int:
    """gain = gain * x, with x a double."""
    return int(gain * x)


def _barrier_shed(ch: Character) -> None:
    g = ch.world
    if not has_flag(ch, AffFlag.SANCTUARY):
        return
    if ch.skill(Skill.AQUA_BARRIER) > 0:
        return
    chance = axion_dice(g, 0)
    barrier = ch.skill(Skill.BARRIER)
    concentrate = ch.skill(Skill.CONCENTRATION)
    rate = next((r for least, r in _BARRIER_RATES if barrier >= least), 0.3)
    loss = int(ch.barrier * rate)
    recharge = 0
    if concentrate >= chance:
        recharge = _times(loss, 0.5)
    ch.barrier = ch.barrier - loss
    if ch.barrier <= 0:
        ch.barrier = 0
        act("@cYour barrier disappears.@n", True, ch, None, None, act_target(act_to.actor))
        act("@c$n@c's barrier disappears.@n", True, ch, None, None, act_target(act_to.room))
    else:
        act("@cYour barrier loses some energy.@n", True, ch, None, None, act_target(act_to.actor))
        ch.send("@D[@C{}@D]@n\r\n", add_commas(loss))
        act(
            "@c$n@c's barrier sends some sparks into the air as it seems to get a bit weaker.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
    if recharge > 0 and ch.current_ki() < ch.maximum_ki():
        ch.gain_ki(recharge, True)
        ch.send("@CYou reabsorb some of the energy lost into your body!@n\r\n")


# The barrier's loss each update, by the barrier skill: (at least, rate), 0.3 below 20
_BARRIER_RATES = (
    (100, 0.01),
    (95, 0.02),
    (90, 0.04),
    (80, 0.08),
    (70, 0.10),
    (60, 0.15),
    (50, 0.20),
    (40, 0.25),
    (30, 0.27),
    (20, 0.29),
)


def _healthy_check(ch: Character) -> None:
    """If they have the Healthy trait then they have a chance to lose each of these"""
    g = ch.world
    if not ch.has_bonus(BonusTrait.HEALTHY) or ch.position != Position.SLEEPING:
        return
    roll = rand_number(g, 1, 100)
    lucky = roll >= 70
    change = False
    if has_flag(ch, AffFlag.SHOCKED) and lucky:
        set_flag(ch, AffFlag.SHOCKED, False)
        change = True
    if has_flag(ch, AffFlag.MBREAK) and lucky:
        set_flag(ch, AffFlag.MBREAK, False)
        change = True
    if ch.has_affect_setting(AffFlag.WITHER) and lucky:
        ch.remove_affects_setting(AffFlag.WITHER)
        save_player(ch)
        change = True
    if has_flag(ch, AffFlag.CURSE) and lucky:
        set_flag(ch, AffFlag.CURSE, False)
        change = True
    if has_flag(ch, AffFlag.POISON) and lucky:
        ch.remove_empty_affects_setting(AffFlag.POISON)
        change = True
    if has_flag(ch, AffFlag.PARALYZE) and lucky:
        ch.remove_empty_affects_setting(AffFlag.PARALYZE)
        change = True
    if has_flag(ch, AffFlag.PARA) and lucky:
        ch.remove_empty_affects_setting(AffFlag.PARA)
        change = True
    if has_flag(ch, AffFlag.BLIND) and lucky:
        ch.remove_empty_affects_setting(AffFlag.BLIND)
        change = True
    if ch.has_affect_setting(AffFlag.HYDROZAP) and lucky:
        ch.remove_affects_setting(AffFlag.HYDROZAP)
        save_player(ch)
        change = True
    if has_flag(ch, AffFlag.KNOCKED) and lucky:
        set_flag(ch, AffFlag.KNOCKED, False)
        ch.position = Position.SITTING
        change = True
    if change:
        ch.send("@CYou feel your body recover from all its ailments!@n\r\n")


_STARDUST = frozenset(
    range(1110, 1120)
)  # the armour, cloak, hood, belt, pants, gauntlets, boots, bracer, talisman, signet


def _wearing_stardust(ch: Character) -> bool:
    """The full set of stardust armour worn: every one of its ten pieces. (The C++ asked for 26 worn, with 22 places
    to wear anything, so it never happened: L4.)"""
    return {raw_or_none(obj_get_vnum(obj)) for obj in ch.equipment} >= _STARDUST


def _in_regen_room(ch: Character) -> bool:
    """A regen room, or a badly damaged one for a Destroyer."""
    g = ch.world
    where = ch.in_room
    return has_flag(g.room(where), RoomFlag.REGEN) or (
        ch.has_bonus(BonusTrait.DESTROYER) and room_get_dmg(g, where) >= 75
    )


def _sits_on(ch: Character, vnum: int) -> bool:
    chair = ch.sits
    return chair is not None and obj_get_vnum(chair) == obj_vnum(vnum)


def _standing_hoshijin_bonus(ch: Character) -> bool:
    """Only a Hoshijin in a star phase gains more standing; everyone else, a quarter."""
    return ch.race is Race.HOSHIJIN and ch.starphase > 0


def _weather_and_place(ch: Character, gain: int, arlian_mult: int) -> int:
    """A female Arlian outdoors gains more."""
    if ch.race is Race.ARLIAN and ch.is_female() and ch.is_outside():
        gain *= arlian_mult
    return gain


def _kanassan_hoshijin_tank(ch: Character, gain: int) -> int:
    """Kanassans in rain and underwater, Hoshijin in a star phase, and the healing tank gain more."""
    g = ch.world
    if ch.race is Race.KANASSAN and g.weather_info.sky == Sky.RAINING and ch.is_outside():
        gain = _plus(gain, gain * 0.1)
    if ch.race is Race.KANASSAN and room_sunken(g, ch.in_room):
        gain *= 16
    if ch.race is Race.HOSHIJIN and ch.starphase > 0:
        gain *= 2
    if has_flag(ch, PlayerFlag.HEALT) and ch.sits is not None:
        gain *= 20
    return gain


# ---- the regeneration of each vital: a base rate, the position, and the vital's own modifiers ----

type _Op = Callable[[int], int]
type _Test = Callable[[Character], bool]


@dataclass(frozen=True, slots=True)
class _Rates:
    """A share of the vital's maximum gained: 1/divisor, by race, or 1/others."""

    by_race: dict[Race, int]
    others: int

    def of(self, ch: Character, maximum: int) -> int:
        return maximum // self.by_race.get(ch.race, self.others)


@dataclass(frozen=True, slots=True)
class _Regen:
    """How a player regenerates a vital: the rates in a regeneration room (or a wrecked one, for a Destroyer) and
    elsewhere (a bedroom adding a quarter, and then, for ki, an Arlian's own rate), and by position, the first rule
    whose test passes changing the gain."""

    regen_room: _Rates
    elsewhere: _Rates
    positions: dict[Position, tuple[tuple[_Test, _Op], ...]]
    after_bedroom: dict[Race, int] = field(default_factory=lambda: {})

    def gain(self, ch: Character, maximum: int) -> int:
        if ch.is_npc():
            return maximum // 70  # Neat and fast
        g = ch.world
        if _in_regen_room(ch):
            gain = self.regen_room.of(ch, maximum)
        else:
            gain = self.elsewhere.of(ch, maximum)
            if has_flag(g.room(ch.in_room), RoomFlag.BEDROOM):
                gain = _plus(gain, gain * 0.25)
            if ch.race in self.after_bedroom:
                gain = maximum // self.after_bedroom[ch.race]
        for test, op in self.positions.get(ch.position, ()):
            if test(ch):
                return op(gain)
        return gain


def _always(ch: Character) -> bool:
    return True


def _no_seat(ch: Character) -> bool:
    return ch.sits is None


def _on(vnum: int, arlians_too: bool = True) -> _Test:
    """Sitting on this bed (and not an Arlian, unless arlians_too)."""
    return lambda ch: _sits_on(ch, vnum) and (arlians_too or ch.race is not Race.ARLIAN)


def _is_arlian(ch: Character) -> bool:
    return ch.race is Race.ARLIAN


def _absorbing_android(ch: Character) -> bool:
    return ch.race is Race.ANDROID and has_flag(ch, PlayerFlag.ABSORB)


def _then_plus(times: int, x: float) -> _Op:
    """gain * times, and then x of that again (truncated)."""
    return lambda gain: _plus(gain * times, gain * times * x)


def _quarter(gain: int) -> int:
    return gain // 4


def _and_a_half(gain: int) -> int:
    return gain + gain // 2


def _and_a_quarter(gain: int) -> int:
    return gain + gain // 4


_FIGHTING: tuple[tuple[_Test, _Op], ...] = ((_always, _quarter),)

# An Arlian's rates are its own (help ARLIANS: slow PL and ki, fast stamina): the C++ wrote over most of them with
# everyone else's (L14).
_KI = _Regen(
    regen_room=_Rates({Race.KONATSU: 12, Race.MUTANT: 11, Race.ARLIAN: 30}, 10),
    elsewhere=_Rates({Race.KONATSU: 15, Race.MUTANT: 13}, 12),
    after_bedroom={Race.ARLIAN: 40},
    positions={
        Position.STANDING: ((_standing_hoshijin_bonus, _and_a_half), (_always, _quarter)),
        Position.FIGHTING: _FIGHTING,
        Position.SLEEPING: (
            (_no_seat, lambda gain: gain * 2),
            (_on(19090), _then_plus(3, 0.1)),
            (_on(19092), _then_plus(3, 0.3)),
            (_always, lambda gain: gain * 3),
        ),
        Position.RESTING: (
            (_no_seat, _and_a_half),
            (_on(19090, False), _then_plus(2, 0.1)),
            (_on(19092, False), _then_plus(2, 0.3)),
            (_always, lambda gain: gain * 2),
        ),
        Position.SITTING: (
            (_no_seat, _and_a_quarter),
            (_on(19090), lambda gain: _plus(gain, gain * 0.6)),
            (_on(19092), lambda gain: _plus(gain, gain * 0.8)),
            (_always, lambda gain: _plus(gain, gain * 0.5)),
        ),
    },
)
_HEALTH = _Regen(
    regen_room=_Rates({Race.HUMAN: 20, Race.NAMEK: 2, Race.MUTANT: 11, Race.ARLIAN: 30}, 10),
    elsewhere=_Rates({Race.HUMAN: 30, Race.NAMEK: 4, Race.MUTANT: 16, Race.ARLIAN: 40}, 15),
    positions={
        Position.STANDING: (
            (lambda ch: not _standing_hoshijin_bonus(ch), _quarter),
            (_absorbing_android, lambda gain: gain // 3),
            (_always, _and_a_half),
        ),
        Position.FIGHTING: _FIGHTING,
        Position.SLEEPING: (
            (_is_arlian, lambda gain: gain * 3),
            (_no_seat, lambda gain: gain * 2),
            (_on(19090), _then_plus(3, 0.1)),
            (_always, lambda gain: gain * 3),
        ),
        Position.RESTING: (
            (_no_seat, _and_a_half),
            (_absorbing_android, lambda gain: _times(gain, 1.5)),
            (_on(19090, False), lambda gain: _plus(gain, gain * 1.1)),
            (_always, lambda gain: gain * 2),
        ),
        Position.SITTING: (
            (_no_seat, _and_a_quarter),
            (_absorbing_android, lambda gain: _times(gain, 0.5)),
            (_on(19090, False), lambda gain: _plus(gain, gain * 0.6)),
            (_always, lambda gain: _plus(gain, gain * 0.5)),
        ),
    },
)
_STAMINA = _Regen(
    regen_room=_Rates({Race.MUTANT: 7, Race.ARLIAN: 4}, 6),
    elsewhere=_Rates({Race.MUTANT: 9}, 8),
    positions={
        Position.STANDING: ((_standing_hoshijin_bonus, _and_a_half), (_always, _quarter)),
        Position.FIGHTING: _FIGHTING,
        Position.SLEEPING: (
            (_no_seat, lambda gain: gain * 2),
            (_on(19090, False), _then_plus(3, 0.1)),
            (_on(19091, False), _then_plus(3, 0.3)),
            (_always, lambda gain: gain * 3),
        ),
        Position.RESTING: (
            (_no_seat, _and_a_half),
            (_on(19090, False), lambda gain: _plus(gain, gain * 1.1)),
            (_on(19091, False), lambda gain: _plus(gain, gain * 1.3)),
            (_always, lambda gain: gain + gain),
        ),
        Position.SITTING: (
            (_no_seat, _and_a_quarter),
            (_on(19090, False), lambda gain: _plus(gain, gain * 0.6)),
            (_on(19091, False), lambda gain: _plus(gain, gain * 0.8)),
            (_always, _and_a_half),
        ),
    },
)

# Concentration's share added to ki regained: (least skill, 1/share)
_CONCENTRATION = ((100, 2), (75, 4), (50, 6), (25, 8), (1, 10))


def _mana_gain(ch: Character) -> int:
    """Ki regained in a game hour (a third of one, in fact): the base and position, then a cooked meal's room,
    the weather and the place, special pose and hydrozap wearing off, concentration, blessings and curses, digestion,
    a hint, poison, and the cooked meal's room again."""
    g = ch.world
    gain = _KI.gain(ch, ch.maximum_ki())
    if ch.in_room is not None and cook_element(g, ch.in_room) == 1:
        gain = _plus(gain, gain * 0.2)
    gain = _weather_and_place(ch, gain, 4)
    gain = _kanassan_hoshijin_tank(ch, gain)
    if ch.has_affect_setting(AffFlag.SPECIAL_POSE) and axion_dice(g, 0) > ch.skill(Skill.SPECIAL_POSE):
        ch.remove_affects_setting(AffFlag.SPECIAL_POSE)
        ch.send("You feel slightly less confident now.\r\n")
        save_player(ch)
    if ch.has_affect_setting(AffFlag.HYDROZAP) and rand_number(g, 1, 4) >= 4:
        ch.remove_affects_setting(AffFlag.HYDROZAP)
        save_player(ch)
    concentration = ch.skill(Skill.CONCENTRATION)
    share = next((n for least, n in _CONCENTRATION if concentration >= least), None)
    if share is not None:
        gain += gain // share
    if has_flag(ch, AffFlag.BLESS):
        gain *= 2
    if has_flag(ch, AffFlag.CURSE):
        gain = gain // 5
    if ch.foodr > 0 and rand_number(g, 1, 2) == 2:
        ch.foodr = ch.foodr - 1
    if not ch.is_npc() and has_flag(ch, PrefFlag.HINTS) and rand_number(g, 1, 5) == 5:
        hint_system(ch, 0)
    if has_flag(ch, AffFlag.POISON):
        gain = gain // 4
    if cook_element(g, ch.in_room) == 1:
        gain *= 2
    return gain


def _hit_gain(ch: Character) -> int:
    """Health (PL) regained in a game hour: the base and position, the healthy trait's recovery, the weather and the
    place, blessings and curses, a halfbreed's fury fading, poison, a cooked meal's room, absorbing, and
    regeneration."""
    g = ch.world
    gain = _HEALTH.gain(ch, ch.effective_maximum_power_level())
    _healthy_check(ch)
    gain = _weather_and_place(ch, gain, 4)
    gain = _kanassan_hoshijin_tank(ch, gain)
    if has_flag(ch, AffFlag.BLESS):
        gain *= 2
    if has_flag(ch, AffFlag.CURSE):
        gain = gain // 5
    # Fury Mode Loss for halfbreeds
    if has_flag(ch, PlayerFlag.FURY):
        ch.send("Your fury subsides for now. Next time try to take advantage of it before you calm down.\r\n")
        set_flag(ch, PlayerFlag.FURY, False)
    if has_flag(ch, AffFlag.POISON):
        gain = gain // 4
    if cook_element(g, ch.in_room) == 1:
        gain *= 2
    if not ch.is_npc() and has_flag(ch, PlayerFlag.ABSORB):
        gain = gain // 8
    if ch.regen > 0:
        gain = _plus(gain, (gain * 0.01) * ch.regen)
    return gain


def _move_gain(ch: Character) -> int:
    """Stamina regained in a game hour: the base and position, the weather and the place (a Namek halved), blessings and
    curses, poison, gravity wearing them out, an aura of regeneration (all of it), a cooked meal's room, and
    regeneration."""
    g = ch.world
    gain = _STAMINA.gain(ch, ch.maximum_stamina())
    gain = _weather_and_place(ch, gain, 2)
    if ch.race is Race.NAMEK:
        gain = _times(gain, 0.5)
    gain = _kanassan_hoshijin_tank(ch, gain)
    if has_flag(ch, AffFlag.BLESS):
        gain *= 2
    if has_flag(ch, AffFlag.CURSE):
        gain = gain // 5
    if has_flag(ch, AffFlag.POISON):
        gain = gain // 4
    if not ch.gravity_cost(0):
        ch.send("This gravity is wearing you out!\r\n")
        gain = gain // 4
    if has_flag(g.room(ch.in_room), RoomFlag.AURA):
        gain = ch.maximum_stamina() - ch.current_stamina()
    if cook_element(g, ch.in_room) == 1:
        gain *= 2
    if ch.regen > 0:
        gain = _plus(gain, (gain * 0.01) * ch.regen)
    return gain


def _grow_tail(ch: Character) -> None:
    ch.tail_growth = ch.tail_growth + 1


def _tail_grown(ch: Character) -> None:
    if ch.tail_growth >= 10:
        ch.send("@wYour tail grows back.@n\r\n")
        act("$n@w's tail grows back.@n", True, ch, None, None, act_target(act_to.room))
        ch.gain_tail(True)
        ch.tail_growth = 0


def _lose_int_wis(ch: Character) -> None:
    ch.real_abils.intel = ch.real_abils.intel - 1
    ch.real_abils.wis = ch.real_abils.wis - 1
    ch.send("@RDue to the stress you've lost 1 Intelligence and Wisdom!@n\r\n")
    if ch.real_abils.wis < 4:
        ch.real_abils.wis = 4
    if ch.real_abils.intel < 4:
        ch.real_abils.intel = 4


def _late_sleeper_wakes(ch: Character) -> None:
    """A late sleeper wakes, now and then, once fully rested."""
    if (
        ch.has_bonus(BonusTrait.LATE)
        and ch.position == Position.SLEEPING
        and rand_number(ch.world, 1, 3) == 3
        and ch.current_power_level() >= ch.effective_maximum_power_level()
        and ch.current_stamina() >= ch.maximum_stamina()
        and ch.current_ki() >= ch.maximum_ki()
    ):
        ch.send("You FINALLY wake up.\r\n")
        act("$n wakes up.", True, ch, None, None, act_target(act_to.room))
        ch.position = Position.SITTING


def _knockout_ends(ch: Character) -> None:
    if has_flag(ch, AffFlag.KNOCKED) and ch.fighting is None:
        ch.cure_knockout(True)


def _readiness_lapses(ch: Character) -> None:
    """Out of a fight, a fireshield and a readied zanzoken lapse, by chance; silk ensnaring someone gives way."""
    g = ch.world
    if has_flag(ch, AffFlag.FIRESHIELD) and ch.fighting is None and rand_number(g, 1, 101) > ch.skill(Skill.FIRESHIELD):
        ch.send("Your fireshield disappears.\r\n")
        set_flag(ch, AffFlag.FIRESHIELD, False)
    if has_flag(ch, AffFlag.ZANZOKEN) and ch.fighting is None and rand_number(g, 1, 3) == 2:
        ch.send("You lose concentration and no longer are ready to zanzoken.\r\n")
        set_flag(ch, AffFlag.ZANZOKEN, False)
    if has_flag(ch, AffFlag.ENSNARED) and rand_number(g, 1, 3) == 2:
        ch.send("The silk ensnaring your arms disolves enough for you to break it!\r\n")
        set_flag(ch, AffFlag.ENSNARED, False)


def _saiyan_blood(ch: Character) -> bool:
    return ch.race is Race.SAIYAN or ch.race is Race.HALFBREED


def _super_saiyan_mastered(ch: Character) -> None:
    """300 updates in the first Super Saiyan form master it: Full Power."""
    if _saiyan_blood(ch) and has_flag(ch, PlayerFlag.TRANS1) and not has_flag(ch, PlayerFlag.FPSSJ):
        ch.absorbs = ch.absorbs + 1
        if ch.absorbs >= 300:
            ch.send(
                "You have mastered the base Super Saiyan transformation and achieved Full Power Super "
                "Saiyan! Super Saiyan First can now be maintained effortlessly.\r\n"
            )
            set_flag(ch, PlayerFlag.FPSSJ, True)
            ch.absorbs = 0


def _tails_regrow(ch: Character) -> None:
    """A tail lost grows back: saiyan blood's (a halfbreed preferring humans only by chance), an Icer's or a Bio's."""
    g = ch.world
    if (
        not ch.is_npc()
        and not has_flag(ch, PlayerFlag.STAIL)
        and not has_flag(ch, PlayerFlag.NOGROW)
        and _saiyan_blood(ch)
    ):
        if (
            (ch.racial_preference() == 1 and rand_number(g, 1, 50) >= 40)
            or ch.racial_preference() != 1
            or ch.race is Race.SAIYAN
        ):
            _grow_tail(ch)
        _tail_grown(ch)
    if not ch.is_npc() and not has_flag(ch, PlayerFlag.TAIL) and (ch.race is Race.ICER or ch.race is Race.BIO):
        _grow_tail(ch)
        _tail_grown(ch)


def _mind_recovers(ch: Character) -> None:
    """A mind break and a shock wear off by chance; the break may cost wits (1 in 2, or 1 in 20 for a telepath; the
    C++ asked for no telepathy in both: L15), and the shock teaches a telepath."""
    g = ch.world
    if has_flag(ch, AffFlag.MBREAK) and rand_number(g, 1, 3 + _SICK_FAIL) == 2:
        ch.send("@wYour mind is no longer in turmoil, you can charge ki again.@n\r\n")
        set_flag(ch, AffFlag.MBREAK, False)
        if (ch.skill(Skill.TELEPATHY) <= 0 and rand_number(g, 1, 2) == 2) or (
            ch.skill(Skill.TELEPATHY) > 0 and rand_number(g, 1, 20) == 1
        ):
            _lose_int_wis(ch)
    if has_flag(ch, AffFlag.SHOCKED) and rand_number(g, 1, 4) == 4:
        ch.send("@wYour mind is no longer shocked.@n\r\n")
        if ch.skill(Skill.TELEPATHY) > 0:
            skill = ch.skill(Skill.TELEPATHY)
            ch.improve_skill(Skill.TELEPATHY, 0)
            while rand_number(g, 1, 8) != 5:
                ch.improve_skill(Skill.TELEPATHY, 0)
            if skill < ch.skill(Skill.TELEPATHY):
                ch.send("Your mental damage and recovery has taught you things about your own mind.\r\n")
        set_flag(ch, AffFlag.SHOCKED, False)


def _thawed(ch: Character) -> None:
    if has_flag(ch, AffFlag.FROZEN) and rand_number(ch.world, 1, 2) == 2:
        ch.send("@wYou realize you have thawed enough and break out of the ice holding you prisoner!\r\n")
        act("$n@W breaks out of the ice holding $m prisoner!", True, ch, None, None, act_target(act_to.room))
        set_flag(ch, AffFlag.FROZEN, False)


def _withering_beaten(ch: Character) -> None:
    if ch.has_affect_setting(AffFlag.WITHER) and rand_number(ch.world, 1, 6 + _SICK_FAIL) == 2:
        ch.send("@wYour body returns to normal and you beat the withering that plagued you.\r\n")
        act("$n@W's looks more fit now.", True, ch, None, None, act_target(act_to.room))
        ch.remove_affects_setting(AffFlag.WITHER)
        save_player(ch)


def _stardust_blessing(ch: Character) -> None:
    if _wearing_stardust(ch):
        set_flag(ch, AffFlag.ZANZOKEN, True)
        ch.send("The stardust armor blesses you with a free zanzoken when you next need it.\r\n")


# What wears off or takes hold in an update, in order (the order is the rolls' too)
_FLAG_UPDATES: tuple[Callable[[Character], None], ...] = (
    _late_sleeper_wakes,
    _knockout_ends,
    _barrier_shed,
    _readiness_lapses,
    _super_saiyan_mastered,
    _tails_regrow,
    _mind_recovers,
    _thawed,
    _withering_beaten,
    _stardust_blessing,
)


def _update_flags(ch: Character) -> None:
    for update in _FLAG_UPDATES:
        update(ch)


# Senseis' rooms, for those idled out in the newbie area past level 1
_SENSEI_ROOMS: tuple[tuple[Callable[[Character], bool], int], ...] = (
    (Sensei.ROSHI.matches, 1130),
    (Sensei.KABITO.matches, 12098),
    (Sensei.NAIL.matches, 11683),
    (Sensei.BARDOCK.matches, 2268),
    (Sensei.KRANE.matches, 13009),
    (Sensei.TAPION.matches, 8231),
    (Sensei.PICCOLO.matches, 1659),
    (Sensei.ANDSIX.matches, 1713),
    (Sensei.DABURA.matches, 6486),
    (Sensei.FRIEZA.matches, 4282),
    (Sensei.GINYU.matches, 4289),
)


def _void_load_room(ch: Character) -> None:
    """Where an idler pulled into the void comes back to."""
    g = ch.world
    here = nn(ch.in_room)
    if here in (room_vnum(0), room_vnum(1)):
        ch.load_room = ch.load_room
    if not has_flag(g.room(here), RoomFlag.PAST) and (here < room_vnum(19800) or here > room_vnum(19899)):
        ch.load_room = here
    if has_flag(g.room(here), RoomFlag.PAST):
        ch.load_room = room_vnum(1561)
    if room_vnum(2002) <= here <= room_vnum(2011):
        ch.load_room = room_vnum(1960)
    if here == room_vnum(2069):
        ch.load_room = room_vnum(2017)
    if here == room_vnum(2070):
        ch.load_room = room_vnum(2046)
    if room_vnum(101) <= here <= room_vnum(139):
        if ch.total_level() == 1:
            ch.load_room = room_vnum(100)
            ch.exp = 0
        else:
            for is_sensei, room in _SENSEI_ROOMS:
                if is_sensei(ch):
                    ch.load_room = room_vnum(room)


def _check_idling(ch: Character) -> None:
    g = ch.world
    if dball_count(ch):
        return
    ch.timer = ch.timer + 1
    if ch.timer <= g.config_info.play.idle_void:
        return
    if ch.was_in_room is None and ch.in_room is not None:
        ch.was_in_room = ch.in_room
        fighting = ch.fighting
        if fighting is not None:
            stop_fighting(fighting)
            stop_fighting(ch)
        _void_load_room(ch)
        act("$n disappears into the void.", True, ch, None, None, act_target(act_to.room))
        ch.send("You have been idle, and are pulled into a void.\r\n")
        save_player(ch)
        ch.leave()
        char_to_room(ch, room_vnum(1))
    elif ch.timer > g.config_info.play.idle_rent_time:
        if ch.in_room is not None:
            ch.leave()
            char_to_room(ch, room_vnum(3))
        d = ch.desc
        if d is not None:
            ch.send("You are idle and are extracted safely from the game.\r\n")
            d.state = ConnectionState.DISCONNECT
            # For the 'if (d->character)' test in close(). -gg 3/1/98 (Happy anniversary.)
            d.character = None
            ch.desc = None
        rent_out(ch, 0)
        mudlog(g, LogLevel.COMPLETE, AdminLevel.GOD, True, "{} force-rented and extracted (idle).", ch.display_name())
        ch.extract()


def _heal_limb(ch: Character) -> None:
    """A player's limbs mend as they rest (a bandage helps): a broken one (under 50) mends past it, the rest towards
    100. A destroyed one (0) mends too, so resting grows a lost limb back (L18, kept: it's how players get limbs back).
    (The C++ showed the right arm's condition for each broken limb, and said the left leg "as fully recovered": L5.)"""
    g = ch.world
    healrate = 0
    recovered = False
    if has_flag(ch, PlayerFlag.BANDAGED):
        healrate += 10
    pos = ch.position
    if pos == Position.SITTING:
        healrate += 1
    elif pos == Position.RESTING:
        healrate += 3
    elif pos == Position.SLEEPING:
        healrate += 5

    if healrate > 0:
        for i in Limb:
            name = i.label
            cond = ch.limb(i)
            if 0 < cond < 50:
                if cond + healrate >= 50:
                    act(
                        f"You realize your {name} is no longer broken.",
                        True,
                        ch,
                        None,
                        None,
                        act_target(act_to.actor),
                    )
                    act(
                        f"$n starts moving $s {name} gingerly for a moment.",
                        True,
                        ch,
                        None,
                        None,
                        act_target(act_to.room),
                    )
                    ch.set_limb(i, cond + healrate)
                    recovered = True
                else:
                    ch.set_limb(i, cond + healrate)
                    ch.send("Your {} feels a little better @D[@G{:d}{}@D/@g100{}@D]@n.\r\n", name, ch.limb(i), "%", "%")
            elif cond + healrate < 100:
                ch.set_limb(i, cond + healrate)
                ch.send("Your {} feels a little better @D[@G{:d}{}@D/@g100{}@D]@n.\r\n", name, ch.limb(i), "%", "%")
            elif cond < 100 and cond + healrate >= 100:
                ch.set_limb(i, 100)
                ch.send("Your {} has fully recovered.\r\n", name)

        if not has_flag(ch, PlayerFlag.BANDAGED) and recovered and axion_dice(g, -10) > ch.aff_abils.con:
            ch.real_abils.str = ch.real_abils.str - 1
            ch.real_abils.dex = ch.real_abils.dex - 1
            ch.real_abils.cha = ch.real_abils.cha - 1
            ch.send("@RYou lose 1 Strength, Agility, and Speed!\r\n")
            if ch.real_abils.str < 4:
                ch.real_abils.str = 4
            if ch.real_abils.con < 4:
                ch.real_abils.con = 4
            if ch.real_abils.dex < 4:
                ch.real_abils.dex = 4
            if ch.real_abils.cha < 4:
                ch.real_abils.cha = 4
            save_player(ch)

    if has_flag(ch, PlayerFlag.BANDAGED) and recovered:
        set_flag(ch, PlayerFlag.BANDAGED, False)
        ch.send("You remove your bandages.\r\n")


def _has_timer_trigger(obj: Object) -> bool:
    sc = obj.script
    return sc is not None and bool(sc.types & ObjTrig.TIMER.word(0))


def _update_object(obj: Object, use: int) -> None:
    """(handler.cpp) Runs down the timers of obj and what it contains"""
    g = obj.world
    # dont update objects with a timer trigger
    if not _has_timer_trigger(obj) and obj.timer > 0:
        obj.timer = obj.timer - use
    _update_objects(g, obj.contains, use)


def _update_objects(g: GameWorld, contents: id_list, use: int) -> None:
    for id_ in contents.ids():
        obj = g.objects.find(id_)
        if obj is not None:
            _update_object(obj, use)


def _update_char_objects(ch: Character) -> None:
    """(handler.cpp) Lights burning down, and the timers of everything ch wears and carries."""
    g = ch.world
    for i in WearSlot:
        eq = ch.equipment[i]
        if eq is None:
            continue
        if eq.type_flag == ItemType.LIGHT and eq.value[VAL_LIGHT_HOURS] > 0 and eq.value[VAL_LIGHT_TIME] <= 0:
            eq.value[VAL_LIGHT_HOURS] = eq.value[VAL_LIGHT_HOURS] - 1
            j = eq.value[VAL_LIGHT_HOURS]
            eq.value[VAL_LIGHT_TIME] = 3
            if j == 1:
                ch.send("Your light begins to flicker and fade.\r\n")
                act("$n's light begins to flicker and fade.", False, ch, None, None, act_target(act_to.room))
            elif j == 0:
                ch.send("Your light sputters out and dies.\r\n")
                act("$n's light sputters out and dies.", False, ch, None, None, act_target(act_to.room))
                room_set_light(g, ch.in_room, room_get_light(g, ch.in_room) - 1)
        elif eq.type_flag == ItemType.LIGHT and eq.value[VAL_LIGHT_HOURS] > 0:
            eq.value[VAL_LIGHT_TIME] = eq.value[VAL_LIGHT_TIME] - 1
        _update_object(eq, 2)
    if ch.carrying:
        _update_objects(g, ch.carrying, 1)


def _relax(i: Character) -> None:
    """A player relaxes in a house, and unrelaxes elsewhere."""
    g = i.world
    if has_flag(g.room(i.in_room), RoomFlag.HOUSE):
        i.relax_count = i.relax_count + 1
    elif i.relax_count >= 464:
        i.relax_count = i.relax_count - 4
    elif i.relax_count >= 232:
        i.relax_count = i.relax_count - 3
    elif i.relax_count > 0 and rand_number(g, 1, 3) == 3:
        i.relax_count = i.relax_count - 2
    else:
        i.relax_count = i.relax_count - 1
    if i.relax_count < 0:
        i.relax_count = 0


def _aura_light(i: Character) -> None:
    g = i.world
    if (i.current_ki()) > (_mana_gain(i) + i.percent_of_maximum_ki(0.05)):
        i.send("You send more energy into your aura to keep the light active.\r\n")
        i.lose_ki(_mana_gain(i) + i.percent_of_maximum_ki(0.05), 0)
    else:
        i.send("You don't have enough energy to keep the aura active.\r\n")
        act("$n's aura slowly stops shining and fades.\r\n", True, i, None, None, act_target(act_to.room))
        set_flag(i, PlayerFlag.AURALIGHT, False)
        room_set_light(g, i.in_room, room_get_light(g, i.in_room) - 1)


def _sleep_and_kaioken(i: Character) -> None:
    g = i.world
    x = i.kaioken * 5 + 5
    if i.sleeptime > 0 and i.position != Position.SLEEPING:
        i.sleeptime = i.sleeptime - 1
    if i.sleeptime < 8 and i.position == Position.SLEEPING:
        i.sleeptime = i.sleeptime + rand_number(g, 2, 4)
        if i.sleeptime > 8:
            i.sleeptime = 8
    if i.kaioken > 0:
        i.improve_skill(Skill.KAIOKEN, -1)
        if i.skill(Skill.KAIOKEN) < rand_number(g, 1, x) or i.current_stamina() <= i.maximum_stamina() // 10:
            i.remove_kaioken(2)


def _swim(i: Character) -> None:
    """Treading deep water, by stamina against what's carried, or drowning."""
    weight = i.carried_weight()
    if i.current_stamina() >= weight:
        act("@bYou swim in place.@n", True, i, None, None, act_target(act_to.actor))
        act("@C$n@b swims in place.@n", True, i, None, None, act_target(act_to.room))
        i.lose_stamina(weight, 0)
        return
    i.lose_stamina(weight, 0)
    act("@RYou are drowning!@n", True, i, None, None, act_target(act_to.actor))
    act(
        "@C$n@b gulps water as $e struggles to stay above the water line.@n",
        True,
        i,
        None,
        None,
        act_target(act_to.room),
    )
    if i.current_power_level() - i.effective_maximum_power_level() // 3 <= 0:
        act("@rYou drown!@n", True, i, None, None, act_target(act_to.actor))
        act("@R$n@r drowns!@n", True, i, None, None, act_target(act_to.room))
        die(i, None)
    else:
        i.lose_health(i.effective_maximum_power_level() // 3, 0)


def _breathe(i: Character, space: bool) -> None:
    """No air, underwater or in space: ki holds an atmosphere, or the breath is held, or they drown."""
    if space:
        ki_holds = float(i.current_ki() - _mana_gain(i)) > i.maximum_ki() * 0.005
    else:
        ki_holds = i.current_ki() - _mana_gain(i) > i.maximum_ki() // 200
    if ki_holds:
        i.send("Your ki holds an atmosphere around you.\r\n")
        i.lose_ki(_mana_gain(i) + i.percent_of_maximum_ki(0.005), 0)
    elif float(i.current_power_level() - _hit_gain(i)) > i.effective_maximum_power_level() * 0.05:
        i.send("You struggle trying to hold your breath!\r\n")
        i.lose_health(_hit_gain(i) + i.percent_of_maximum_health(0.05), 0)
    elif i.current_power_level() <= i.effective_maximum_power_level() // 20:
        i.send("You have drowned!\r\n")
        if space:
            i.lose_health_percent(1, 1)
        act("@W$n@W drowns right in front of you.@n", False, i, None, None, act_target(act_to.room))
        die(i, None)


def _lava_burns(i: Character) -> None:
    g = i.world
    act("@rYour legs are burned by the lava!@n", True, i, None, None, act_target(act_to.actor))
    act("@R$n@r's legs are burned by the lava!@n", True, i, None, None, act_target(act_to.room))
    if i.is_npc() and i.is_humanoid() and rand_number(g, 1, 2) == 2:
        CmdFly.run(i)
    i.lose_health_percent(0.05, 0)
    if i.current_power_level() < 0:
        act("@rYou have burned to death!@n", True, i, None, None, act_target(act_to.actor))
        act("@R$n@r has burned to death!@n", True, i, None, None, act_target(act_to.room))
        die(i, None)


def _leave_tank(i: Character, chair: Object) -> None:
    act("You step out of the now empty healing tank.", True, i, None, None, act_target(act_to.actor))
    act("@C$n@w steps out of the now empty healing tank.@n", True, i, None, None, act_target(act_to.room))
    set_flag(i, PlayerFlag.HEALT, False)
    chair.sitting = None
    i.sits = None


def _feel_better(i: Character) -> None:
    """A player not at full vitals, and not poisoned, says how the rest went."""
    g = i.world
    chair = i.sits
    if has_flag(i, PlayerFlag.HEALT) and chair is not None:
        i.send("@wThe healing tank works wonders on your injuries.@n\r\n")
        chair.healcharge = chair.healcharge - rand_number(g, 1, 2)
        if chair.healcharge == 0:
            i.send("@wThe healing tank is now too low on energy to heal you.\r\n")
            _leave_tank(i, chair)
        elif i.is_full_vitals():
            i.send("@wYou are fully recovered now.\r\n")
            _leave_tank(i, chair)
    elif has_flag(i, PlayerFlag.HEALT) and chair is None:
        set_flag(i, PlayerFlag.HEALT, False)
    elif i.position == Position.SLEEPING:
        i.send("@wYour sleep does you some good.@n\r\n")
        if i.race is not Race.ANDROID and i.fighting is None:
            i.restore_life_force(False)
    elif i.position == Position.RESTING:
        i.send("@wYou feel relaxed and better.@n\r\n")
        if (
            not i.is_full_life_force()
            and i.race is not Race.ANDROID
            and i.fighting is None
            and i.suppression <= 0
            and i.current_power_level() != i.effective_maximum_power_level()
        ):
            i.gain_life_force_percent(0.15, True)
            i.send("@CYou feel more lively.@n\r\n")
    elif i.position == Position.SITTING:
        i.send("@wYou feel rested and better.@n\r\n")
    else:
        i.send("You feel slightly better.\r\n")


# Poison's cost each update, by constitution: (at least, share of max PL), 0.06 below 20
_POISON_COSTS = ((100, 0.01), (80, 0.02), (50, 0.03), (30, 0.04), (20, 0.05))


def _poison(i: Character) -> None:
    con = i.aff_abils.con
    cost = next((c for least, c in _POISON_COSTS if con >= least), 0.06)
    if i.current_power_level() - i.effective_maximum_power_level() * cost > 0:
        i.send("You puke as the poison burns through your blood.\r\n")
        act("$n shivers and then pukes.", True, i, None, None, act_target(act_to.room))
        i.lose_health(int(i.effective_maximum_power_level() * cost), 0)
        return
    i.send("The poison claims your life!\r\n")
    act("$n pukes up blood and falls down dead!", True, i, None, None, act_target(act_to.room))
    poisoner = i.poisonby
    if poisoner is not None:
        kill_gain(poisoner, i)
        die(i, poisoner)
    else:
        die(i, None)


def _awake_update(i: Character) -> None:
    """A character at stunned or better: flags, regeneration, and the room's hazards."""
    g = i.world
    _update_flags(i)
    change = not i.is_npc() and not i.is_full_vitals()
    if has_flag(i, PlayerFlag.AURALIGHT):
        _aura_light(i)
    if i.has_mutation(Mutation.LIMB_REGENERATION):
        regrow_limbs(i)
    _sleep_and_kaioken(i)
    if has_flag(i, AffFlag.BURNED) and rand_number(g, 1, 5) >= 4:
        i.send("Your burns are healed now.\r\n")
        act("$n@w's burns are now healed.@n", True, i, None, None, act_target(act_to.room))
        set_flag(i, AffFlag.BURNED, False)

    i.gain_health(_hit_gain(i), True)
    i.gain_stamina(_move_gain(i), True)
    i.gain_ki(_mana_gain(i), True)
    if not i.is_npc():
        _heal_limb(i)

    if room_sect(g, i.in_room) == Sector.WATER and i.carrier() is None and i.race is not Race.KANASSAN:
        _swim(i)
    if not has_o2(i) and room_sunken(g, i.in_room) and not has_flag(g.room(i.in_room), RoomFlag.SPACE):
        _breathe(i, False)
    if not has_o2(i) and has_flag(g.room(i.in_room), RoomFlag.SPACE):
        _breathe(i, True)
    if (
        not has_flag(i, AffFlag.FLYING)
        and room_get_geffect(g, i.in_room) == 6
        and not has_flag(i, MobFlag.NOKILL)
        and i.race is not Race.DEMON
    ):
        _lava_burns(i)
    if change and not has_flag(i, AffFlag.POISON):
        _feel_better(i)
    if has_flag(i, AffFlag.POISON):
        _poison(i)
    if i.position <= Position.STUNNED:
        update_position(i)


def _point_update_characters(g: GameWorld) -> None:
    for i in g.each_character():
        if not i.is_npc() and i.in_room is not None:
            _relax(i)
        if rand_number(g, 1, 2) == 2:
            gain_condition(i, Condition.HUNGER, -1)
        if rand_number(g, 1, 2) == 2:
            gain_condition(i, Condition.THIRST, -1)
        if rand_number(g, 1, 2) == 2:
            gain_condition(i, Condition.DRUNK, -1)
        if i.is_npc():
            i.aggtimer = 0

        if i.position >= Position.STUNNED:
            _awake_update(i)
        elif i.position in (Position.INCAPACITATED, Position.MORTALLY_WOUNDED):
            continue
        max_ki = i.maximum_ki()
        if (
            float(i.current_ki()) >= max_ki * 0.5
            and float(i.charge) < max_ki * 0.1
            and i.preference == FightPreference.KI
            and not has_flag(i, PlayerFlag.AURALIGHT)
        ):
            i.charge = int(max_ki * 0.1)
        if not i.is_npc():
            _update_char_objects(i)
            if i.admlevel < g.config_info.play.idle_max_level:
                _check_idling(i)
            else:
                i.timer = i.timer + 1


def _people(g: GameWorld, where: room_vnum) -> id_list:
    return nn(g.room(where)).people


def _flies(j: Object, text: str) -> None:
    """A rotting corpse's message to the first in its room, and the room. A room with nobody hears nothing."""
    g = j.world
    where = j.in_room
    if where is None or not _people(g, where):
        return
    first = g.first_char(_people(g, where))
    act(text, True, first, j, None, act_target(act_to.actor))
    act(text, True, first, j, None, act_target(act_to.room))


_DECAY = {
    5: "@DFlies start to gather around $p@D.@n",
    3: "@DA cloud of flies has formed over $p@D.@n",
    2: "@DMaggots can be seen crawling all over $p@D.@n",
    1: "@DMaggots have nearly stripped $p of all its flesh@D.@n",
}


def _corpse(j: Object) -> bool:
    """A corpse rots; True if it's gone, its contents left where it was."""
    if j.timer > 0:
        j.timer = j.timer - 1
    name = j.name
    if "android" not in name and "Android" not in name and not has_flag(j, ExtraFlag.BURIED):
        text = _DECAY.get(j.timer)
        if text is not None:
            _flies(j, text)
    if j.timer:
        return False
    # Its end is told to its carrier and their room, or to whoever holds the container it's in (the C++ told the room
    # of a carried corpse, which has none, so only its carrier heard: L11)
    gone = (
        "A quivering horde of maggots consumes $p."
        if "android" not in name
        else "$p breaks down completely into a pile of junk."
    )
    carrier = j.carried_by
    if carrier is not None:
        act("$p decays in your hands.", False, carrier, j, None, act_target(act_to.actor))
        act(gone, True, carrier, j, None, act_target(act_to.room))
    elif (holder := j.holder) is not None:
        act(gone, True, holder, j, None, act_target(act_to.actor))
    for jj in j.inventory:
        jj.leave()
        if j.in_obj is not None:
            j.in_obj.inventory.add(jj)
        elif j.carried_by is not None:
            obj_to_room(jj, nn(j.carried_by).in_room)
        elif j.in_room is not None:
            obj_to_room(jj, j.in_room)
        else:
            mud_log("SYSERR: Assertion failed at point_update_objects()!")  # the C++'s core_dump()
    j.extract()
    return True


def _melt(weight: int, share: float) -> float:
    """What's left of an ice block's weight after melting, in doubles."""
    return weight - (5 + weight * share)


def _glacial_wall(j: Object) -> bool:
    """The glacial wall melts in lava, or a little anyway; True if it's gone."""
    g = j.world
    where = j.in_room
    if 1 <= room_get_geffect(g, where) <= 5:
        g.send_to_room(
            where,
            "The heat from the lava melts a great deal of the glacial wall and the lava cools a bit in turn.\r\n",
        )
        room_set_geffect(g, where, room_get_geffect(g, where) - 1)
        if _melt(j.weight, 0.025) > 0:
            j.weight = int(_melt(j.weight, 0.025))
            return False
    elif _melt(j.weight, 0.025) > 0:
        j.weight = int(_melt(j.weight, 0.025))
        g.send_to_room(
            where,
            str_format(
                "The glacial wall blocking off the {} direction melts some what.\r\n", Direction.label_of(j.cost)
            ),
        )
        return False
    g.send_to_room(
        where,
        str_format(
            "The glacial wall blocking off the {} direction melts completely away.\r\n", Direction.label_of(j.cost)
        ),
    )
    j.extract()
    return True


def _ice(j: Object) -> bool:
    """Ice melts; True if it's gone."""
    g = j.world
    if obj_get_vnum(j) == obj_vnum(79):
        if j.in_room is not None and rand_number(g, 1, 2) == 2:
            return _glacial_wall(j)
        return False
    carrier = j.carried_by
    if carrier is not None and j.in_obj is None:
        melt = int(5 + j.weight * 0.02)
        if _melt(j.weight, 0.02) > 0:
            j.weight = j.weight - melt
            carrier.send("{} @wmelts a little.\r\n", j.short_description)
            carrier.carry_weight = carrier.carry_weight - melt
            return False
        carrier.send("{} @wmelts completely away.\r\n", j.short_description)
        j.extract()
        return True
    if j.in_room is not None:
        if _melt(j.weight, 0.02) > 0:
            j.weight = int(_melt(j.weight, 0.02))
            g.send_to_room(j.in_room, str_format("{} @wmelts a little.\r\n", j.short_description))
            return False
        g.send_to_room(j.in_room, str_format("{} @wmelts completely away.\r\n", j.short_description))
        j.extract()
        return True
    return False


def _burns_out(j: Object, to_room: str, to_first: str) -> bool:
    """A portal or a flare counts down; True if it's gone."""
    g = j.world
    if j.timer > 0:
        j.timer = j.timer - 1
    if j.timer != 0:
        return False
    where = j.in_room
    if where is not None:
        first = g.first_char(_people(g, where))
        act(to_room, True, first, j, None, act_target(act_to.room))
        act(to_first, True, first, j, None, act_target(act_to.actor))
    j.extract()
    return True


def _rent_free_left_lying(j: Object) -> bool:
    """A rent-free thing left on the ground four minutes after it was loaded is taken away (not the auction's lot, nor
    7200); True if it went."""
    g = j.world
    if (
        has_flag(j, ExtraFlag.NORENT)
        and j.worn_by is None
        and j.carried_by is None
        and auction_obj(g) is not j
        and obj_get_vnum(j) != obj_vnum(7200)
        and g.now() - j.lload > 240
        and j.lload > 0
    ):
        mud_log("No rent object ({}) extracted from room ({:d})", j.short_description, raw_or_none(j.in_room))
        j.extract()
        return True
    return False


def _hatch_follows_its_ship(j: Object) -> bool:
    if j.type_flag == ItemType.HATCH:
        vehicle = j.world.vehicle(obj_vnum(j.value[VAL_HATCH_DEST]))
        if vehicle is not None:
            j.value[(3)] = raw_or_none(vehicle.in_room)
    return False


def _corpse_rots(j: Object) -> bool:
    return j.is_corpse() and _corpse(j)


def _tank_recharges(j: Object) -> bool:
    """An empty healing tank gains a little charge, now and then."""
    if obj_get_vnum(j) == obj_vnum(65) and j.healcharge < 20 and j.sitting is None:
        j.healcharge = j.healcharge + rand_number(j.world, 0, 1)
    return False


def _timer_runs_down(j: Object) -> bool:
    """The timer counted down, and at 0 its trigger tried (which can purge anything: the pass skips whatever went)."""
    j.timer = j.timer - 1
    if not j.timer:
        events.timer(j)
    return False


# What decays, the first kind that matches: (the test, the decay, True if it went)
_DECAY_KINDS: tuple[tuple[Callable[[Object], bool], Callable[[Object], bool]], ...] = (
    (
        lambda j: j.type_flag == ItemType.PORTAL,
        lambda j: _burns_out(j, "A glowing portal fades from existence.", "A glowing portal fades from existence."),
    ),
    (
        lambda j: obj_get_vnum(j) == obj_vnum(1306),
        lambda j: _burns_out(
            j, "The $p@n settles to the ground and goes out.", "A $p@n settles to the ground and goes out."
        ),
    ),
    (lambda j: has_flag(j, ExtraFlag.ICE), _ice),
    (lambda j: j.timer > 0, _timer_runs_down),
)


def _decays(j: Object) -> bool:
    return next((decay(j) for test, decay in _DECAY_KINDS if test(j)), False)


# Each object's update, in order: each step True if the object went (and the rest are skipped)
_OBJECT_UPDATES: tuple[Callable[[Object], bool], ...] = (
    _rent_free_left_lying,
    _hatch_follows_its_ship,
    _corpse_rots,
    _tank_recharges,
    _decays,
)


def _point_update_objects(g: GameWorld) -> None:
    for j in g.each_object():
        for update in _OBJECT_UPDATES:
            if update(j):
                break


def point_update(g: GameWorld) -> None:
    _point_update_characters(g)
    _point_update_objects(g)

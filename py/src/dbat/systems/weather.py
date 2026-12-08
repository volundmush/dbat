"""The weather and the sky, as libs/dbat/src/systems/weather.cpp: the game hour (weather_and_time()), and what the moon
and the Eldritch Star do to those who feel them.

Each hour, in order: the clock moves on and, if the hour is lived (the heartbeat's always is), the dawn, dusk and moon
are told and the Star's phase felt; the moon rises or sets (saiyans with tails turn oozaru, or back); the calendar
turns; gardens grow; and, if lived, the weather changes. The weather's dice come last, so the order is part of the
game."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dbat.consts import (
    VAL_GROWTH,
    VAL_MATGOAL,
    VAL_MATURITY,
    VAL_MAXMATURE,
    VAL_WATERLEVEL,
    AffFlag,
    PlayerFlag,
    Position,
    RoomFlag,
    Sky,
    Sun,
    act_to,
)
from dbat.entities import Character
from dbat.entities.character_utils import MOON_TIMECHECK
from dbat.entities.characters import desc_is_playing
from dbat.entities.flags import has_flag, set_flag
from dbat.net.messages import act, act_target
from dbat.races import Race
from dbat.storage.players import save_player
from dbat.structs import GameWorld, time_info_data
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.rng import dice

__all__ = ["oozaru_revert", "oozaru_transform", "star_phase", "star_phase_for_day", "weather_and_time"]


def weather_and_time(g: GameWorld, live: bool) -> None:
    """A game hour passing. Not live, it passes quietly: nothing told, no Star phase felt, no change in the weather."""
    t = g.time_info
    t.hours += 1
    if live:
        _hour_strikes(g, t)
    _moon(g)
    _turn_calendar(t)
    _grow_plants(g)
    if live:
        _weather_change(g)


# ---- the hour ----

# The light changing, by the hour: (the sunlight, what's told outdoors)
_DAYLIGHT = {
    5: (Sun.RISE, "The sun rises in the east.\r\n"),
    6: (Sun.LIGHT, "The day has begun.\r\n"),
    19: (Sun.SET, "The sun slowly disappears in the west.\r\n"),
    20: (Sun.DARK, "The night has begun.\r\n"),
}
_FULL_MOON_DAYS = (19, 20, 21)


def _hour_strikes(g: GameWorld, t: time_info_data) -> None:
    """What a lived hour tells: the full moon setting (at 4, on its days and the day after) and rising (at 21), the
    sun's comings and goings; and, at sunrise, the Star's phase for the day."""
    if t.hours == 4:
        if t.day in _FULL_MOON_DAYS or t.day == 22:
            g.send_to_moon("The full moon disappears.\r\n")
    elif t.hours in _DAYLIGHT:
        g.weather_info.sunlight, told = _DAYLIGHT[t.hours]
        g.send_to_outdoor(told)
        if t.hours == 5:
            star_phase(g, None, star_phase_for_day(t.day))
    elif t.hours == 21 and t.day in _FULL_MOON_DAYS:
        g.send_to_moon("The full moon has risen.\r\n")


def _turn_calendar(t: time_info_data) -> None:
    """Past the 23rd hour: the next day, of 30 to a month, of 12 to a year."""
    if t.hours <= 23:
        return
    t.hours -= 24
    t.day += 1
    if t.day > 29:
        t.day = 0
        t.month += 1
        if t.month > 11:
            t.month = 0
            t.year += 1


# ---- the moon ----

_OOZARU_TO_SELF = (
    "@rLooking up at the moon your heart begins to beat loudly. Sudden rage begins to fill your mind while your body "
    "begins to grow. Hair sprouts  all over your body and your teeth become sharp as your body takes on the Oozaru "
    "form!@n"
)
_OOZARU_TO_ROOM = (
    "@R$n@r looks up at the moon as $s eyes turn red and $s heart starts to beat loudly. Hair starts to grow all over "
    "$s body as $e starts screaming. The scream turns into a roar as $s body begins to grow into a giant ape!@n"
)
_REVERT_TO_SELF = (
    "@CYour body begins to shrink back to its normal form as the power of the Oozaru leaves you. You fall asleep "
    "shortly after returning to normal!@n"
)
_REVERT_TO_ROOM = (
    "@c$n@C's body begins to shrink and return to normal. Their giant ape features fading back into humanoid features "
    "until $e is left normal and asleep.@n"
)


def oozaru_transform(ch: Character) -> None:
    if has_flag(ch, PlayerFlag.OOZARU):
        return
    act(_OOZARU_TO_SELF, True, ch, None, None, act_target(act_to.actor))
    act(_OOZARU_TO_ROOM, True, ch, None, None, act_target(act_to.room))
    set_flag(ch, PlayerFlag.OOZARU, True)


def oozaru_revert(ch: Character) -> None:
    """Back from oozaru, and asleep."""
    if not has_flag(ch, PlayerFlag.OOZARU):
        return
    act(_REVERT_TO_SELF, True, ch, None, None, act_target(act_to.actor))
    act(_REVERT_TO_ROOM, True, ch, None, None, act_target(act_to.room))
    ch.position = Position.SLEEPING
    set_flag(ch, PlayerFlag.OOZARU, False)


def _playing(g: GameWorld) -> list[Character]:
    return [nn(d.character) for d in g.each_connection() if desc_is_playing(d)]


def _moon(g: GameWorld) -> None:
    """The moon up (those who can turn, turning oozaru) or down (every oozaru turning back)."""
    g.MOON_UP = MOON_TIMECHECK(g)
    for ch in _playing(g):
        if not g.MOON_UP:
            oozaru_revert(ch)
        elif ch.moon_ok() and not has_flag(ch, PlayerFlag.OOZARU):
            oozaru_transform(ch)


# ---- the Eldritch Star ----


@dataclass(frozen=True, slots=True)
class _StarPhase:
    """One of the Star's phases: what a hoshijin and those around them see as it comes, whether it has come for them
    (by the phase they're in), and the bonus it brings (none: the death phase takes it away)."""

    to_self: str
    to_room: str
    comes: Callable[[int], bool]
    bonus: int


_STAR_PHASES = {
    0: _StarPhase(
        "@WYour eyes and the glyphs on your skin slowly start to lose their glow. You feel the power received from "
        "the @GE@gl@Dd@wri@Dt@gc@Gh @YS@yta@Yr@W drain away from your body. It has apparently entered the @rDeath "
        "Phase@W of its cycle...@n",
        "@c$n@W's eyes and the glyphs on $s skin slowly start to lose their glow. You notice that $e seems weaker now "
        "for some reason.@n",
        lambda phase: phase > 0,
        0,
    ),
    1: _StarPhase(
        "@WYou suddenly feel a @RSURGE@W of power through your body. You feel the @GE@gl@Dd@wri@Dt@gc@Gh @YS@yta@Yr@W "
        "come into its @CBirth "
        "Phase@W and its power is flowing into your body! Finally your eyes and the glyphs on your skin begin to glow "
        "an electric @bb@Bl@Cue@W!@n",
        "@c$n@W suddenly seems to grow stronger for some reason. You notice $s eyes begin to glow an electric "
        "@bb@Bl@Cue@W. Suddenly glyphs start to appear all over $s skin and glow with the same light!@n",
        lambda phase: phase != 1,
        5,
    ),
    2: _StarPhase(
        "@WYou suddenly feel a @RSURGE@W of power through your body. You feel the @GE@gl@Dd@wri@Dt@gc@Gh @YS@yta@Yr@W "
        "come into its @GLife "
        "Phase@W and its power is flowing into your body! Finally your eyes and the glyphs on your skin begin to glow "
        "an fiery @Rr@re@Rd@W!@n",
        "@c$n@W suddenly seems to grow stronger for some reason. You notice $s eyes begin to glow a fiery @rR@Re@rd@W. "
        "Suddenly glyphs start to appear all over $s skin and glow with the same light!@n",
        lambda phase: phase != 2,
        8,
    ),
}


def star_phase_for_day(day: int) -> int:
    """The Star's phase on a day of the month: birth to the 14th, life to the 21st, then death."""
    return 1 if day <= 14 else 2 if day <= 21 else 0


def star_phase(g: GameWorld, ch: Character | None, phase: int) -> None:
    """The Eldritch Star's phase, felt by ch (or every player in the game)."""
    for who in [ch] if ch is not None else _playing(g):
        _feel_star_phase(who, phase)


def _feel_star_phase(ch: Character, phase: int) -> None:
    """A hoshijin (past the first level) feels a phase come, unless they're already in it."""
    if ch.is_npc() or ch.total_level() < 2 or ch.race is not Race.HOSHIJIN:
        return
    p = _STAR_PHASES.get(phase)
    if p is None:
        ch.world.send_to_imm(str_format("Strange Error in star_phase by: {}", ch.display_name()))
        return
    if p.comes(ch.starphase):
        act(p.to_self, True, ch, None, None, act_target(act_to.actor))
        act(p.to_room, True, ch, None, None, act_target(act_to.room))
        _phase_powerup(ch, phase, p.bonus)


def _phase_powerup(ch: Character, phase: int, bonus: int) -> None:
    """The phase's bonus in place of the last one's (the death phase brings none), and the phase saved. (The C++'s
    death phase returned before setting the phase, so a hoshijin stayed in the last one, and was told of the death
    phase every sunrise of it: L6.)"""
    if ch.is_npc():
        return
    ch.remove_affects_setting(AffFlag.STARPHASE)
    if bonus:
        ch.assign_affect(AffFlag.STARPHASE, None, -1, bonus, 0, 0, 0, 0, bonus)
    ch.starphase = phase
    save_player(ch)


# ---- gardens ----


def _grow_plants(g: GameWorld) -> None:
    """Plants lying in gardens: drying ones wither (to a husk at -10), watered ones drink and grow towards maturity."""
    for k in g.each_object():
        where = k.in_room
        if where is None or k.carried_by is not None or k.in_obj is not None:
            continue
        if not (has_flag(g.room(where), RoomFlag.GARDEN1) or has_flag(g.room(where), RoomFlag.GARDEN2)):
            continue
        v = k.value
        if -10 < v[VAL_WATERLEVEL] < 0:
            v[VAL_WATERLEVEL] -= 1
            if v[VAL_WATERLEVEL] > -10:
                g.send_to_room(where, str_format("{}@y withers a bit.\r\n", k.short_description))
            else:
                g.send_to_room(where, str_format("{}@y has withered to a dried up dead husk.\r\n", k.short_description))
        elif v[VAL_WATERLEVEL] >= 0:
            v[VAL_WATERLEVEL] -= 1
            if v[VAL_GROWTH] < v[VAL_MATGOAL] and v[VAL_MATURITY] < v[VAL_MAXMATURE]:
                v[VAL_GROWTH] += 1
                if v[VAL_GROWTH] >= v[VAL_MATGOAL]:
                    v[VAL_GROWTH] = 0
                    v[VAL_MATURITY] += 1
                if v[VAL_MATURITY] >= v[VAL_MAXMATURE]:
                    g.send_to_room(where, str_format("{}@G is now fully grown!@n\r\n", k.short_description))


# ---- the weather ----

type _SkyChange = tuple[str, Sky]  # (what's told outdoors, the sky after)

_CLOUDS_GATHER: _SkyChange = ("The sky starts to get cloudy.\r\n", Sky.CLOUDY)
_RAIN_STARTS: _SkyChange = ("It starts to rain.\r\n", Sky.RAINING)
_CLOUDS_CLEAR: _SkyChange = ("The clouds disappear.\r\n", Sky.CLOUDLESS)
_LIGHTNING_STARTS: _SkyChange = ("Lightning starts to show in the sky.\r\n", Sky.LIGHTNING)
_RAIN_STOPS: _SkyChange = ("The rain stops.\r\n", Sky.CLOUDY)
_LIGHTNING_STOPS: _SkyChange = ("The lightning stops.\r\n", Sky.RAINING)


def _one_in_four(g: GameWorld) -> bool:
    return dice(g, 1, 4) == 1


def _from_cloudless(g: GameWorld, pressure: int) -> _SkyChange | None:
    return _CLOUDS_GATHER if pressure < 990 or (pressure < 1010 and _one_in_four(g)) else None


def _from_cloudy(g: GameWorld, pressure: int) -> _SkyChange | None:
    if pressure < 970:
        return _RAIN_STARTS
    if pressure < 990:
        return _RAIN_STARTS if _one_in_four(g) else None
    return _CLOUDS_CLEAR if pressure > 1030 and _one_in_four(g) else None


def _from_raining(g: GameWorld, pressure: int) -> _SkyChange | None:
    if pressure < 970:
        return _LIGHTNING_STARTS if _one_in_four(g) else None
    return _RAIN_STOPS if pressure > 1030 or (pressure > 1010 and _one_in_four(g)) else None


def _from_lightning(g: GameWorld, pressure: int) -> _SkyChange | None:
    return _LIGHTNING_STOPS if pressure > 1010 or (pressure > 990 and _one_in_four(g)) else None


# How each sky may change, at the pressure there is (low brings worse weather, high clears it)
_SKY_RULES: dict[Sky, Callable[[GameWorld, int], _SkyChange | None]] = {
    Sky.CLOUDLESS: _from_cloudless,
    Sky.CLOUDY: _from_cloudy,
    Sky.RAINING: _from_raining,
    Sky.LIGHTNING: _from_lightning,
}


def _weather_change(g: GameWorld) -> None:
    """The pressure drifts (towards the season's), then the sky may change with it; a sky that's none of the four
    clears."""
    w = g.weather_info
    high = 985 if 9 <= g.time_info.month <= 16 else 1015  # quirk: months run 0 to 11 (L12)
    diff = -2 if w.pressure > high else 2
    w.change += dice(g, 1, 4) * diff + dice(g, 2, 6) - dice(g, 2, 6)
    w.change = max(min(w.change, 12), -12)
    w.pressure = max(min(w.pressure + w.change, 1040), 960)

    rule = _SKY_RULES.get(w.sky)
    if rule is None:
        w.sky = Sky.CLOUDLESS
        return
    change = rule(g, w.pressure)
    if change is not None:
        told, w.sky = change
        g.send_to_outdoor(told)

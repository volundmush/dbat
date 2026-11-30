"""The weather and the sky, as libs/dbat/src/systems/weather.cpp: the game hour's pulse (the time of day, the moon,
the star's phases, gardens and the weather), and the moon's and the star's effects on players."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dbat.consts import (
    POS_SLEEPING,
    SKY_CLOUDLESS,
    SKY_CLOUDY,
    SKY_LIGHTNING,
    SKY_RAINING,
    SUN_DARK,
    SUN_LIGHT,
    SUN_RISE,
    SUN_SET,
    VAL_GROWTH,
    VAL_MATGOAL,
    VAL_MATURITY,
    VAL_MAXMATURE,
    VAL_WATERLEVEL,
    AffFlag,
    PlayerFlag,
    RoomFlag,
    act_to,
)
from dbat.db.players.pfile import save_char
from dbat.entities import Character
from dbat.entities.accessors import (
    obj_get_carried_by,
    obj_get_in_obj,
    obj_get_in_room,
    obj_get_short_description,
    obj_get_value,
    obj_set_value,
)
from dbat.entities.character_utils import (
    MOON_TIMECHECK,
    assign_affect,
    char_get_level,
    char_get_name,
    char_is_npc,
    char_moon_ok,
    remove_affect,
    send_to_imm,
)
from dbat.entities.characters import desc_is_playing
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.iterate import each_desc, each_obj
from dbat.entities.room_utils import room_of
from dbat.net.messages import act, act_target, send_to_moon, send_to_outdoor, send_to_room
from dbat.races import Race
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.rng import dice

__all__ = ["oozaru_revert", "oozaru_transform", "star_phase", "weather_and_time"]


def oozaru_transform(g: GameWorld, ch: Character) -> None:
    if has_flag(ch, PlayerFlag.OOZARU):
        return
    act(g, "@rLooking up at the moon your heart begins to beat loudly. Sudden rage begins to fill your mind while your "
        "body begins to grow. Hair sprouts  all over your body and your teeth become sharp as your body takes on the "
        "Oozaru form!@n", True, ch, None, None, act_target(act_to.actor))  # fmt: skip
    act(g, "@R$n@r looks up at the moon as $s eyes turn red and $s heart starts to beat loudly. Hair starts to grow "
        "all over $s body as $e starts screaming. The scream turns into a roar as $s body begins to grow into a giant "
        "ape!@n", True, ch, None, None, act_target(act_to.room))  # fmt: skip
    set_flag(ch, PlayerFlag.OOZARU, True)


def oozaru_revert(g: GameWorld, ch: Character) -> None:
    if not has_flag(ch, PlayerFlag.OOZARU):
        return
    act(g, "@CYour body begins to shrink back to its normal form as the power of the Oozaru leaves you. You fall "
        "asleep shortly after returning to normal!@n", True, ch, None, None, act_target(act_to.actor))  # fmt: skip
    act(g, "@c$n@C's body begins to shrink and return to normal. Their giant ape features fading back into humanoid "
        "features until $e is left normal and asleep.@n", True, ch, None, None, act_target(act_to.room))  # fmt: skip
    ch.position = POS_SLEEPING
    set_flag(ch, PlayerFlag.OOZARU, False)


def _check_hoshi_phase(g: GameWorld, ch: Character, type_: int) -> None:
    if char_is_npc(ch) or char_get_level(ch) < 2 or ch.race is not Race.HOSHIJIN:
        return
    if type_ == 0:
        if ch.starphase > 0:
            act(g, "@WYour eyes and the glyphs on your skin slowly start to lose their glow. You feel the power received from the @GE@gl@Dd@wri@Dt@gc@Gh @YS@yta@Yr@W drain away from your body. It has apparently entered the @rDeath Phase@W of its cycle...@n",
                True, ch, None, None, act_target(act_to.actor))  # fmt: skip
            act(g, "@c$n@W's eyes and the glyphs on $s skin slowly start to lose their glow. You notice that $e seems weaker now for some reason.@n",
                True, ch, None, None, act_target(act_to.room))  # fmt: skip
            _phase_powerup(g, ch, 0)
    elif type_ == 1:
        if ch.starphase != 1:
            act(g, "@WYou suddenly feel a @RSURGE@W of power through your body. You feel the @GE@gl@Dd@wri@Dt@gc@Gh @YS@yta@Yr@W come into its @CBirth Phase@W and its power is flowing into your body! Finally your eyes and the glyphs on your skin begin to glow an electric @bb@Bl@Cue@W!@n",
                True, ch, None, None, act_target(act_to.actor))  # fmt: skip
            act(g, "@c$n@W suddenly seems to grow stronger for some reason. You notice $s eyes begin to glow an electric @bb@Bl@Cue@W. Suddenly glyphs start to appear all over $s skin and glow with the same light!@n",
                True, ch, None, None, act_target(act_to.room))  # fmt: skip
            _phase_powerup(g, ch, 1)
    elif type_ == 2:
        if ch.starphase != 2:
            act(g, "@WYou suddenly feel a @RSURGE@W of power through your body. You feel the @GE@gl@Dd@wri@Dt@gc@Gh @YS@yta@Yr@W come into its @GLife Phase@W and its power is flowing into your body! Finally your eyes and the glyphs on your skin begin to glow an fiery @Rr@re@Rd@W!@n",
                True, ch, None, None, act_target(act_to.actor))  # fmt: skip
            act(g, "@c$n@W suddenly seems to grow stronger for some reason. You notice $s eyes begin to glow a fiery @rR@Re@rd@W. Suddenly glyphs start to appear all over $s skin and glow with the same light!@n",
                True, ch, None, None, act_target(act_to.room))  # fmt: skip
            _phase_powerup(g, ch, 2)
    else:
        send_to_imm(g, str_format("Strange Error in star_phase by: {}", char_get_name(ch)))


def _phase_powerup(g: GameWorld, ch: Character, phase: int) -> None:
    """quirk: the death phase takes the bonus away and returns before the phase is set, so it stays where it was"""
    if char_is_npc(ch):
        return
    # clear existing bonus...
    remove_affect(g, ch, AffFlag.STARPHASE)
    if phase == 0:
        return
    if phase == 1:
        bonus = 5
    elif phase == 2:
        bonus = 8
    else:
        send_to_imm(g, str_format("Error: phase_powerup called with GET_PHASE equal to zero by: {}", char_get_name(ch)))
        return
    if bonus > 0:
        assign_affect(g, ch, AffFlag.STARPHASE, None, -1, bonus, 0, 0, 0, 0, bonus)
    ch.starphase = phase
    save_char(g, ch)


def star_phase(g: GameWorld, ch: Character | None, type_: int) -> None:
    """The Eldritch Star's phase, felt by ch (or every player in the game)."""
    if ch is not None:
        _check_hoshi_phase(g, ch, type_)
        return
    for d in each_desc(g):
        if not desc_is_playing(d):
            continue
        _check_hoshi_phase(g, nn(d.character), type_)


def _grow_plants(g: GameWorld) -> None:
    """Plants in gardens dry out, wither, or grow."""
    for k in each_obj(g):
        where = obj_get_in_room(k)
        if where is None:
            continue
        if obj_get_carried_by(k) is not None or obj_get_in_obj(k) is not None:
            continue
        if not (has_flag(room_of(g, where), RoomFlag.GARDEN1) or has_flag(room_of(g, where), RoomFlag.GARDEN2)):
            continue
        if -10 < obj_get_value(k, VAL_WATERLEVEL) < 0:
            obj_set_value(k, VAL_WATERLEVEL, obj_get_value(k, VAL_WATERLEVEL) - 1)
            if obj_get_value(k, VAL_WATERLEVEL) > -10:
                send_to_room(g, where, str_format("{}@y withers a bit.\r\n", obj_get_short_description(k)))
            else:
                send_to_room(
                    g, where, str_format("{}@y has withered to a dried up dead husk.\r\n", obj_get_short_description(k))
                )
        elif obj_get_value(k, VAL_WATERLEVEL) >= 0:
            obj_set_value(k, VAL_WATERLEVEL, obj_get_value(k, VAL_WATERLEVEL) - 1)
            if obj_get_value(k, VAL_GROWTH) < obj_get_value(k, VAL_MATGOAL) and obj_get_value(
                k, VAL_MATURITY
            ) < obj_get_value(k, VAL_MAXMATURE):
                obj_set_value(k, VAL_GROWTH, obj_get_value(k, VAL_GROWTH) + 1)
                if obj_get_value(k, VAL_GROWTH) >= obj_get_value(k, VAL_MATGOAL):
                    obj_set_value(k, VAL_GROWTH, 0)
                    obj_set_value(k, VAL_MATURITY, obj_get_value(k, VAL_MATURITY) + 1)
                if obj_get_value(k, VAL_MATURITY) >= obj_get_value(k, VAL_MAXMATURE):
                    send_to_room(g, where, str_format("{}@G is now fully grown!@n\r\n", obj_get_short_description(k)))


def weather_and_time(g: GameWorld, mode: bool) -> None:
    _another_hour(g, mode)
    _grow_plants(g)
    if mode:
        _weather_change(g)


def _moon_date(g: GameWorld) -> bool:
    return g.time_info.day in (19, 20, 21)


def _another_hour(g: GameWorld, mode: bool) -> None:
    t = g.time_info
    t.hours += 1
    if mode:
        if t.hours == 4:
            if _moon_date(g) or t.day == 22:
                send_to_moon(g, "The full moon disappears.\r\n")
        elif t.hours == 5:
            g.weather_info.sunlight = SUN_RISE
            send_to_outdoor(g, "The sun rises in the east.\r\n")
            star_phase(g, None, 1 if t.day <= 14 else 2 if t.day <= 21 else 0)
        elif t.hours == 6:
            g.weather_info.sunlight = SUN_LIGHT
            send_to_outdoor(g, "The day has begun.\r\n")
        elif t.hours == 19:
            g.weather_info.sunlight = SUN_SET
            send_to_outdoor(g, "The sun slowly disappears in the west.\r\n")
        elif t.hours == 20:
            g.weather_info.sunlight = SUN_DARK
            send_to_outdoor(g, "The night has begun.\r\n")
        elif t.hours == 21 and _moon_date(g):
            send_to_moon(g, "The full moon has risen.\r\n")

    if MOON_TIMECHECK(g):
        g.MOON_UP = True
        _oozaru_add(g)
    else:
        g.MOON_UP = False
        _oozaru_drop(g)

    if t.hours > 23:  # Changed by HHS due to bug ???
        t.hours -= 24
        t.day += 1
        if t.day > 29:
            t.day = 0
            t.month += 1
            if t.month > 11:
                t.month = 0
                t.year += 1


def _oozaru_add(g: GameWorld) -> None:
    for d in each_desc(g):
        if not desc_is_playing(d):
            continue
        ch = nn(d.character)
        if char_moon_ok(g, ch) and not has_flag(ch, PlayerFlag.OOZARU):
            oozaru_transform(g, ch)


def _oozaru_drop(g: GameWorld) -> None:
    for d in each_desc(g):
        if not desc_is_playing(d):
            continue
        oozaru_revert(g, nn(d.character))


# How the sky changes, by its number in weather_change(): (what's said, the sky after)
_SKY_CHANGES = {1: ("The sky starts to get cloudy.\r\n", SKY_CLOUDY), 2: ("It starts to rain.\r\n", SKY_RAINING),
                3: ("The clouds disappear.\r\n", SKY_CLOUDLESS), 4: ("Lightning starts to show in the sky.\r\n", SKY_LIGHTNING),
                5: ("The rain stops.\r\n", SKY_CLOUDY), 6: ("The lightning stops.\r\n", SKY_RAINING)}  # fmt: skip


def _weather_change(g: GameWorld) -> None:
    w = g.weather_info
    high = 985 if 9 <= g.time_info.month <= 16 else 1015  # the pressure it falls from
    diff = -2 if w.pressure > high else 2
    w.change += dice(g, 1, 4) * diff + dice(g, 2, 6) - dice(g, 2, 6)
    w.change = max(min(w.change, 12), -12)
    w.pressure += w.change
    w.pressure = max(min(w.pressure, 1040), 960)

    change = 0
    if w.sky == SKY_CLOUDLESS:
        if w.pressure < 990 or (w.pressure < 1010 and dice(g, 1, 4) == 1):
            change = 1
    elif w.sky == SKY_CLOUDY:
        if w.pressure < 970:
            change = 2
        elif w.pressure < 990:
            change = 2 if dice(g, 1, 4) == 1 else 0
        elif w.pressure > 1030 and dice(g, 1, 4) == 1:
            change = 3
    elif w.sky == SKY_RAINING:
        if w.pressure < 970:
            change = 4 if dice(g, 1, 4) == 1 else 0
        elif w.pressure > 1030 or (w.pressure > 1010 and dice(g, 1, 4) == 1):
            change = 5
    elif w.sky == SKY_LIGHTNING:
        if w.pressure > 1010 or (w.pressure > 990 and dice(g, 1, 4) == 1):
            change = 6
    else:
        w.sky = SKY_CLOUDLESS

    if change:
        text, sky = _SKY_CHANGES[change]
        send_to_outdoor(g, text)
        w.sky = sky

"""Telling others far off, as libs/dbat/src/systems/broadcast.cpp: those outside in a zone seeing someone fly by, those
who sense a power, and scouters picking one up."""

from __future__ import annotations

from dbat.commands.informative.rp import readIntro
from dbat.consts import CON_PLAYING, SKILL_SENSE, WEAR_EYE, extra_flag, player_flag, room_flag
from dbat.entities.accessors import char_get_admlevel, char_get_alignment, char_get_equipment, char_get_invis_level
from dbat.entities.character_utils import (
    char_get_skill,
    char_is_android,
    char_is_awake,
    char_is_outside,
    char_plr_flagged,
    get_i_name,
    getCurPL,
    getEffMaxPL,
    planet_check,
    read_sense_memory,
    room_planet_zenith,
    send_to_char,
    sense_location,
)
from dbat.entities.iterate import each_desc
from dbat.entities.object_utils import obj_extra_flagged
from dbat.entities.room_utils import room_flagged, room_get_zone
from dbat.net.output import write_to_output
from dbat.structs import GameWorld, char_data, obj_data, room_vnum, zone_data
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.stringutils import add_commas

__all__ = [
    "fly_zone",
    "send_to_scouter",
    "send_to_sense",
    "send_to_worlds",
]


def fly_zone(g: GameWorld, zone: zone_data, messg: str, ch: char_data) -> None:
    """Those awake and outside in the zone (but ch) see ch, as messg says."""
    if not messg:
        return

    for i in each_desc(g):
        tch = i.character
        if (
            not i.connected
            and tch is not None
            and char_is_awake(tch)
            and char_is_outside(g, tch)
            and tch.in_room is not None
            and room_get_zone(g, tch.in_room) is zone
            and tch is not ch
        ):
            if char_plr_flagged(tch, player_flag.disguised):
                write_to_output(g, i, str_format("A disguised figure {}", messg))
            else:
                write_to_output(
                    g, i, str_format("{}{} {}", "" if readIntro(tch, ch) == 1 else "A ", get_i_name(tch, ch), messg)
                )


def _stronger_or_weaker(g: GameWorld, ch: char_data, tch: char_data) -> str:
    pl, theirs = getCurPL(g, ch), getCurPL(g, tch)
    if pl > theirs * 10:
        return ", who is @Runbelievably stronger@Y than you"
    if pl > theirs * 5:
        return ", who is much @Rstronger@Y than you"
    if pl > theirs * 2:
        return ", who is more than twice as @Rstrong@Y as you"
    if pl > theirs:
        return ", who is somewhat @mstronger@Y than you"
    if pl * 10 < theirs:
        return ", who is @Munbelievably weaker@Y than you"
    if pl * 5 < theirs:
        return ", who is much @Mweaker@Y than you"
    if pl * 2 < theirs:
        return ", who is more than twice as @Mweak@Y as you"
    if pl < theirs:
        return ", who is somewhat @Wweaker@Y than you"
    return ", who is close to @Cequal@Y with you"


def _aura(ch: char_data) -> str:
    align = char_get_alignment(ch)
    if align >= 1000:
        return ", with a @wsaintly@Y aura,"
    if align >= 500:
        return ", with a very @Cgood@Y aura,"
    if align >= 200:
        return ", with a @cgood@Y aura,"
    if align > -100:
        return ", with a near @Wneutral@Y aura,"
    if align > -200:
        return ", with a sorta @revil@Y aura,"
    if align > -500:
        return ", with an @revil@Y aura,"
    if align > -900:
        return ", with a @rvery evil@Y aura,"
    return ", with a @rd@De@Wv@wil@Wi@Ds@rh@Y aura,"


def send_to_sense(g: GameWorld, type_: int, messg: str, ch: char_data) -> None:
    """Those who can sense, and are awake and elsewhere, feel ch's power: nearby in the zone (type 0), or anywhere on
    the planet (otherwise), as messg says."""
    if not messg:
        return

    for i in each_desc(g):
        if i.connected != CON_PLAYING:
            continue
        tch = nn(i.character)
        obj = char_get_equipment(tch, WEAR_EYE)
        if tch is ch:
            continue
        if not char_get_skill(tch, SKILL_SENSE):
            continue
        if (room_get_zone(g, ch.in_room) is not room_get_zone(g, tch.in_room) and type_ == 0) or not char_is_awake(tch):
            continue
        if room_flagged(g, ch.in_room, room_flag.ship):
            continue
        if obj is not None and type_ == 0:
            continue
        if char_is_android(ch):
            continue
        if ch.in_room == tch.in_room:
            continue
        if getCurPL(g, ch) < (getCurPL(g, tch) * 0.001) + 1:
            continue
        if type_ == 0:
            if getEffMaxPL(g, ch) > getEffMaxPL(g, tch):
                write_to_output(g, i, str_format("{} who is stronger than you. They are nearby.\r\n", messg))
            elif getEffMaxPL(g, ch) >= getEffMaxPL(g, tch) * 0.9:
                write_to_output(g, i, str_format("{} who is near your strength. They are nearby.\r\n", messg))
            elif getEffMaxPL(g, ch) >= getEffMaxPL(g, tch) * 0.6:
                write_to_output(g, i, str_format("{} who is a good bit weaker than you. They are nearby.\r\n", messg))
            elif getEffMaxPL(g, ch) >= getEffMaxPL(g, tch) * 0.4:
                write_to_output(g, i, str_format("{} who is a lot weaker than you. They are nearby.\r\n", messg))
            else:
                continue
            if readIntro(tch, ch) == 1:
                write_to_output(g, i, str_format("@YYou recognise this signal as @y{}@Y!@n\r\n", get_i_name(tch, ch)))
            elif read_sense_memory(g, ch, tch):
                write_to_output(g, i, "@YYou recognise this signal, but don't seem to know their name.@n\r\n")
        elif planet_check(g, ch, tch):
            blah = sense_location(g, ch)
            power = _stronger_or_weaker(g, ch, tch)
            align = _aura(ch)
            who = get_i_name(tch, ch) if readIntro(tch, ch) == 1 else "someone"
            if "land" in messg:
                write_to_output(
                    g,
                    i,
                    str_format(
                        "@YYou sense {}{}{} {}! They appear to have landed at...@G{}@n\r\n",
                        who,
                        power,
                        align,
                        messg,
                        blah,
                    ),
                )
            else:
                write_to_output(g, i, str_format("@YYou sense {}{}{} {}!@n\r\n", who, power, align, messg))


# The planets a scouter's signal doesn't leave: one on any of them is unseen from off it
_PLANET_FLAGS = (
    room_flag.earth,
    None,
    room_flag.frigid,
    room_flag.namek,
    room_flag.al,
    room_flag.vegeta,
    room_flag.konack,
    room_flag.neo,
    room_flag.yardrat,
    room_flag.kanassa,
    room_flag.arlia,
    room_flag.aether,
)  # None: zenith


def _off_planet(g: GameWorld, here: room_vnum | None, there: room_vnum | None) -> bool:
    for flag in _PLANET_FLAGS:
        if flag is None:
            if room_planet_zenith(g, here) and not room_planet_zenith(g, there):
                return True
        elif room_flagged(g, here, flag) and not room_flagged(g, there, flag):
            return True
    return False


def _hidden_power(g: GameWorld, obj: obj_data, ch: char_data) -> bool:
    """Whether ch's power is past what the scouter can read."""
    pl = getCurPL(g, ch)
    return (
        (obj_extra_flagged(obj, extra_flag.bscouter) and pl >= 150000)
        or (obj_extra_flagged(obj, extra_flag.mscouter) and pl >= 5000000)
        or (obj_extra_flagged(obj, extra_flag.ascouter) and pl >= 15000000)
    )


def send_to_scouter(g: GameWorld, messg: str, ch: char_data, num: int, type_: int) -> None:
    """Scouters on the planet pick up ch: nearby in the zone (type 0; rising if num is 1), anywhere (type 1), or with
    where ch is (type 2). Those that can't read so much power show question marks."""
    if not messg:
        return

    for i in each_desc(g):
        if i.connected != CON_PLAYING:
            continue
        tch = nn(i.character)
        obj = char_get_equipment(tch, WEAR_EYE)
        if tch is ch:
            continue
        if (room_get_zone(g, ch.in_room) is not room_get_zone(g, tch.in_room) and type_ == 0) or not char_is_awake(tch):
            continue
        if room_flagged(g, ch.in_room, room_flag.ship):
            continue
        if char_get_invis_level(g, ch) > char_get_admlevel(tch):
            continue
        if char_is_android(ch):
            continue
        if _off_planet(g, ch.in_room, tch.in_room):
            continue
        if obj is None:
            continue
        if ch.in_room == tch.in_room:
            continue
        hidden = _hidden_power(g, obj, ch)
        if type_ == 0:
            if num == 1:
                if hidden:
                    write_to_output(g, i, "@D[@GBlip@D]@r Rising Powerlevel Detected@D:@Y ??????????\r\n")
                else:
                    write_to_output(g, i, str_format("{}@n", messg))
            elif hidden:
                write_to_output(g, i, "@D[@GBlip@D]@r Nearby Powerlevel Detected@D:@Y ??????????\r\n")
            else:
                write_to_output(g, i, str_format("{}\r\n", messg))
        elif type_ == 1 and char_get_skill(tch, SKILL_SENSE) < 20:
            if hidden:
                write_to_output(g, i, str_format("@D[@GBlip@D]@w {}. @RPL@D:@Y ??????????\r\n", messg))
            else:
                write_to_output(
                    g, i, str_format("@D[Blip@D]@w {}. @RPL@D:@Y {}@n\r\n\r\n", messg, add_commas(getCurPL(g, ch)))
                )
        elif type_ == 2 and char_get_skill(tch, SKILL_SENSE) < 20:
            blah = sense_location(g, ch)
            if hidden:
                write_to_output(g, i, str_format("@D[@GBlip@D]@w {} at... @G{}. @RPL@D:@Y ??????????\r\n", messg, blah))
            else:
                write_to_output(
                    g,
                    i,
                    str_format(
                        "@D[Blip@D]@w {} at... @G{}. @RPL@D:@Y {}@n\r\n\r\n", messg, blah, add_commas(getCurPL(g, ch))
                    ),
                )


# The planets whose people feel a powerup on their own planet
_QUAKE_PLANETS = (
    room_flag.earth, room_flag.vegeta, None, room_flag.namek, room_flag.konack, room_flag.yardrat, room_flag.frigid,
    room_flag.kanassa, room_flag.arlia, room_flag.aether,
)  # fmt: skip


def send_to_worlds(g: GameWorld, ch: char_data) -> None:
    pl = getEffMaxPL(g, ch)
    if pl > 2000000000:
        message = "@RThe whole planet begins to quake violently as if the world is ending!@n\r\n"
    elif pl > 1000000000:
        message = "@RThe whole planet begins to quake violently with a thunderous roar!@n\r\n"
    elif pl > 500000000:
        message = "@RThe whole planet begins to quake violently!@n\r\n"
    elif pl > 100000000:
        message = "@RThe whole planet rumbles and shakes!@n\r\n"
    elif pl > 50000000:
        message = "@RThe whole planet rumbles faintly!@n\r\n"
    else:
        return

    for i in each_desc(g):
        if i.connected != CON_PLAYING:
            continue
        who = nn(i.character)
        for planet in _QUAKE_PLANETS:
            if planet is None:  # zenith, which is a room's planet some other way
                same = room_planet_zenith(g, who.in_room) and room_planet_zenith(g, ch.in_room)
            else:
                same = room_flagged(g, who.in_room, planet) and room_flagged(g, ch.in_room, planet)
            if same:
                send_to_char(g, who, message)
                break

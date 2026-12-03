"""Telling others far off, as libs/dbat/src/systems/broadcast.cpp: those outside in a zone seeing someone fly by, those
who sense a power, and scouters picking one up."""

from __future__ import annotations

from dbat.commands.informative.rp import readIntro
from dbat.consts import ConnectionState, ExtraFlag, PlayerFlag, RoomFlag, WearSlot
from dbat.entities import Character, Object, Zone
from dbat.entities.character_utils import (
    planet_check,
    room_planet_zenith,
)
from dbat.entities.flags import has_flag
from dbat.entities.room_utils import room_get_zone, room_of
from dbat.net.output import write_to_output
from dbat.races import Race
from dbat.skills import Skill
from dbat.structs import GameWorld, room_vnum
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.stringutils import add_commas

__all__ = [
    "fly_zone",
    "send_to_scouter",
    "send_to_sense",
    "send_to_worlds",
]


def fly_zone(g: GameWorld, zone: Zone, messg: str, ch: Character) -> None:
    """Those awake and outside in the zone (but ch) see ch, as messg says."""
    if not messg:
        return

    for i in g.each_connection():
        tch = i.character
        if (
            i.connected is ConnectionState.PLAYING
            and tch is not None
            and tch.is_awake()
            and tch.is_outside()
            and tch.in_room is not None
            and room_get_zone(g, tch.in_room) is zone
            and tch is not ch
        ):
            if has_flag(tch, PlayerFlag.DISGUISED):
                write_to_output(g, i, str_format("A disguised figure {}", messg))
            else:
                write_to_output(
                    g, i, str_format("{}{} {}", "" if readIntro(tch, ch) == 1 else "A ", tch.introduced_name(ch), messg)
                )


def _stronger_or_weaker(g: GameWorld, ch: Character, tch: Character) -> str:
    pl, theirs = ch.current_power_level(), tch.current_power_level()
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


def _aura(ch: Character) -> str:
    align = ch.alignment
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


def send_to_sense(g: GameWorld, type_: int, messg: str, ch: Character) -> None:
    """Those who can sense, and are awake and elsewhere, feel ch's power: nearby in the zone (type 0), or anywhere on
    the planet (otherwise), as messg says."""
    if not messg:
        return

    for i in g.each_connection():
        if i.connected != ConnectionState.PLAYING:
            continue
        tch = nn(i.character)
        obj = tch.equipment[WearSlot.EYE]
        if tch is ch:
            continue
        if not tch.skill(Skill.SENSE):
            continue
        if (room_get_zone(g, ch.in_room) is not room_get_zone(g, tch.in_room) and type_ == 0) or not tch.is_awake():
            continue
        if has_flag(room_of(g, ch.in_room), RoomFlag.SHIP):
            continue
        if obj is not None and type_ == 0:
            continue
        if ch.race is Race.ANDROID:
            continue
        if ch.in_room == tch.in_room:
            continue
        if ch.current_power_level() < (tch.current_power_level() * 0.001) + 1:
            continue
        if type_ == 0:
            if ch.effective_maximum_power_level() > tch.effective_maximum_power_level():
                write_to_output(g, i, str_format("{} who is stronger than you. They are nearby.\r\n", messg))
            elif ch.effective_maximum_power_level() >= tch.effective_maximum_power_level() * 0.9:
                write_to_output(g, i, str_format("{} who is near your strength. They are nearby.\r\n", messg))
            elif ch.effective_maximum_power_level() >= tch.effective_maximum_power_level() * 0.6:
                write_to_output(g, i, str_format("{} who is a good bit weaker than you. They are nearby.\r\n", messg))
            elif ch.effective_maximum_power_level() >= tch.effective_maximum_power_level() * 0.4:
                write_to_output(g, i, str_format("{} who is a lot weaker than you. They are nearby.\r\n", messg))
            else:
                continue
            if readIntro(tch, ch) == 1:
                write_to_output(
                    g, i, str_format("@YYou recognise this signal as @y{}@Y!@n\r\n", tch.introduced_name(ch))
                )
            elif ch.read_sense_memory(tch):
                write_to_output(g, i, "@YYou recognise this signal, but don't seem to know their name.@n\r\n")
        elif planet_check(g, ch, tch):
            blah = ch.sense_location()
            power = _stronger_or_weaker(g, ch, tch)
            align = _aura(ch)
            who = tch.introduced_name(ch) if readIntro(tch, ch) == 1 else "someone"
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
    RoomFlag.EARTH,
    None,
    RoomFlag.FRIGID,
    RoomFlag.NAMEK,
    RoomFlag.AL,
    RoomFlag.VEGETA,
    RoomFlag.KONACK,
    RoomFlag.NEO,
    RoomFlag.YARDRAT,
    RoomFlag.KANASSA,
    RoomFlag.ARLIA,
    RoomFlag.AETHER,
)  # None: zenith


def _off_planet(g: GameWorld, here: room_vnum | None, there: room_vnum | None) -> bool:
    for flag in _PLANET_FLAGS:
        if flag is None:
            if room_planet_zenith(g, here) and not room_planet_zenith(g, there):
                return True
        elif has_flag(room_of(g, here), flag) and not has_flag(room_of(g, there), flag):
            return True
    return False


def _hidden_power(g: GameWorld, obj: Object, ch: Character) -> bool:
    """Whether ch's power is past what the scouter can read."""
    pl = ch.current_power_level()
    return (
        (has_flag(obj, ExtraFlag.BSCOUTER) and pl >= 150000)
        or (has_flag(obj, ExtraFlag.MSCOUTER) and pl >= 5000000)
        or (has_flag(obj, ExtraFlag.ASCOUTER) and pl >= 15000000)
    )


def send_to_scouter(g: GameWorld, messg: str, ch: Character, num: int, type_: int) -> None:
    """Scouters on the planet pick up ch: nearby in the zone (type 0; rising if num is 1), anywhere (type 1), or with
    where ch is (type 2). Those that can't read so much power show question marks."""
    if not messg:
        return

    for i in g.each_connection():
        if i.connected != ConnectionState.PLAYING:
            continue
        tch = nn(i.character)
        obj = tch.equipment[WearSlot.EYE]
        if tch is ch:
            continue
        if (room_get_zone(g, ch.in_room) is not room_get_zone(g, tch.in_room) and type_ == 0) or not tch.is_awake():
            continue
        if has_flag(room_of(g, ch.in_room), RoomFlag.SHIP):
            continue
        if ch.invis_level > tch.admlevel:
            continue
        if ch.race is Race.ANDROID:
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
        elif type_ == 1 and tch.skill(Skill.SENSE) < 20:
            if hidden:
                write_to_output(g, i, str_format("@D[@GBlip@D]@w {}. @RPL@D:@Y ??????????\r\n", messg))
            else:
                write_to_output(
                    g,
                    i,
                    str_format("@D[Blip@D]@w {}. @RPL@D:@Y {}@n\r\n\r\n", messg, add_commas(ch.current_power_level())),
                )
        elif type_ == 2 and tch.skill(Skill.SENSE) < 20:
            blah = ch.sense_location()
            if hidden:
                write_to_output(g, i, str_format("@D[@GBlip@D]@w {} at... @G{}. @RPL@D:@Y ??????????\r\n", messg, blah))
            else:
                write_to_output(
                    g,
                    i,
                    str_format(
                        "@D[Blip@D]@w {} at... @G{}. @RPL@D:@Y {}@n\r\n\r\n",
                        messg,
                        blah,
                        add_commas(ch.current_power_level()),
                    ),
                )


# The planets whose people feel a powerup on their own planet
_QUAKE_PLANETS = (
    RoomFlag.EARTH, RoomFlag.VEGETA, None, RoomFlag.NAMEK, RoomFlag.KONACK, RoomFlag.YARDRAT, RoomFlag.FRIGID,
    RoomFlag.KANASSA, RoomFlag.ARLIA, RoomFlag.AETHER,
)  # fmt: skip


def send_to_worlds(g: GameWorld, ch: Character) -> None:
    pl = ch.effective_maximum_power_level()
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

    for i in g.each_connection():
        if i.connected != ConnectionState.PLAYING:
            continue
        who = nn(i.character)
        for planet in _QUAKE_PLANETS:
            if planet is None:  # zenith, which is a room's planet some other way
                same = room_planet_zenith(g, who.in_room) and room_planet_zenith(g, ch.in_room)
            else:
                same = has_flag(room_of(g, who.in_room), planet) and has_flag(room_of(g, ch.in_room), planet)
            if same:
                who.send(message)
                break

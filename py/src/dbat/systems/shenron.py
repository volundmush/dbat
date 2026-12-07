"""Shenron's time in the world (dragonballs.cpp's wishSYS()), the heartbeat's each second: arriving with the
dragon balls' glow, speaking, and leaving when his time runs out or both wishes are made; or, wished on too selfishly,
breaking into the seven shadow dragons, scattered over the planets. Summoning him, and the wishes, are the commands'
(commands/other/dragonballs.py)."""

from __future__ import annotations

from dbat.consts import (
    SHADOW_DRAGON1_VNUM,
    SHADOW_DRAGON2_VNUM,
    SHADOW_DRAGON3_VNUM,
    SHADOW_DRAGON4_VNUM,
    SHADOW_DRAGON5_VNUM,
    SHADOW_DRAGON6_VNUM,
    SHADOW_DRAGON7_VNUM,
    RoomFlag,
)
from dbat.entities.flags import has_flag
from dbat.entities.relocate import char_to_room
from dbat.storage.etc import save_time
from dbat.structs import GameWorld, room_vnum
from dbat.util.log import mud_log
from dbat.util.rng import rand_number
from dbat.vnum import mob_vnum

__all__ = ["load_shadow_dragons", "shenron_tick"]


_DRAGONS = (
    ("SHADOW_DRAGON1", SHADOW_DRAGON1_VNUM),
    ("SHADOW_DRAGON2", SHADOW_DRAGON2_VNUM),
    ("SHADOW_DRAGON3", SHADOW_DRAGON3_VNUM),
    ("SHADOW_DRAGON4", SHADOW_DRAGON4_VNUM),
    ("SHADOW_DRAGON5", SHADOW_DRAGON5_VNUM),
    ("SHADOW_DRAGON6", SHADOW_DRAGON6_VNUM),
    ("SHADOW_DRAGON7", SHADOW_DRAGON7_VNUM),
)


def _load_shadow_dragon(g: GameWorld, field: str, vnum: mob_vnum) -> None:
    """The dragon back in the room it was saved in (the GameWorld field named). A dragon saved as being somewhere,
    when it or that room no longer exists, is forgotten."""
    room = getattr(g, field)
    if room is None or room.value <= 0:
        return
    if g.mob_proto(vnum) is None or g.room(room) is None:
        mud_log("SYSERR: Can't put shadow dragon (mob {:d}) back in room {:d}: one of them doesn't exist.", vnum, room)
        setattr(g, field, None)
        return
    char_to_room(g.read_mobile(vnum), room)


def load_shadow_dragons(g: GameWorld) -> None:
    for place, vnum in _DRAGONS:
        _load_shadow_dragon(g, place, vnum)
    save_time(g, g.time_info)


# Shenron's coming and going, by the count of seconds left in his summoning
_SHENRON_ROOM = {
    300: "@WThe dragon balls on the ground begin to glow yellow in slow pulses.@n\r\n",
    295: "@WSuddenly lightning shoots into the sky, twisting about as a roar can be heard for miles!@n\r\n",
    290: "@WThe lightning takes shape and slowly the Eternal Dragon, Shenron, can be made out from the glow!@n\r\n",
    280: "@WThe glow around Shenron becomes subdued as the Eternal Dragon coils so that his head "
    "is looking down on the dragon balls!@n\r\n",
    275: "@wShenron says, '@CWho summoned me? I will grant you any two wishes that are within my power.@w'@n\r\n",
    180: "@wShenron says, '@CMake your wish already, you only have 3 minutes remaining.@w'@n\r\n",
    120: "@wShenron says, '@CMake your wish. I am losing patience, you only have 2 minutes left.@w'@n\r\n",
    60: "@wShenron says, '@CMake your wish now! You only have 1 minute left.@w'@n\r\n",
    0: "Shenron growls and disappears with a blinding flash that is absorbed into the dragon "
    "balls. The glowing dragon balls then float high into the sky, splitting into several "
    "directions and streaking across the sky!@n\r\n",
}
_SHENRON_SKY = {
    300: "@DThe sky begins to grow dark and cloudy suddenly.@n\r\n",
    295: "@DThe sky flashes with lightning.@n\r\n",
    285: "@DThe lightning stops suddenly, but the sky remains mostly dark.@n\r\n",
    0: "@DThe sky grows brighter again as the clouds disappear magicly.@n\r\n",
}
# Where the shadow dragons may scatter to
_SCATTER_PLANETS = (
    RoomFlag.EARTH,
    RoomFlag.VEGETA,
    RoomFlag.FRIGID,
    RoomFlag.AETHER,
    RoomFlag.NAMEK,
    RoomFlag.KONACK,
    RoomFlag.YARDRAT,
)


def shenron_tick(g: GameWorld) -> None:
    """Each second: Shenron arriving, speaking and leaving as his time runs; or, wished on too selfishly, breaking into
    the seven shadow dragons, scattered over the planets."""
    if not g.SHENRON:
        return
    if g.SELFISHMETER < 10:
        count = g.DRAGONC
        if count in _SHENRON_ROOM:
            g.send_to_room(g.DRAGONR, _SHENRON_ROOM[count])
        if count in _SHENRON_SKY:
            g.send_to_planet(0, RoomFlag.EARTH, _SHENRON_SKY[count])
        if count == 290:
            dragon = g.characters.find(g.EDRAGON_uid)
            if dragon is not None:
                dragon.leave()
                char_to_room(dragon, g.DRAGONR)
        elif count == 0:
            dragon = g.characters.find(g.EDRAGON_uid)
            if dragon is not None:
                dragon.extract()
            g.SHENRON = False
        g.DRAGONC -= 1
        if count == 0:
            save_time(g, g.time_info)
        if g.WISH[0] == 1 and g.WISH[1] == 1:
            g.DRAGONC = 0
            g.WISH[0] = 0
            g.WISH[1] = 0
        return

    g.send_to_room(
        g.DRAGONR,
        "@RThe dragon balls suddenly begin to crack and darkness begins to pour out through the "
        "cracks! Shenron begins to turn pitch black slowly as the darkness escapes. Suddenly "
        "Shenron explodes out into the distance in seven parts. Each part taking a dragon ball "
        "with it!@n\r\n",
    )
    num = room_vnum(rand_number(g, 200, 20000))
    g.DRAGONC = 0
    g.WISH[0] = 0
    g.WISH[1] = 0
    place = 0
    while place < len(_DRAGONS):
        if g.room(num) is not None and any(has_flag(g.room(num), flag) for flag in _SCATTER_PLANETS):
            setattr(g, _DRAGONS[place][0], num)
            place += 1
        num = room_vnum(rand_number(g, 200, 20000))
        save_time(g, g.time_info)
    for field_, vnum in _DRAGONS:
        char_to_room(g.read_mobile(vnum), getattr(g, field_))
    dragon = g.characters.find(g.EDRAGON_uid)
    if dragon is not None:
        dragon.extract()
    g.SHENRON = False
    g.DRAGONC = 0

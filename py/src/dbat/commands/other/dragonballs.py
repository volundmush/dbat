"""The dragon balls, as libs/dbat/src/commands/other/dragonballs.cpp: so far putting the shadow dragons back at boot.
(The wishes and the dragon's summoning are P5.)"""

from __future__ import annotations

from dbat.consts import (
    SHADOW_DRAGON1_VNUM,
    SHADOW_DRAGON2_VNUM,
    SHADOW_DRAGON3_VNUM,
    SHADOW_DRAGON4_VNUM,
    SHADOW_DRAGON5_VNUM,
    SHADOW_DRAGON6_VNUM,
    SHADOW_DRAGON7_VNUM,
)
from dbat.db.etc.time_file import save_mud_time
from dbat.entities.character_utils import mob_proto_of
from dbat.entities.characters import read_mobile
from dbat.entities.relocate import char_to_room
from dbat.entities.room_utils import room_of
from dbat.structs import GameWorld, char_data
from dbat.util.log import mud_log
from dbat.vnum import mob_vnum

__all__ = ["load_shadow_dragons"]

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
    if mob_proto_of(g, vnum) is None or room_of(g, room) is None:
        mud_log("SYSERR: Can't put shadow dragon (mob {:d}) back in room {:d}: one of them doesn't exist.", vnum, room)
        setattr(g, field, None)
        return
    char_to_room(g, read_mobile(g, vnum), room)


def load_shadow_dragons(g: GameWorld) -> None:
    for field, vnum in _DRAGONS:
        _load_shadow_dragon(g, field, vnum)
    save_mud_time(g, g.time_info)


def shenron_hears(g: GameWorld, ch: char_data, text: str) -> bool:
    """Whether what ch said goes on to be heard as speech: Shenron, summoned where ch is, takes a wish naming someone
    (quirk: then nothing else hears it, not even the speech triggers). The wishes themselves are P5f."""
    from dbat.consts import CON_PLAYING
    from dbat.entities.accessors import char_by_id
    from dbat.entities.character_utils import char_get_name
    from dbat.entities.iterate import each_desc

    if not g.SHENRON or ch.in_room != g.DRAGONR:
        return True
    dragon = char_by_id(g, g.EDRAGON_uid)
    if dragon is None or dragon.in_room != g.DRAGONR or "wish" not in text:
        return True
    named: list[char_data] = []
    for d in each_desc(g):
        if d.connected != CON_PLAYING or d.character is None or char_get_name(d.character) not in text:
            continue
        named.append(d.character)
    if not named and "myself" in text:
        named.append(ch)
    if not named:
        return False
    raise NotImplementedError("Shenron granting a wish (dragonballs.cpp's WISHES): P5f")

"""The editors' shared helpers, as libs/dbat/src/olc/genolc.cpp: so far what the savers use."""

from __future__ import annotations

from dbat.consts import ADMLVL_BUILDER, ADMLVL_GRGOD
from dbat.structs import GameWorld, char_data, save_list_data, zone_data
from dbat.util.log import mud_log
from dbat.vnum import raw_or_none, zone_vnum

__all__ = [
    "can_edit_zone",
    "flag_letters",
    "genolc_zone_bottom",
    "in_save_list",
    "npc_msg_format_problem",
    "remove_from_save_list",
]

_LETTERS = "abcdefghijklmnopqrstuvwxyzABCDEF"


def flag_letters(bits: int) -> str:
    """A flags word as the files write it: a letter per bit (a-z, then A-F), or "0" for none."""
    out = "".join(c for i, c in enumerate(_LETTERS) if bits & (1 << i))
    return out or "0"


def genolc_zone_bottom(g: GameWorld, zone: zone_data) -> int:
    return zone.bot


def _listed(g: GameWorld, zone: zone_vnum | None, type_: int) -> save_list_data | None:
    for item in g.save_list:
        if item.zone == zone and item.type == type_:
            return item
    return None


def in_save_list(g: GameWorld, zone: zone_vnum | None, type_: int) -> bool:
    return _listed(g, zone, type_) is not None


def remove_from_save_list(g: GameWorld, zone: zone_vnum | None, type_: int) -> bool:
    item = _listed(g, zone, type_)
    if item is None:
        mud_log("SYSERR: remove_from_save_list: Saved item not found. ({:d}/{:d})", raw_or_none(zone), type_)
        return False
    g.save_list.remove(item)
    return True


def npc_msg_format_problem(msg: str, allow_int: bool) -> str | None:
    """What's wrong with msg as a format for npc_message(): one %s, and (if allow_int) one %d after it, and %%; None
    if nothing is."""
    ss = ds = 0
    i = 0
    while i < len(msg):
        if msg[i] != "%":
            i += 1
            continue
        i += 1
        if i == len(msg):
            return "a '%' at the very end"
        if msg[i] == "s":
            ss += 1
        elif msg[i] == "d" and allow_int:
            if ss == 0:
                return "%d before %s"
            ds += 1
        elif msg[i] != "%":
            return f"invalid format '%{msg[i]}'"
        i += 1
    if ss > 1:
        return "more than one %s"
    if ds > 1:
        return "more than one %d"
    return None


def can_edit_zone(g: GameWorld, ch: char_data, rnum: zone_data | None) -> bool:
    """(oasis.cpp) Whether ch may edit the zone: a high enough admin, one of its builders, or its assigned builder."""
    from dbat.entities.accessors import char_get_olc_zone
    from dbat.entities.character_utils import char_get_name, char_is_npc
    from dbat.systems.search import is_name

    # no access if called with bad arguments
    if ch.desc is None or char_is_npc(ch) or rnum is None:
        return False
    # always access if ch is high enough level
    if ch.admlevel >= ADMLVL_GRGOD:
        return True
    # always access if a player helped build the zone in the first place
    if is_name(char_get_name(ch), rnum.builders):
        return True
    zone = char_get_olc_zone(g, ch)
    # no access if you haven't been assigned a zone
    if zone is None:
        return False
    # no access if you're not at least LVL_BUILDER
    if ch.admlevel < ADMLVL_BUILDER:
        return False
    # always access if you're assigned to this zone
    return g.zones.find(zone) is rnum

"""The editors' shared helpers, as libs/dbat/src/olc/genolc.cpp: so far what the savers use."""

from __future__ import annotations

from dbat.structs import GameWorld, save_list_data, zone_data
from dbat.util.log import mud_log
from dbat.vnum import raw_or_none, zone_vnum

__all__ = ["flag_letters", "genolc_zone_bottom", "in_save_list", "npc_msg_format_problem", "remove_from_save_list"]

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

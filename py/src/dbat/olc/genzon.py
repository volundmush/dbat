"""Zones in the editors, as libs/dbat/src/olc/genzon.cpp: so far what the savers use."""

from __future__ import annotations

from dbat.consts import (
    ADMLVL_IMPL,
    GLD_PREFIX,
    LOG_BRF,
    MOB_PREFIX,
    OBJ_PREFIX,
    SHP_PREFIX,
    TRG_PREFIX,
    WLD_PREFIX,
    ZON_PREFIX,
)
from dbat.io.load_error import load_error
from dbat.io.reader import scan_ints, text_reader
from dbat.io.writer import text_writer
from dbat.structs import GameWorld, zone_data
from dbat.util.log import mudlog
from dbat.vnum import raw_or_none, vnum, zone_vnum

__all__ = ["create_world_index", "find_zone_by_thing"]

_PREFIXES = {
    "z": ZON_PREFIX,
    "w": WLD_PREFIX,
    "o": OBJ_PREFIX,
    "m": MOB_PREFIX,
    "s": SHP_PREFIX,
    "t": TRG_PREFIX,
    "g": GLD_PREFIX,
}


def create_world_index(g: GameWorld, znum: zone_vnum, type_: str) -> None:
    """Adds <znum>.<type> to its kind's index, in order, if it isn't there."""
    prefix = _PREFIXES.get(type_[:1])
    if prefix is None:
        return  # caller messed up
    old_name = f"{prefix}/index"
    try:
        oldfile = text_reader.open(old_name)
    except load_error:
        mudlog(g, LOG_BRF, ADMLVL_IMPL, True, "SYSERR: OLC: Failed to open {}.", old_name)
        return
    newfile = text_writer(old_name)
    # Index contents must be in order: search through the old file for the right place, insert the new file, then
    # copy the rest over.
    entry = f"{znum.value:d}.{type_}"
    found = False
    num = [0]  # a line that isn't a number keeps the last one's
    while (line := oldfile.line()) is not None:
        if line[:1] == "$":
            newfile.write(entry + "\n$\n" if not found else "$\n")
            break
        if not found:
            scan_ints(line, num)
            if num[0] == znum.value:
                found = True
            elif num[0] > znum.value:
                found = True
                newfile.write(f"{entry}\n")
        newfile.write(f"{line}\n")
    newfile.commit()  # out with the old, in with the new


def find_zone_by_thing(g: GameWorld, vnum: int | vnum | None) -> zone_data | None:
    """The first zone, in vnum order, whose range holds vnum (a room's, an object's or a mob's); None for none."""
    n = raw_or_none(vnum) if not isinstance(vnum, int) else vnum
    for _, zone in g.zones.visit():  # no snapshot: nothing changes the zones meanwhile
        if zone.bot <= n <= zone.top:
            return zone
    return None

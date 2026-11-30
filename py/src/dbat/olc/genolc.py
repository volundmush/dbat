"""The editors' shared helpers, as libs/dbat/src/olc/genolc.cpp: so far what the savers use."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable, Sequence

from dbat.consts import (
    ADMLVL_BUILDER,
    ADMLVL_GRGOD,
    AEDIT_PERMISSION,
    HEDIT_PERMISSION,
    SL_ACT,
    SL_CFG,
    SL_GLD,
    SL_HLP,
    SL_MAX,
    SL_MOB,
    SL_OBJ,
    SL_SHP,
    SL_WLD,
    SL_ZON,
)
from dbat.entities import Character, Zone
from dbat.entities.character_utils import find_zone, send_to_char
from dbat.net.output import write_to_output
from dbat.structs import GameWorld, descriptor_data, save_list_data
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log
from dbat.vnum import raw_or_none, zone_vnum

__all__ = [
    "add_to_save_list",
    "can_edit_zone",
    "do_show_save_list",
    "flag_letters",
    "genolc_zone_bottom",
    "in_save_list",
    "npc_msg_format_problem",
    "olc_list_columns",
    "remove_from_save_list",
    "save_all",
    "text_or_undefined",
]

_LETTERS = "abcdefghijklmnopqrstuvwxyzABCDEF"


def flag_letters(bits: int) -> str:
    """A flags word as the files write it: a letter per bit (a-z, then A-F), or "0" for none."""
    out = "".join(c for i, c in enumerate(_LETTERS) if bits & (1 << i))
    return out or "0"


def genolc_zone_bottom(g: GameWorld, zone: Zone) -> int:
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


def can_edit_zone(g: GameWorld, ch: Character, rnum: Zone | None) -> bool:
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


def text_or_undefined(text: str) -> str:
    return text if text else "undefined"


def _save_types() -> dict[int, tuple[Callable[[GameWorld, Zone | None], bool] | None, str]]:
    """Each kind of save, by its SL_ number: (what writes it, if anything can, and what it's called)."""
    from dbat.db.world.guilds import save_guilds
    from dbat.db.world.mobiles import save_mobiles
    from dbat.db.world.objects import save_objects
    from dbat.db.world.rooms import save_rooms
    from dbat.db.world.shops import save_shops
    from dbat.db.world.zones import save_zone
    from dbat.olc.cedit import save_config

    return {
        SL_MOB: (save_mobiles, "mobile"),
        SL_OBJ: (save_objects, "object"),
        SL_SHP: (save_shops, "shop"),
        SL_WLD: (save_rooms, "room"),
        SL_ZON: (save_zone, "zone"),
        SL_CFG: (save_config, "config"),
        SL_GLD: (save_guilds, "guild"),
        SL_ACT: (None, "social"),
        SL_HLP: (None, "help"),
    }


def save_all(g: GameWorld) -> bool:
    """Writes out everything listed as unsaved. Original use: to be called at shutdown time."""
    types = _save_types()
    # each save takes its zone and kind off the list, newest first
    while g.save_list:
        item = g.save_list[-1]
        if item.type < 0 or item.type > SL_MAX:
            if item.type == SL_ACT:
                mud_log("Actions not saved - can not autosave. Use 'aedit save'.")
            elif item.type == SL_HLP:
                mud_log("Help not saved - can not autosave. Use 'hedit save'.")
            else:
                mud_log("SYSERR: GenOLC: Invalid save type {:d} in save list.\n", item.type)
            g.save_list.pop()  # it can't be saved from here
        elif not nn(types[item.type][0])(g, find_zone(g, item.zone)):
            g.save_list.pop()  # Fatal error, skip this one.
    return True


def add_to_save_list(g: GameWorld, zone: zone_vnum | None, type_: int) -> bool:
    if type_ == SL_CFG:
        return False
    if (zone is None or find_zone(g, zone) is None) and zone != AEDIT_PERMISSION and zone != HEDIT_PERMISSION:
        mud_log("SYSERR: add_to_save_list: Invalid zone number passed. ({:d})", raw_or_none(zone))
        return False
    if in_save_list(g, zone, type_):
        return False
    g.save_list.append(save_list_data(zone=nn(zone), type=type_))  # has one: checked above
    return True


def do_show_save_list(g: GameWorld, ch: Character, argument: str, cmd: int, subcmd: int) -> None:
    if not g.save_list:
        send_to_char(g, ch, "All world files are up to date.\r\n")
        return
    send_to_char(g, ch, "The following files need saving:\r\n")
    types = _save_types()
    for item in reversed(g.save_list):  # newest first
        if item.type != SL_CFG:
            send_to_char(g, ch, " - {} data for zone {:d}.\r\n", types[item.type][1], item.zone)
        else:
            send_to_char(g, ch, " - Game configuration data.\r\n")


def olc_list_columns(g: GameWorld, d: descriptor_data, names: Sequence[str], count: int, first_number: int, gap: str,
                     columns: int) -> None:  # fmt: skip
    """A numbered menu of names, `columns` to a line: "@g%2d@n) %-20.20s" then gap after each name. Numbering starts at
    first_number."""
    for i in range(count):  # quirk: one past the end, as some menus ask, is the "\n" that once ended names
        write_to_output(g, d, str_format("@g{:>2d}@n) {:<20.20}{}{}", i + first_number, names[i] if i < len(names) else "\n",
                                         gap, "\r\n" if not (i + 1) % columns else ""))  # fmt: skip

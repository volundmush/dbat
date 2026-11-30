"""Generic OLC library, mobiles, as libs/dbat/src/olc/genmob.cpp: putting an edited mobile prototype into the world
(and its strings into every copy of it in the game), deleting one, and freeing an editor's copy. (Saving them is
db/world/mobiles.py's.)"""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dbat.consts import NO_ARG, SL_GLD, SL_MOB, SL_SHP, SL_ZON
from dbat.db.world.mobiles import check_mobile_strings
from dbat.dg.dg_handler import extract_script
from dbat.entities import Character, MobPrototype, MobTemplate
from dbat.entities.accessors import (
    char_get_alias,
    char_get_ddesc,
    char_get_ldesc,
    char_get_sdesc,
    char_set_alias,
    char_set_ddesc,
    char_set_ldesc,
    char_set_sdesc,
    guild_get_gm,
    guild_get_vnum,
    guild_set_gm,
    shop_get_keeper,
    shop_get_vnum,
    shop_set_keeper,
)
from dbat.entities.affect import affect_remove
from dbat.entities.character_utils import char_get_mob_vnum, mob_proto_of
from dbat.entities.characters import char_assign
from dbat.entities.extract import extract_char
from dbat.entities.iterate import each_char
from dbat.entities.zone_utils import zone_get_cmd
from dbat.olc.genolc import add_to_save_list
from dbat.olc.genzon import find_zone_by_thing
from dbat.structs import Char, GameWorld, mob_vnum, zone_vnum
from dbat.util.asserts import nn
from dbat.util.log import mud_log
from dbat.vnum import raw_or_none

__all__ = ["add_mobile", "copy_mobile", "delete_mobile", "free_mobile"]


def add_mobile(g: GameWorld, mob: Character, vnum: mob_vnum) -> mob_vnum:
    rnum = vnum
    proto = mob_proto_of(g, rnum)
    if proto is not None:
        # Copy over the mobile.
        copy_mobile(g, proto, mob)
        proto.nr = rnum  # medit's copy option can bring another mob's number
        # Now give all existing mobiles its strings.
        for live_mob in each_char(g):
            if rnum == live_mob.nr:
                _update_mobile_strings(live_mob, proto)
        add_to_save_list(g, nn(find_zone_by_thing(g, vnum.value)).number, SL_MOB)
        mud_log("GenOLC: add_mobile: Updated existing mobile #{:d}.", vnum)
        return rnum

    proto = g.mob_prototypes.emplace(vnum)
    proto.copy_template(mob)
    proto.nr = vnum
    proto.number = 0
    proto.func = None
    mud_log("GenOLC: add_mobile: Added mobile {:d} at index #{:d}.", vnum, vnum)
    add_to_save_list(g, nn(find_zone_by_thing(g, vnum.value)).number, SL_MOB)
    return vnum


def copy_mobile(g: GameWorld, to: Character | MobPrototype, frm: Character | MobPrototype) -> bool:
    """*to = *frm. Into a prototype goes the template part; from one, a character gets the template and a fresh
    character's other fields, as the prototype's were; character to character, all."""
    check_mobile_strings(g, frm)
    if isinstance(to, MobPrototype):
        to.copy_template(frm)
    elif isinstance(frm, MobPrototype):
        to.from_prototype(frm)
    else:
        char_assign(to, frm)
    return True


def _extract_mobile_all(g: GameWorld, vnum: mob_vnum) -> None:
    for ch in list(each_char(g)):
        if char_get_mob_vnum(g, ch) == vnum:
            extract_char(g, ch)


def delete_mobile(g: GameWorld, asked: mob_vnum | None) -> mob_vnum | None:
    if mob_proto_of(g, asked) is None:
        mud_log("SYSERR: GenOLC: delete_mobile: Invalid rnum {:d}.", raw_or_none(asked))
        return None
    refpt = vnum = nn(asked)
    _extract_mobile_all(g, vnum)
    add_to_save_list(g, nn(find_zone_by_thing(g, vnum.value)).number, SL_MOB)

    # Update zone table.
    star = Char.of("*")
    for zone in g.zones.all():
        changed = False
        cmd_no = 0
        while chr((cmd := zone_get_cmd(g, zone, cmd_no)).command.code) != "S":
            if chr(cmd.command.code) == "M" and mob_vnum(cmd.arg1) == refpt:
                cmd.command = star
                cmd.arg1 = NO_ARG
                changed = True
            cmd_no += 1
        if changed:
            add_to_save_list(g, zone.number, SL_ZON)

    last_saved_zone: zone_vnum | None = None
    # Update shop keepers.
    for shop in g.shops.all():
        zvnum = nn(find_zone_by_thing(g, shop_get_vnum(shop).value)).number
        # Find the shop for this keeper and reset it's keeper to -1 to keep the shop so it could be assigned to someone else
        if shop_get_keeper(shop) == refpt:
            shop_set_keeper(shop, None)
            if zvnum != last_saved_zone:
                add_to_save_list(g, zvnum, SL_SHP)
                last_saved_zone = zvnum

    last_saved_zone = None
    # Update guild masters
    for guild in g.guilds.all():
        if guild_get_gm(guild) == refpt:
            guild_set_gm(guild, None)
            zvnum = nn(find_zone_by_thing(g, guild_get_vnum(guild).value)).number
            if zvnum != last_saved_zone:
                add_to_save_list(g, zvnum, SL_GLD)
                last_saved_zone = zvnum

    # Copies still being extracted own everything they hold, so the prototype can go now.
    g.mob_prototypes.take(refpt)
    return refpt


def _update_mobile_strings(t: Character, f: MobTemplate) -> None:
    if f.name:
        char_set_alias(t, char_get_alias(f))
    if char_get_sdesc(f):
        char_set_sdesc(t, char_get_sdesc(f))
    if char_get_ldesc(f):
        char_set_ldesc(t, char_get_ldesc(f))
    if char_get_ddesc(f):
        char_set_ddesc(t, char_get_ddesc(f))


def free_mobile(g: GameWorld, mob: Character | None) -> bool:
    """Free a mobile structure that has been edited."""
    if mob is None:
        return False
    while mob.affected:
        affect_remove(g, mob, mob.affected[0])
    # free any assigned scripts
    if mob.script is not None:
        extract_script(g, mob)
    return True

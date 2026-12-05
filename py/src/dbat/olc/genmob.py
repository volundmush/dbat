"""Generic OLC library, mobiles, as libs/dbat/src/olc/genmob.cpp: putting an edited mobile prototype into the world
(and its strings into every copy of it in the game), deleting one, and freeing an editor's copy. (Saving them is
dbat.storage.world's.)"""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dbat.consts import NO_ARG, AdminLevel, LogLevel, SaveKind
from dbat.entities import Character, MobPrototype, MobTemplate
from dbat.entities.characters import char_assign
from dbat.olc.genolc import add_to_save_list
from dbat.structs import Char, GameWorld, mob_vnum, zone_vnum
from dbat.util.asserts import nn
from dbat.util.log import mud_log, mudlog
from dbat.vnum import raw_or_none

__all__ = ["add_mobile", "check_mobile_strings", "copy_mobile", "delete_mobile", "free_mobile"]


def check_mobile_strings(mob: MobTemplate) -> None:
    """A prototype with an empty string gets "An undefined string." in its place, logged."""
    g = mob.world
    index = g.mob_proto(mob.nr)
    assert index is not None
    for field, what in (
        ("long_descr", "long description"),
        ("description", "detailed description"),
        ("name", "alias list"),
        ("short_descr", "short description"),
    ):
        if not getattr(mob, field):
            mudlog(g, LogLevel.BRIEF, AdminLevel.GOD, True, "GenOLC: Mob #{:d} has an invalid {}.", index.vnum, what)
            setattr(mob, field, "An undefined string.")


def add_mobile(mob: Character, vnum: mob_vnum) -> mob_vnum:
    g = mob.world
    rnum = vnum
    proto = g.mob_proto(rnum)
    if proto is not None:
        # Copy over the mobile.
        copy_mobile(proto, mob)
        proto.nr = rnum  # medit's copy option can bring another mob's number
        # Now give all existing mobiles its strings.
        for live_mob in g.each_character():
            if rnum == live_mob.nr:
                _update_mobile_strings(live_mob, proto)
        add_to_save_list(g, nn(g.zone_holding(vnum.value)).number, SaveKind.MOB)
        mud_log("GenOLC: add_mobile: Updated existing mobile #{:d}.", vnum)
        return rnum

    proto = g.mob_prototypes.emplace(vnum)
    proto.copy_template(mob)
    proto.nr = vnum
    proto.number = 0
    proto.func = None
    mud_log("GenOLC: add_mobile: Added mobile {:d} at index #{:d}.", vnum, vnum)
    add_to_save_list(g, nn(g.zone_holding(vnum.value)).number, SaveKind.MOB)
    return vnum


def copy_mobile(to: Character | MobPrototype, frm: Character | MobPrototype) -> bool:
    """*to = *frm. Into a prototype goes the template part; from one, a character gets the template and a fresh
    character's other fields, as the prototype's were; character to character, all."""
    check_mobile_strings(frm)
    if isinstance(to, MobPrototype):
        to.copy_template(frm)
    elif isinstance(frm, MobPrototype):
        to.from_prototype(frm)
    else:
        char_assign(to, frm)
    return True


def _extract_mobile_all(g: GameWorld, vnum: mob_vnum) -> None:
    for ch in list(g.each_character()):
        if ch.mob_vnum() == vnum:
            ch.extract()


def delete_mobile(g: GameWorld, asked: mob_vnum | None) -> mob_vnum | None:
    if g.mob_proto(asked) is None:
        mud_log("SYSERR: GenOLC: delete_mobile: Invalid rnum {:d}.", raw_or_none(asked))
        return None
    refpt = vnum = nn(asked)
    _extract_mobile_all(g, vnum)
    add_to_save_list(g, nn(g.zone_holding(vnum.value)).number, SaveKind.MOB)

    # Update zone table.
    star = Char.of("*")
    for zone in g.zones.all():
        changed = False
        cmd_no = 0
        while chr((cmd := zone.cmd[cmd_no]).command.code) != "S":
            if chr(cmd.command.code) == "M" and mob_vnum(cmd.arg1) == refpt:
                cmd.command = star
                cmd.arg1 = NO_ARG
                changed = True
            cmd_no += 1
        if changed:
            add_to_save_list(g, zone.number, SaveKind.ZON)

    last_saved_zone: zone_vnum | None = None
    # Update shop keepers.
    for shop in g.shops.all():
        zvnum = nn(g.zone_holding(shop.vnum.value)).number
        # Find the shop for this keeper and reset it's keeper to -1 to keep the shop so it could be assigned to someone else
        if shop.keeper == refpt:
            shop.keeper = None
            if zvnum != last_saved_zone:
                add_to_save_list(g, zvnum, SaveKind.SHP)
                last_saved_zone = zvnum

    last_saved_zone = None
    # Update guild masters
    for guild in g.guilds.all():
        if guild.gm == refpt:
            guild.gm = None
            zvnum = nn(g.zone_holding(guild.vnum.value)).number
            if zvnum != last_saved_zone:
                add_to_save_list(g, zvnum, SaveKind.GLD)
                last_saved_zone = zvnum

    # Copies still being extracted own everything they hold, so the prototype can go now.
    g.mob_prototypes.take(refpt)
    return refpt


def _update_mobile_strings(t: Character, f: MobTemplate) -> None:
    if f.name:
        t.name = f.name
    if f.short_descr:
        t.short_descr = f.short_descr
    if f.long_descr:
        t.long_descr = f.long_descr
    if f.description:
        t.description = f.description


def free_mobile(mob: Character | None) -> bool:
    """Free a mobile structure that has been edited."""
    if mob is None:
        return False
    while mob.affected:
        mob.remove_affect(mob.affected[0])
    # free any assigned scripts
    mob.scripts.extract()
    return True

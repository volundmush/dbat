"""Script commands that make and unmake things: load and purge (one command for every kind), and mtransform,
otransform, mjunk and odupe (dg_mobcmd.cpp, dg_objcmd.cpp and dg_wldcmd.cpp)."""

from __future__ import annotations

from dbat.commands.command import ported
from dbat.consts import ITEM_CONTAINER, NUM_WEARS, ExtraFlag, WearFlag, find_dots
from dbat.dg.commands.runner import AnyRunner, MobRunner, ObjectRunner, mob_cmd_allowed
from dbat.dg.uids import can_wear_on_pos, wear_position
from dbat.entities import Character, Object
from dbat.entities.flags import set_flag
from dbat.entities.iterate import room_contents, room_people
from dbat.entities.room_utils import room_of
from dbat.structs import GameWorld
from dbat.systems.search import get_obj_in_list_vis, get_obj_pos_in_equip_vis, isname, search_target
from dbat.util.args import skip_spaces, take_arg
from dbat.util.ctype import is_digit
from dbat.util.formatting import str_format
from dbat.util.stringutils import is_abbrev, is_number, parse_int
from dbat.vnum import mob_vnum, obj_vnum, room_vnum

__all__ = ["do_mjunk", "do_mload", "do_mpurge", "do_mtransform", "dupe", "load", "otransform", "purge"]


def load(r: AnyRunner, argument: str) -> None:
    """mload, oload, wload <mob|obj> <vnum> [<room> | <who or container> [<wear position>]]: a mob loaded into the
    owner's room (or the room numbered), an object into it (or onto, or into, who or what is named)."""
    from dbat.dg.events import load_mtrigger, load_otrigger
    from dbat.entities.characters import read_mobile
    from dbat.entities.objects import read_object
    from dbat.entities.relocate import char_to_room, obj_to_room

    g, mob, room_runs = r.g, isinstance(r, MobRunner), r.letter == "w"
    type_, target = take_arg(argument)
    vnum, target = take_arg(target)  # what follows the type and number, as it is
    if mob:
        target = skip_spaces(target)  # quirk: only a mob's skips the spaces before it
    number = parse_int(vnum) if vnum and is_number(vnum) else 0
    if not type_ or not vnum or not is_number(vnum) or number < 0:
        r.log(str_format("{}load: bad syntax", r.letter))
        return
    room = r.room()
    if room is None and isinstance(r, ObjectRunner):
        r.log("oload: object in NOWHERE trying to load")
        return

    if is_abbrev(type_, "mob"):  # load mob to target room - Jamie Nelson, April 13 2004
        rnum = room
        if target:
            rnum = room_vnum(parse_int(target)) if is_digit(target[0]) else None
            if rnum is None or room_of(g, rnum) is None:
                r.log(str_format("{}load: room target vnum doesn't exist (loading mob vnum {:d} to room {})", r.letter,
                                 number, target))  # fmt: skip
                return
        loaded = read_mobile(g, mob_vnum(number))
        if loaded is None:
            r.log(r.choose("mload: bad mob vnum", "oload: bad mob vnum", "mload: bad mob vnum"))  # quirk: wload's
            return
        char_to_room(g, loaded, rnum)
        r.set_lastloaded(loaded.id)
        load_mtrigger(g, loaded)
        return
    if not is_abbrev(type_, "obj"):
        r.log(str_format("{}load: bad type", r.letter))
        return

    object_ = read_object(g, obj_vnum(number))
    if object_ is None:
        r.log(str_format("{}load: bad object vnum", r.letter))
        return
    if not room_runs:  # quirk: a room's lastloaded is only what it loads to itself, below
        r.set_lastloaded(object_.id)
    if isinstance(r, MobRunner):
        object_.randomize()
    # special handling to make objects able to load on a person/in a container/worn etc.
    if not target:
        object_.add_unique_id()
        if isinstance(r, MobRunner) and WearFlag.TAKE in object_.wear_flags:  # a mob takes what can be taken
            r.owner.inventory.add(object_)
        else:
            obj_to_room(g, object_, room)
        if room_runs:
            r.set_lastloaded(object_.id)
        load_otrigger(g, object_)
        return
    who, target = take_arg(target)
    where, target = take_arg(target)
    found = r.nearby(who)
    if isinstance(found, Character):
        if where:
            pos = wear_position(where)
            if pos >= 0 and found.worn[pos] is None and can_wear_on_pos(object_, pos):
                found.equipment.equip(object_, pos)
                load_otrigger(g, object_)
                return
        found.inventory.add(object_)
        load_otrigger(g, object_)
        return
    if found is not None and found.type_flag == ITEM_CONTAINER:
        found.inventory.add(object_)
        load_otrigger(g, object_)
        return
    # neither char nor container found - just dump it in room
    object_.add_unique_id()
    obj_to_room(g, object_, room)
    load_otrigger(g, object_)


def purge(r: AnyRunner, argument: str) -> None:
    """mpurge, opurge, wpurge: every NPC and object in the room but the owner, or the one named (not a player). A
    mob or object can purge itself, but that will be the last command it does."""
    g = r.g
    arg, _ = take_arg(argument)
    if not arg:  # purge all
        rm = r.room()
        if rm is not None:
            for tch in room_people(g, rm):
                if tch.is_npc() and tch is not r.owner:
                    tch.extract()
            for item in room_contents(g, rm):
                if item is not r.owner:
                    item.extract()
        return

    found = r.nearby(arg) if isinstance(r, MobRunner) else r.nearby_for_purge(arg)
    if found is None:
        r.log(str_format("{}purge: bad argument", r.letter))
        return
    if isinstance(found, Character) and not found.is_npc():
        r.log(str_format("{}purge: purging a PC", r.letter))
        return
    if found is r.owner:
        g.dg_owner_purged = True
    found.extract()


# ---- a mob's --------------------------------------------------------------------------------------------------------


@ported("do_mload")
def do_mload(g: GameWorld, ch: Character, argument: str, cmd: int, subcmd: int) -> None:
    """All objects are loaded into inventory, unless it is NO-TAKE."""
    if mob_cmd_allowed(g, ch, True):
        load(MobRunner(ch), argument)


@ported("do_mpurge")
def do_mpurge(g: GameWorld, ch: Character, argument: str, cmd: int, subcmd: int) -> None:
    if mob_cmd_allowed(g, ch, True):
        purge(MobRunner(ch), argument)


@ported("do_mjunk")
def do_mjunk(g: GameWorld, ch: Character, argument: str, cmd: int, subcmd: int) -> None:
    """Lets the mobile destroy an object in its inventory; it can also destroy a worn object, and items using
    all.xxxxx or just plain all of them."""
    from dbat.dg.commands.runner import search_again
    from dbat.systems.search import find_all_dots

    if not mob_cmd_allowed(g, ch, True):
        return
    arg, _ = take_arg(argument)
    if not arg:
        MobRunner(ch).log("mjunk called with no argument")
        return
    dotmode, arg = find_all_dots(arg)  # takes "all." off arg
    t = search_target(arg)

    if dotmode == find_dots.indiv:
        # Thanks to Carlos Myers for fixing the line below
        pos = get_obj_pos_in_equip_vis(g, ch, search_again(t), ch.worn)
        if pos >= 0:
            ch.equipment.unequip(pos).extract()
            return
        obj = get_obj_in_list_vis(g, ch, search_again(t), ch.carrying)
        if obj is not None:
            obj.extract()
        return
    for item in ch.inventory:
        if dotmode == find_dots.all or isname(t.name, item.name):
            item.extract()
    # Thanks to Carlos Myers for fixing the line below
    while (pos := get_obj_pos_in_equip_vis(g, ch, search_again(t), ch.worn)) >= 0:
        ch.equipment.unequip(pos).extract()


@ported("do_mtransform")
def do_mtransform(g: GameWorld, ch: Character, argument: str, cmd: int, subcmd: int) -> None:
    """Transforms into a different mobile."""
    from dbat.entities.characters import char_assign, read_mobile
    from dbat.entities.relocate import char_to_room

    this_rnum = ch.nr
    if not mob_cmd_allowed(g, ch, True):
        return
    if ch.desc is not None:
        ch.send("You've got no VNUM to return to, dummy! try 'switch'\r\n")
        return
    r = MobRunner(ch)
    arg, _ = take_arg(argument)
    if not arg:
        r.log("mtransform: missing argument")
        return
    if not is_digit(arg[0]) and arg[0] != "-":
        r.log("mtransform: bad argument")
        return
    m = read_mobile(g, mob_vnum(parse_int(arg)) if is_digit(arg[0]) else mob_vnum(parse_int(arg[1:])))
    if m is None:
        r.log("mtransform: bad mobile vnum")
        return

    # move new obj info over to old object and delete new obj
    obj: list[Object | None] = [None] * NUM_WEARS
    for pos in range(NUM_WEARS):
        if ch.worn[pos] is not None:
            obj[pos] = ch.equipment.unequip(pos)

    # put the mob in the same room as ch so extract will work
    char_to_room(g, m, ch.in_room)

    tmpmob = Character(g)
    char_assign(tmpmob, m)
    # tmpmob has copies of m's strings, so extracting m leaves them be
    tmpmob.id = ch.id
    tmpmob.affected = ch.affected  # copied into ch below, as the C++ copies them twice
    tmpmob.carrying = ch.carrying
    tmpmob.proto_script = ch.proto_script
    tmpmob.script = ch.script
    tmpmob.memory = ch.memory
    tmpmob.follower_ids = ch.follower_ids
    master = ch.master
    tmpmob.master_uid = master.id if master is not None else 0
    tmpmob.was_in_room = ch.was_in_room
    tmpmob.gold = ch.gold
    tmpmob.position = ch.position
    tmpmob.carry_weight = ch.carry_weight
    tmpmob.carry_items = ch.carry_items
    fighting = ch.fighting
    tmpmob.fighting_uid = fighting.id if fighting is not None else 0
    char_assign(ch, tmpmob)

    for pos in range(NUM_WEARS):
        o = obj[pos]
        if o is not None:
            ch.equipment.equip(o, pos)
    ch.nr = this_rnum
    m.extract()


# ---- an object's ----------------------------------------------------------------------------------------------------


def otransform(r: ObjectRunner, argument: str) -> None:
    """Transforms into a different object. (Note: this shouldn't be used with containers unless both objects are
    containers!)"""
    from dbat.entities.objects import obj_assign, read_object

    g, obj = r.g, r.owner
    arg, _ = take_arg(argument)
    if not arg:
        r.log("otransform: missing argument")
        return
    if not is_digit(arg[0]):
        r.log("otransform: bad argument")
        return
    o = read_object(g, obj_vnum(parse_int(arg)))
    if o is None:
        r.log("otransform: bad object vnum")
        return

    wearer = None
    pos = 0
    if obj.worn_by is not None:
        pos = obj.worn_on
        wearer = obj.worn_by
        obj.worn_by.equipment.unequip(pos)

    # move new obj info over to old object and delete new obj
    tmpobj = Object(g)
    obj_assign(tmpobj, o)
    tmpobj.in_room = obj.in_room
    tmpobj.carried_by = obj.carried_by
    tmpobj.worn_by = obj.worn_by
    tmpobj.worn_on = obj.worn_on
    tmpobj.in_obj = obj.in_obj
    tmpobj.contains = obj.contains
    tmpobj.id = obj.id
    tmpobj.proto_script = obj.proto_script
    tmpobj.script = obj.script
    obj_assign(obj, tmpobj)

    if wearer is not None:
        wearer.equipment.equip(obj, pos)
    o.extract()


def dupe(r: ObjectRunner, argument: str) -> None:
    """odupe: the object marked a duplicate."""
    set_flag(r.owner, ExtraFlag.DUPLICATE, True)

"""The script commands for immortals, as libs/dbat/src/dg/dg_wizcmd.cpp: add_trigger(), which loading uses, and attach
and detach. (Their imports are made where they run: the loaders import this module.)"""

from __future__ import annotations

from dbat.structs import GameWorld, char_data, obj_data, room_data, script_data, trig_data
from dbat.vnum import raw_or_none, trig_vnum

__all__ = ["add_trigger", "do_attach", "do_detach", "remove_trigger"]


def add_trigger(g: GameWorld, sc: script_data, t: trig_data, loc: int) -> None:
    """Adds t to sc's triggers at place loc: 0 is first, and a negative place (or one past the end) is last. Gives t
    an id if it has none, and registers it."""
    i = sc.trig_list
    n = loc
    while i is not None and i.next is not None and n != 0:
        n -= 1
        i = i.next
    if not loc:
        t.next = sc.trig_list
        sc.trig_list = t
    elif i is None:
        sc.trig_list = t
    else:
        t.next = i.next
        i.next = t
    sc.types |= t.trigger_type
    if not t.id:
        g.max_trig_id += 1
        t.id = g.max_trig_id
    g.triggers.add(t.id, t)


def _attach_new(g: GameWorld, ch: char_data, go: char_data | obj_data | room_data, tn: trig_vnum,
                loc: int) -> trig_data | None:  # fmt: skip
    """Attaches a new instance of trigger tn to go's script, at place loc as add_trigger() takes it; None, having told
    ch, if there's no such trigger."""
    from dbat.dg.dg_db_scripts import read_trigger
    from dbat.dg.dg_handler import dg_ensure_script
    from dbat.dg.dg_scripts import find_trigger
    from dbat.entities.character_utils import send_to_char

    trig = read_trigger(g, find_trigger(g, tn))
    if trig is None:
        send_to_char(g, ch, "That trigger does not exist.\r\n")
        return None
    go.script = dg_ensure_script(go.script)
    add_trigger(g, go.script, trig, loc)
    return trig


def _detach_from(g: GameWorld, ch: char_data, go: char_data | obj_data | room_data, trigger: str | None,
                 what: str) -> None:  # fmt: skip
    """Removes the trigger named (as remove_trigger() takes it), or "all" of them, from go's script, telling ch; what
    is go as "All triggers removed from ..." names it. No trigger named finds none."""
    from dbat.dg.dg_handler import extract_script
    from dbat.entities.character_utils import send_to_char
    from dbat.util.stringutils import str_eq_nocase

    sc = go.script
    if trigger is not None and str_eq_nocase(trigger, "all"):
        extract_script(g, go)
        send_to_char(g, ch, "All triggers removed from {}.\r\n", what)
    elif trigger is not None and remove_trigger(g, sc, trigger):
        send_to_char(g, ch, "Trigger removed.\r\n")
        assert sc is not None
        if sc.trig_list is None:
            extract_script(g, go)
    else:
        send_to_char(g, ch, "That trigger was not found.\r\n")


def _first_mob_numbered(g: GameWorld, ch: char_data, num: int) -> char_data | None:
    """The first in ch's room whose mob vnum is num (quirk: -1 finds anyone not a mob)."""
    from dbat.entities.accessors import char_by_id
    from dbat.entities.character_utils import char_get_mob_vnum

    room = g.rooms.find(ch.in_room) if ch.in_room is not None else None
    for id_ in room.people.ids() if room is not None else []:
        v = char_by_id(g, id_)
        if v is not None and raw_or_none(char_get_mob_vnum(g, v)) == num:
            return v
    return None


def _first_obj_numbered(g: GameWorld, ids: list[int], num: int) -> obj_data | None:
    """The first of the objects whose vnum is num (quirk: -1 finds an object with no prototype)."""
    for id_ in ids:
        o = g.objects.find(id_)
        if o is not None and raw_or_none(o.item_number) == num:
            return o
    return None


def _room_ids(g: GameWorld, ch: char_data) -> list[int]:
    room = g.rooms.find(ch.in_room) if ch.in_room is not None else None
    return room.contents.ids() if room is not None else []


def do_attach(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    from dbat.commands.wizard.world import find_target_room
    from dbat.consts import find_flag
    from dbat.entities.character_utils import char_get_mob_vnum, char_is_npc, send_to_char
    from dbat.olc.genolc import can_edit_zone
    from dbat.systems.search import get_char_vis, get_obj_vis, search_target
    from dbat.util.args import take_arg
    from dbat.util.ctype import is_digit
    from dbat.util.stringutils import is_abbrev, parse_int

    arg, rest = take_arg(argument)
    trig_name, rest = take_arg(rest)
    targ_name, rest = take_arg(rest)
    loc_name, rest = take_arg(rest)

    if not arg or not targ_name or not trig_name:
        send_to_char(g, ch, "Usage: attach { mob | obj | room } { trigger } { name } [ location ]\r\n")
        return

    num_arg = parse_int(targ_name)
    tn = trig_vnum(parse_int(trig_name))
    loc = parse_int(loc_name) if loc_name else -1
    here = g.rooms.find(ch.in_room) if ch.in_room is not None else None

    if is_abbrev(arg, "mobile") or is_abbrev(arg, "mtr"):
        victim = get_char_vis(g, ch, search_target(targ_name), find_flag.char_world)
        if victim is None:  # search room for one with this vnum
            victim = _first_mob_numbered(g, ch, num_arg)
            if victim is None:
                send_to_char(g, ch, "That mob does not exist.\r\n")
                return
        if not char_is_npc(victim):
            send_to_char(g, ch, "Players can't have scripts.\r\n")
            return
        if not can_edit_zone(g, ch, here.zone if here is not None else None):
            send_to_char(g, ch, "You can only attach triggers in your own zone\r\n")
            return
        trig = _attach_new(g, ch, victim, tn, loc)
        if trig is None:
            return
        send_to_char(g, ch, "Trigger {:d} ({}) attached to {} [{:d}].\r\n", tn, trig.name, victim.short_descr,
                     raw_or_none(char_get_mob_vnum(g, victim)))  # fmt: skip

    elif is_abbrev(arg, "object") or is_abbrev(arg, "otr"):
        obj = get_obj_vis(g, ch, search_target(targ_name))
        if obj is None:  # search room for one with this vnum
            obj = _first_obj_numbered(g, _room_ids(g, ch), num_arg)
            if obj is None:  # search inventory for one with this vnum
                obj = _first_obj_numbered(g, ch.carrying.ids(), num_arg)
                if obj is None:
                    send_to_char(g, ch, "That object does not exist.\r\n")
                    return
        if not can_edit_zone(g, ch, here.zone if here is not None else None):
            send_to_char(g, ch, "You can only attach triggers in your own zone\r\n")
            return
        trig = _attach_new(g, ch, obj, tn, loc)
        if trig is None:
            return
        send_to_char(g, ch, "Trigger {:d} ({}) attached to {} [{:d}].\r\n", tn, trig.name,
                     obj.short_description or obj.name, raw_or_none(obj.item_number))  # fmt: skip

    elif is_abbrev(arg, "room") or is_abbrev(arg, "wtr"):
        if "." in targ_name:
            rnum = ch.in_room
        elif is_digit(targ_name[0]):
            rnum = find_target_room(g, ch, targ_name)
        else:
            rnum = None
        if rnum is None:
            send_to_char(g, ch, "You need to supply a room number or . for current room.\r\n")
            return
        room = g.rooms.find(rnum)
        if not can_edit_zone(g, ch, room.zone if room is not None else None):
            send_to_char(g, ch, "You can only attach triggers in your own zone\r\n")
            return
        assert room is not None
        trig = _attach_new(g, ch, room, tn, loc)
        if trig is None:
            return
        send_to_char(g, ch, "Trigger {:d} ({}) attached to room {:d}.\r\n", tn, trig.name, raw_or_none(rnum))

    else:
        send_to_char(g, ch, "Please specify 'mob', 'obj', or 'room'.\r\n")


def remove_trigger(g: GameWorld, sc: script_data | None, name: str) -> bool:
    """Removes the trigger name names from sc: "N.name" is the Nth trigger by that name, and a plain name the
    first; a number is the trigger in that place or with that vnum, whichever comes first. False if there's none."""
    from dbat.dg.dg_handler import extract_trigger
    from dbat.systems.search import isname
    from dbat.util.ctype import is_digit
    from dbat.util.stringutils import parse_int

    if sc is None:
        return False
    by_name = False
    num = 0  # a count, or a trigger's vnum
    dot = name.find(".")
    word = name
    if dot != -1 or not name or not is_digit(name[0]):
        by_name = True
        if dot != -1:
            num = parse_int(name[:dot])
            word = name[dot + 1 :]
    else:
        num = parse_int(word)

    j: trig_data | None = None
    i = sc.trig_list
    n = 0
    while i is not None:
        if by_name:
            if isname(word, i.name):
                n += 1
                if n >= num:
                    break
        else:
            n += 1
            assert i.index is not None
            if n >= num or i.index.vnum == trig_vnum(num):
                break
        j = i
        i = i.next
    if i is None:
        return False
    if j is not None:
        j.next = i.next
    else:
        sc.trig_list = i.next
    extract_trigger(g, i)
    # update the script type bitvector
    sc.types = 0
    t = sc.trig_list
    while t is not None:
        sc.types |= t.trigger_type
        t = t.next
    return True


def do_detach(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    from dbat.consts import find_flag
    from dbat.entities.character_utils import char_get_mob_vnum, char_is_npc, send_to_char
    from dbat.olc.genolc import can_edit_zone
    from dbat.olc.genzon import find_zone_by_thing
    from dbat.systems.search import (
        get_char_room_vis,
        get_char_vis,
        get_obj_in_equip_vis,
        get_obj_in_list_vis,
        get_obj_vis,
        search_target,
    )
    from dbat.util.args import take_arg
    from dbat.util.stringutils import is_abbrev, parse_int, str_eq_nocase

    victim: char_data | None = None
    obj: obj_data | None = None
    trigger: str | None = None
    arg1, rest = take_arg(argument)
    arg2, rest = take_arg(rest)
    arg3, rest = take_arg(rest)

    if not arg1 or not arg2:
        send_to_char(g, ch, "Usage: detach [ mob | object | room ] { target } { trigger | 'all' }\r\n")
        return

    num_arg = parse_int(arg2)  # vnum of mob/obj, if given

    if str_eq_nocase(arg1, "room") or str_eq_nocase(arg1, "wtr"):
        room = g.rooms.find(ch.in_room) if ch.in_room is not None else None
        if not can_edit_zone(g, ch, room.zone if room is not None else None):
            send_to_char(g, ch, "You can only detach triggers in your own zone\r\n")
            return
        assert room is not None
        if room.script is None:
            send_to_char(g, ch, "This room does not have any triggers.\r\n")
        else:
            _detach_from(g, ch, room, arg2, "room")
        return

    if is_abbrev(arg1, "mobile") or str_eq_nocase(arg1, "mtr"):
        victim = get_char_vis(g, ch, search_target(arg2), find_flag.char_world)
        if victim is None:  # search room for one with this vnum
            victim = _first_mob_numbered(g, ch, num_arg)
            if victim is None:
                send_to_char(g, ch, "No such mobile around.\r\n")
                return
        if not arg3:
            send_to_char(g, ch, "You must specify a trigger to remove.\r\n")
        else:
            trigger = arg3
    elif is_abbrev(arg1, "object") or str_eq_nocase(arg1, "otr"):
        obj = get_obj_vis(g, ch, search_target(arg2))
        if obj is None:  # search room for one with this vnum
            obj = _first_obj_numbered(g, _room_ids(g, ch), num_arg)
            if obj is None:  # search inventory for one with this vnum
                obj = _first_obj_numbered(g, ch.carrying.ids(), num_arg)
                if obj is None:  # give up
                    send_to_char(g, ch, "No such object around.\r\n")
                    return
        if not arg3:
            send_to_char(g, ch, "You must specify a trigger to remove.\r\n")
        else:
            trigger = arg3
    else:
        here = g.rooms.find(ch.in_room) if ch.in_room is not None else None
        # Thanks to Carlos Myers for fixing the line below: the first of these that finds something
        obj = get_obj_in_equip_vis(g, ch, search_target(arg1), ch.equipment)
        if obj is None:
            obj = get_obj_in_list_vis(g, ch, search_target(arg1), ch.carrying)
        if obj is None:
            victim = get_char_room_vis(g, ch, search_target(arg1))
        if obj is None and victim is None and here is not None:
            obj = get_obj_in_list_vis(g, ch, search_target(arg1), here.contents)
        if obj is None and victim is None:
            victim = get_char_vis(g, ch, search_target(arg1), find_flag.char_world)
        if obj is None and victim is None:
            obj = get_obj_vis(g, ch, search_target(arg1))
        if obj is None and victim is None:
            send_to_char(g, ch, "Nothing around by that name.\r\n")
        trigger = arg2

    if victim is not None:
        if not char_is_npc(victim):
            send_to_char(g, ch, "Players don't have triggers.\r\n")
        elif victim.script is None:
            send_to_char(g, ch, "That mob doesn't have any triggers.\r\n")
        elif not can_edit_zone(g, ch, find_zone_by_thing(g, raw_or_none(char_get_mob_vnum(g, victim)))):
            send_to_char(g, ch, "You can only detach triggers in your own zone\r\n")
        else:
            _detach_from(g, ch, victim, trigger, victim.short_descr)
    elif obj is not None:
        if obj.script is None:
            send_to_char(g, ch, "That object doesn't have any triggers.\r\n")
        elif not can_edit_zone(g, ch, find_zone_by_thing(g, raw_or_none(obj.item_number))):
            send_to_char(g, ch, "You can only detach triggers in your own zone\r\n")
        else:
            _detach_from(g, ch, obj, trigger, obj.short_description or obj.name)

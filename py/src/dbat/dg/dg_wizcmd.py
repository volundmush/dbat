"""The script commands for immortals, as libs/dbat/src/dg/dg_wizcmd.cpp: add_trigger(), which loading uses, and attach
and detach. (Their imports are made where they run: the loaders import this module.)"""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Iterator

from dbat.consts import OBJ_TRIGGER, UID_CHAR, WLD_TRIGGER, mob_trig, obj_trig, wld_trig
from dbat.structs import GameWorld, char_data, flag_set, obj_data, room_data, script_data, trig_data, trig_index_data
from dbat.util.args import take_arg, take_word
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log
from dbat.util.stringutils import is_abbrev, parse_int
from dbat.vnum import raw_or_none, trig_vnum
lazy from dbat.dg.dg_event import event_time
lazy from dbat.dg.dg_find import find_char, find_obj, find_room, get_char, get_obj
lazy from dbat.dg.dg_scripts import find_trigger, trig_get_vnum
lazy from dbat.dg.errors import obj_room
lazy from dbat.dg.program import keyword_name
lazy from dbat.dg.run import run_state
lazy from dbat.entities.accessors import char_get_id, char_get_in_room, obj_get_id, obj_get_short_description
lazy from dbat.entities.character_utils import char_get_mob_vnum, char_get_name, send_to_char
lazy from dbat.entities.iterate import each_char, each_obj
lazy from dbat.entities.objects import obj_get_vnum
lazy from dbat.flag_set import flag_mask_names

__all__ = [
    "add_trigger",
    "do_attach",
    "do_detach",
    "do_sstat_character",
    "do_sstat_object",
    "do_sstat_room",
    "do_tcheck",
    "do_tstat",
    "do_vdelete",
    "find_uid_name",
    "remove_trigger",
    "trig_type_names",
]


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


def trig_type_names(attach_type: int, word: int) -> str:
    """(consts/triggers.cpp) The names of the trigger types set in word, by what the trigger attaches to."""
    if attach_type == OBJ_TRIGGER:
        return flag_mask_names(flag_set.from_words(obj_trig, [word]))
    if attach_type == WLD_TRIGGER:
        return flag_mask_names(flag_set.from_words(wld_trig, [word]))
    return flag_mask_names(flag_set.from_words(mob_trig, [word]))


def find_uid_name(g: GameWorld, uid: str) -> str:
    """find the name of what the uid points to"""
    ch = get_char(g, uid)
    if ch is not None:
        return str_format("{}", ch.name)
    obj = get_obj(g, uid)
    if obj is not None:
        return str_format("{}", obj.name)
    return str_format("uid = {}, (not found)", uid[1:])


def _script_stat(g: GameWorld, ch: char_data, sc: script_data) -> None:
    """general function to display stats on script sc"""
    send_to_char(g, ch, "Global Variables: {}\r\n", "None" if sc.global_vars.empty() else "")
    send_to_char(g, ch, "Global context: {:d}\r\n", sc.context)

    for tv in sc.global_vars:
        namebuf = str_format("{}:{:d}", tv.name, tv.context)
        shown = find_uid_name(g, tv.value) if tv.value[:1] == chr(UID_CHAR) else tv.value
        send_to_char(g, ch, "    {:>15}:  {}\r\n", namebuf if tv.context else tv.name, shown)

    t = sc.trig_list
    while t is not None:
        send_to_char(
            g,
            ch,
            "\r\n  Trigger: @y{}@n, VNum: [@y{:>5d}@n], RNum: [{:>5d}]\r\n",
            t.name,
            raw_or_none(trig_get_vnum(g, t)),
            g.trig_index.place(nn(trig_get_vnum(g, t))),
        )
        if t.attach_type == OBJ_TRIGGER:
            send_to_char(g, ch, "  Trigger Intended Assignment: Objects\r\n")
        elif t.attach_type == WLD_TRIGGER:
            send_to_char(g, ch, "  Trigger Intended Assignment: Rooms\r\n")
        else:
            send_to_char(g, ch, "  Trigger Intended Assignment: Mobiles\r\n")
        buf1 = trig_type_names(t.attach_type, t.trigger_type)
        send_to_char(
            g, ch, "  Trigger Type: {}, Numeric Arg: {:d}, Arg list: {}\r\n", buf1, t.narg, t.arglist or "None"
        )

        if t.wait_event is not None:
            run = t.run
            assert isinstance(run, run_state)
            next_line = run.next_line()
            send_to_char(
                g,
                ch,
                "    Wait: {:d}, Current line: {}\r\n",
                event_time(g, t.wait_event),
                next_line.text if next_line is not None else "End of Script",
            )
            send_to_char(g, ch, "  Variables: {}\r\n", "None" if t.var_list.empty() else "")
            for tv in t.var_list:
                shown = find_uid_name(g, tv.value) if tv.value[:1] == chr(UID_CHAR) else tv.value
                send_to_char(g, ch, "    {:>15}:  {}\r\n", tv.name, shown)
        t = t.next


def do_sstat_room(g: GameWorld, ch: char_data, rm: room_data) -> None:
    send_to_char(g, ch, "Triggers:\r\n")
    if rm.script is None:
        send_to_char(g, ch, "  None.\r\n")
        return
    _script_stat(g, ch, rm.script)


def do_sstat_object(g: GameWorld, ch: char_data, j: obj_data) -> None:
    send_to_char(g, ch, "Triggers:\r\n")
    if j.script is None:
        send_to_char(g, ch, "  None.\r\n")
        return
    _script_stat(g, ch, j.script)


def do_sstat_character(g: GameWorld, ch: char_data, k: char_data) -> None:
    send_to_char(g, ch, "Script information:\r\n")
    if k.script is None:
        send_to_char(g, ch, "  None.\r\n")
        return
    _script_stat(g, ch, k.script)


def _do_stat_trigger(g: GameWorld, ch: char_data, trig: trig_data | None) -> None:
    if trig is None:
        mud_log("SYSERR: NULL trigger passed to do_stat_trigger.")
        return

    vnum = nn(trig_get_vnum(g, trig))
    sb = str_format("Name: '@y{}@n',  VNum: [@g{:>5d}@n], RNum: [{:>5d}]\r\n", trig.name, vnum,
                    g.trig_index.place(vnum))  # fmt: skip

    if trig.attach_type == OBJ_TRIGGER:
        sb += "Trigger Intended Assignment: Objects\r\n"
    elif trig.attach_type == WLD_TRIGGER:
        sb += "Trigger Intended Assignment: Rooms\r\n"
    else:
        sb += "Trigger Intended Assignment: Mobiles\r\n"
    buf = trig_type_names(trig.attach_type, trig.trigger_type)

    sb += str_format("Trigger Type: {}, Numeric Arg: {:d}, Arg list: {}\r\n", buf, trig.narg, trig.arglist or "None")
    sb += "Commands:\r\n"

    prog = nn(trig.program)
    for ln in prog.lines:
        sb += str_format("{}\r\n", ln.text)

    if not prog.runs():
        sb += "@RIt does not run: its script has errors.@n\r\n"
        for e in prog.errors:
            sb += str_format("  line {:d}: {}\r\n", prog.lines[e.line].number, e.message)

    send_to_char(g, ch, sb)


def _owner_text(g: GameWorld, go: char_data | obj_data | room_data) -> str:
    """What a script is on, for builders, as the error context names it."""
    if isinstance(go, char_data):
        return str_format("mob '{}' #{:d} uid {:d} in room {:d}", char_get_name(go), raw_or_none(char_get_mob_vnum(g, go)),
                          char_get_id(go), raw_or_none(char_get_in_room(go)))  # fmt: skip
    if isinstance(go, obj_data):
        return str_format("obj '{}' #{:d} uid {:d} in room {:d}", obj_get_short_description(go),
                          raw_or_none(obj_get_vnum(g, go)), obj_get_id(go), raw_or_none(obj_room(go)))  # fmt: skip
    return str_format("room '{}' #{:d}", go.name, go.number)


def _each_script(g: GameWorld) -> Iterator[tuple[char_data | obj_data | room_data, script_data]]:
    """Each thing in the game with a script, and the script."""
    for mob in each_char(g):
        if mob.script is not None:
            yield mob, mob.script
    for obj in each_obj(g):
        if obj.script is not None:
            yield obj, obj.script
    for _, room in g.rooms.visit():
        if room.script is not None:
            yield room, room.script


def _run_text(g: GameWorld, t: trig_data) -> str:
    """Where an instance's run is: idle, or what it is doing, the line it carries on at and the blocks it is inside."""
    run = t.run
    if not isinstance(run, run_state) or not run.running():
        return "idle\r\n"

    out = "running"
    if t.wait_event is not None:
        left = event_time(g, t.wait_event)
        out = str_format("waiting, {:d} pulse{} left", left, "" if left == 1 else "s")
    if run.prog is not t.program:
        out += ", on the script as it was before it was last saved"
    at = run.next_line()
    if at is not None:
        out += str_format("\r\n      at line {:d}: {}", at.number, at.body())
    else:
        out += "\r\n      at the end of the script"

    inside = ""
    for f in run.frames:
        opened = run.opened_at(f)
        if opened is not None:
            inside += str_format("{}{} at line {:d}", ", in " if inside else "", keyword_name(opened.kw), opened.number)
    if inside:
        out += "\r\n      inside " + inside
    return out + "\r\n"


def _instances_text(g: GameWorld, rnum: trig_index_data) -> str:
    """The live instances of the trigger with index rnum, up to a screenful."""
    most_shown = 50
    found = 0
    out = ""
    for go, sc in _each_script(g):
        t = sc.trig_list
        while t is not None:
            if t.index is rnum:
                found += 1
                if found <= most_shown:
                    out += str_format("  #{:d} on {}: {}", t.id, _owner_text(g, go), _run_text(g, t))
            t = t.next

    if not found:
        return "Live instances: none\r\n"
    if found > most_shown:
        out += str_format("  ... and {:d} more\r\n", found - most_shown)
    return str_format("Live instances: {:d}\r\n", found) + out


def do_vdelete(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """named vdelete so people didn't think it was to delete rooms"""
    var, rest = take_arg(argument)
    uid_s, rest = take_arg(rest)

    if not var or not uid_s:
        send_to_char(g, ch, "Usage: vdelete { <variablename> | * | all } <id>\r\n")
        return

    # find the target script from the uid number
    uid = parse_int(uid_s)
    if uid <= 0:
        send_to_char(g, ch, "vdelete: illegal id specified.\r\n")
        return

    room = find_room(g, uid)
    if room is not None:
        sc_remote = room.script
    elif (mob := find_char(g, uid)) is not None:
        sc_remote = mob.script
    elif (obj := find_obj(g, uid)) is not None:
        sc_remote = obj.script
    else:
        send_to_char(g, ch, "vdelete: cannot resolve specified id.\r\n")
        return

    if sc_remote is None:
        send_to_char(g, ch, "That id represents no global variables.(1)\r\n")
        return
    if sc_remote.global_vars.empty():
        send_to_char(g, ch, "That id represents no global variables.(2)\r\n")
        return
    if var[0] == "*" or is_abbrev(var, "all"):
        sc_remote.global_vars.clear()
        send_to_char(g, ch, "All variables deleted from that id.\r\n")
        return
    if not sc_remote.global_vars.erase(var):
        send_to_char(g, ch, "That variable cannot be located.\r\n")
        return
    send_to_char(g, ch, "Deleted.\r\n")


def do_tstat(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    s, _ = take_word(argument)
    if s:
        rnum = find_trigger(g, trig_vnum(parse_int(s)))
        if rnum is None:
            send_to_char(g, ch, "That vnum does not exist.\r\n")
            return
        _do_stat_trigger(g, ch, rnum.proto)
        send_to_char(g, ch, _instances_text(g, rnum))
    else:
        send_to_char(g, ch, "Usage: tstat <vnum>\r\n")


def do_tcheck(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """tcheck: the triggers whose scripts do not compile, and so never run; or with a vnum, all of one's errors"""
    arg, _ = take_word(argument)

    if arg:
        rnum = find_trigger(g, trig_vnum(parse_int(arg)))
        if rnum is None:
            send_to_char(g, ch, "That vnum does not exist.\r\n")
            return
        proto = nn(rnum.proto)
        prog = nn(proto.program)
        if prog.runs():
            send_to_char(g, ch, "Trigger #{:d} compiles.\r\n", rnum.vnum)
            return
        out = str_format("Trigger #{:d} '{}' does not run:\r\n", rnum.vnum, proto.name)
        for e in prog.errors:
            out += str_format("  line {:d}: {}\r\n", prog.lines[e.line].number, e.message)
        send_to_char(g, ch, out)
        return

    out = ""
    broken = 0
    for vnum, rnum in g.trig_index.visit():
        proto = nn(rnum.proto)
        prog = nn(proto.program)
        if prog.runs():
            continue
        broken += 1
        first = prog.errors[0]
        out += str_format("  #{:<6d} {:<30} line {:d}: {}{}\r\n", vnum, proto.name, prog.lines[first.line].number,
                          first.message,
                          str_format(" (and {:d} more)", len(prog.errors) - 1) if len(prog.errors) > 1 else "")  # fmt: skip

    if not broken:
        send_to_char(g, ch, "Every trigger compiles.\r\n")
        return
    send_to_char(g, ch, "{:d} of {:d} triggers do not compile, and never run:\r\n{}Use tcheck <vnum> for all of one's errors.\r\n",
                 broken, g.trig_index.size(), out)  # fmt: skip

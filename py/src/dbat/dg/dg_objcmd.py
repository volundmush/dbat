"""The objects' script commands, as libs/dbat/src/dg/dg_objcmd.cpp: oecho, osend, oload, opurge, otransform and the
rest, and the command interpreter that runs them for an object's script. (obj_room() is in dg.errors, which needed it
first.)"""

from __future__ import annotations

from collections.abc import Callable

from dbat.consts import ITEM_CONTAINER, NUM_OBJ_VAL_POSITIONS, NUM_OF_DIRS, UID_CHAR, ExtraFlag, RoomFlag, act_to
from dbat.dg.dg_find import (
    can_wear_on_pos,
    find_eq_pos_script,
    get_char_by_obj,
    get_char_near_obj,
    get_obj_by_obj,
    get_obj_near_obj,
    get_room,
)
from dbat.dg.errors import obj_room, script_log
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.iterate import first_char, room_contents, room_people
from dbat.entities.room_utils import room_of
from dbat.structs import GameWorld, obj_data
from dbat.util.args import skip_spaces, take_arg, take_word
from dbat.util.ctype import is_digit
from dbat.util.formatting import Char, str_format
from dbat.util.stringutils import is_abbrev, is_number, parse_int, search_block, str_eq_nocase
from dbat.vnum import mob_vnum, obj_vnum, raw_or_none, room_vnum

__all__ = ["obj_command_interpreter"]

type _OCMD = Callable[[GameWorld, obj_data, str, int, int], None]

# do_osend
SCMD_OSEND = 0
SCMD_OECHOAROUND = 1


def _obj_log(g: GameWorld, obj: obj_data, text: str) -> None:
    """Attaches object name and vnum to msg and sends it to script_log."""
    from dbat.entities.objects import obj_get_vnum

    script_log(g, "Obj ({}, VNum {:d}):: {}", obj.short_description, raw_or_none(obj_get_vnum(g, obj)), text)


def _find_obj_target_room(g: GameWorld, obj: obj_data, rawroomstr: str) -> room_vnum | None:
    """The room a room argument names (a vnum, or where a character or object is), or None if not found, invalid, or
    a god's or private room."""
    roomstr, _ = take_arg(rawroomstr)
    if not roomstr:
        return None
    location: room_vnum | None
    if is_digit(roomstr[0]) and "." not in roomstr:
        location = room_vnum(parse_int(roomstr))
        if room_of(g, location) is None:
            return None
    else:
        target_mob = get_char_by_obj(g, obj, roomstr)
        if target_mob is not None:
            location = target_mob.in_room
        else:
            target_obj = get_obj_by_obj(g, obj, roomstr)
            if target_obj is None:
                return None
            if target_obj.in_room is None:
                return None
            location = target_obj.in_room
    # a room has been found.  Check for permission
    if has_flag(room_of(g, location), RoomFlag.GODROOM) or has_flag(room_of(g, location), RoomFlag.PRIVATE):
        return None
    return location


def _people(g: GameWorld, room: room_vnum | None) -> bool:
    r = room_of(g, room)
    return r is not None and bool(r.people)


def _first(g: GameWorld, room: room_vnum | None):
    r = room_of(g, room)
    assert r is not None
    ch = first_char(g, r.people)
    assert ch is not None
    return ch


# ---- Object commands ----------------------------------------------------------------------------------------------


def do_oecho(g: GameWorld, obj: obj_data, argument: str, cmd: int, subcmd: int) -> None:
    from dbat.dg.dg_comm import sub_write

    text = skip_spaces(argument)
    if not text:
        _obj_log(g, obj, "oecho called with no args")
        return
    room = obj_room(obj)
    if room is not None:
        if _people(g, room):
            sub_write(g, text, _first(g, room), act_to.room)
            sub_write(g, text, _first(g, room), act_to.actor)
    else:
        _obj_log(g, obj, "oecho called by object in NOWHERE")


def do_oforce(g: GameWorld, obj: obj_data, argument: str, cmd: int, subcmd: int) -> None:
    from dbat.commands.command_interpreter import command_interpreter
    from dbat.dg.dg_triggers import dg_gods, valid_dg_target

    arg1, line = take_arg(argument)  # the command, as it is, spaces and all
    if not arg1 or not line:
        _obj_log(g, obj, "oforce called with too few args")
        return
    if str_eq_nocase(arg1, "all"):
        room = obj_room(obj)
        if room is None:
            _obj_log(g, obj, "oforce called by object in NOWHERE")
        else:
            for tch in room_people(g, room):
                if valid_dg_target(g, tch, dg_gods.refuse):
                    command_interpreter(g, tch, line)
    else:
        ch = get_char_by_obj(g, obj, arg1)
        if ch is not None:
            if valid_dg_target(g, ch, dg_gods.refuse):
                command_interpreter(g, ch, line)
        else:
            _obj_log(g, obj, "oforce: no target found")


def do_ozoneecho(g: GameWorld, obj: obj_data, argument: str, cmd: int, subcmd: int) -> None:
    from dbat.dg.dg_comm import send_to_zone
    from dbat.olc.genzon import find_zone_by_thing

    room_number, msg = take_word(argument)
    msg = skip_spaces(msg)
    if not room_number or not msg:
        _obj_log(g, obj, "ozoneecho called with too few args")
        return
    zone = find_zone_by_thing(g, parse_int(room_number))
    if zone is None:
        _obj_log(g, obj, "ozoneecho called for nonexistant zone")
    else:
        send_to_zone(g, msg + "\r\n", zone)


def do_osend(g: GameWorld, obj: obj_data, argument: str, cmd: int, subcmd: int) -> None:
    from dbat.dg.dg_comm import sub_write
    from dbat.entities.character_utils import char_get_name
    from dbat.net.messages import act, act_target
    from dbat.util.stringutils import search_replace

    name, msg = take_word(argument)
    if not name:
        _obj_log(g, obj, "osend called with no args")
        return
    msg = skip_spaces(msg)
    if not msg:
        _obj_log(g, obj, "osend called without a message")
        return
    ch = get_char_by_obj(g, obj, name)
    if ch is not None:
        if subcmd == SCMD_OSEND:
            sub_write(g, msg, ch, act_to.actor)
        elif subcmd == SCMD_OECHOAROUND:
            text = msg
            who = char_get_name(ch)
            if who:  # empty for a mob with no short description
                text = search_replace(text, who, "$n")
            act(g, text, True, ch, None, None, act_target(act_to.room))
    else:
        _obj_log(g, obj, "no target found for osend")


def do_orecho(g: GameWorld, obj: obj_data, argument: str, cmd: int, subcmd: int) -> None:
    """Prints the message to everyone in the range of numbers (Thx to Jamie Nelson of 4D for this contribution)."""
    from dbat.net.messages import send_to_range

    start, msg = take_arg(argument)
    finish, msg = take_arg(msg)
    msg = skip_spaces(msg)
    if not msg or not start or not finish or not is_number(start) or not is_number(finish):
        _obj_log(g, obj, "orecho: too few args")
    else:
        send_to_range(g, room_vnum(parse_int(start)), room_vnum(parse_int(finish)), str_format("{}\r\n", msg))


def do_otimer(g: GameWorld, obj: obj_data, argument: str, cmd: int, subcmd: int) -> None:
    """Sets the object's timer value."""
    arg, _ = take_arg(argument)
    if not arg:
        _obj_log(g, obj, "otimer: missing argument")
    elif not is_digit(arg[0]):
        _obj_log(g, obj, "otimer: bad argument")
    else:
        obj.timer = parse_int(arg)


def do_otransform(g: GameWorld, obj: obj_data, argument: str, cmd: int, subcmd: int) -> None:
    """Transforms into a different object. (Note: this shouldn't be used with containers unless both objects are
    containers!)"""
    from dbat.entities.extract import extract_obj
    from dbat.entities.objects import obj_assign, read_object
    from dbat.entities.relocate import equip_char, unequip_char

    arg, _ = take_arg(argument)
    if not arg:
        _obj_log(g, obj, "otransform: missing argument")
        return
    if not is_digit(arg[0]):
        _obj_log(g, obj, "otransform: bad argument")
        return
    o = read_object(g, obj_vnum(parse_int(arg)))
    if o is None:
        _obj_log(g, obj, "otransform: bad object vnum")
        return

    wearer = None
    pos = 0
    if obj.worn_by is not None:
        pos = obj.worn_on
        wearer = obj.worn_by
        unequip_char(g, obj.worn_by, pos)

    # move new obj info over to old object and delete new obj
    tmpobj = obj_data()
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
        equip_char(g, wearer, obj, pos)
    extract_obj(g, o)


def do_dupe(g: GameWorld, obj: obj_data, argument: str, cmd: int, subcmd: int) -> None:
    set_flag(obj, ExtraFlag.DUPLICATE, True)


def do_opurge(g: GameWorld, obj: obj_data, argument: str, cmd: int, subcmd: int) -> None:
    """Purges all objects and npcs in room, or the specified object or mob."""
    from dbat.entities.character_utils import char_is_npc
    from dbat.entities.extract import extract_char, extract_obj

    arg, _ = take_arg(argument)
    if not arg:  # purge all
        rm = obj_room(obj)
        if rm is not None:
            for tch in room_people(g, rm):
                if char_is_npc(tch):
                    extract_char(g, tch)
            for item in room_contents(g, rm):
                if item is not obj:
                    extract_obj(g, item)
        return

    ch = get_char_by_obj(g, obj, arg)
    if ch is None:
        o = get_obj_by_obj(g, obj, arg)
        if o is not None:
            if o is obj:
                g.dg_owner_purged = True
            extract_obj(g, o)
        else:
            _obj_log(g, obj, "opurge: bad argument")
        return
    if not char_is_npc(ch):
        _obj_log(g, obj, "opurge: purging a PC")
        return
    extract_char(g, ch)


def do_ogoto(g: GameWorld, obj: obj_data, argument: str, cmd: int, subcmd: int) -> None:
    """(ogoto) Written by Iovan -- 4/5/10. Allows objects to move into specific rooms on their own."""
    from dbat.entities.relocate import obj_from_room, obj_to_room

    arg1, _ = take_arg(argument)
    if not arg1:
        _obj_log(g, obj, "ogoto called with too few args")
        return
    target = _find_obj_target_room(g, obj, arg1)
    if target is None:
        _obj_log(g, obj, "ogoto target is an invalid room")
    elif obj.in_room is None:
        _obj_log(g, obj, "ogoto tried to leave nowhere")
    else:
        obj_from_room(g, obj)
        obj_to_room(g, obj, target)


def do_oteleport(g: GameWorld, obj: obj_data, argument: str, cmd: int, subcmd: int) -> None:
    from dbat.dg.dg_triggers import dg_gods, enter_wtrigger, valid_dg_target
    from dbat.entities.relocate import char_from_room, char_to_room

    arg1, rest = take_arg(argument)
    arg2, rest = take_arg(rest)
    if not arg1 or not arg2:
        _obj_log(g, obj, "oteleport called with too few args")
        return
    target = _find_obj_target_room(g, obj, arg2)
    if target is None:
        _obj_log(g, obj, "oteleport target is an invalid room")
    elif str_eq_nocase(arg1, "all"):
        rm = obj_room(obj)
        if target == rm:
            _obj_log(g, obj, "oteleport target is itself")
        for tch in room_people(g, rm):
            if not valid_dg_target(g, tch, dg_gods.allow):
                continue
            char_from_room(g, tch)
            char_to_room(g, tch, target)
            to = room_of(g, tch.in_room)
            assert to is not None
            enter_wtrigger(g, to, tch, -1)
    else:
        ch = get_char_by_obj(g, obj, arg1)
        if ch is not None:
            if valid_dg_target(g, ch, dg_gods.allow):
                char_from_room(g, ch)
                char_to_room(g, ch, target)
                to = room_of(g, ch.in_room)
                assert to is not None
                enter_wtrigger(g, to, ch, -1)
        else:
            _obj_log(g, obj, "oteleport: no target found")


def do_dgoload(g: GameWorld, obj: obj_data, argument: str, cmd: int, subcmd: int) -> None:
    from dbat.dg.dg_triggers import load_mtrigger, load_otrigger
    from dbat.dg.dg_variables import add_var
    from dbat.entities.characters import read_mobile
    from dbat.entities.objects import add_unique_id, read_object
    from dbat.entities.relocate import char_to_room, equip_char, obj_to_char, obj_to_obj, obj_to_room

    type_, target = take_arg(argument)
    vnum, target = take_arg(target)  # what follows the type and number, as it is
    number = parse_int(vnum) if vnum and is_number(vnum) else 0
    if not type_ or not vnum or not is_number(vnum) or number < 0:
        _obj_log(g, obj, "oload: bad syntax")
        return
    room = obj_room(obj)
    if room is None:
        _obj_log(g, obj, "oload: object in NOWHERE trying to load")
        return

    if is_abbrev(type_, "mob"):  # load mob to target room - Jamie Nelson, April 13 2004
        if not target:
            rnum: room_vnum | None = room
        else:
            rnum = room_vnum(parse_int(target)) if is_digit(target[0]) else None
            if rnum is None or room_of(g, rnum) is None:
                _obj_log(g, obj, str_format("oload: room target vnum doesn't exist (loading mob vnum {:d} to room {})",
                                            number, target))  # fmt: skip
                return
        mob = read_mobile(g, mob_vnum(number))
        if mob is None:
            _obj_log(g, obj, "oload: bad mob vnum")
            return
        char_to_room(g, mob, rnum)
        if obj.script is not None:  # It _should_ have, but it might be detached.
            add_var(obj.script.global_vars, "lastloaded", str_format("{:c}{:d}", Char(UID_CHAR), mob.id), 0)
        load_mtrigger(g, mob)
    elif is_abbrev(type_, "obj"):
        object_ = read_object(g, obj_vnum(number))
        if object_ is None:
            _obj_log(g, obj, "oload: bad object vnum")
            return
        if obj.script is not None:  # It _should_ have, but it might be detached.
            add_var(obj.script.global_vars, "lastloaded", str_format("{:c}{:d}", Char(UID_CHAR), object_.id), 0)
        # special handling to make objects able to load on a person/in a container/worn etc.
        if not target:
            add_unique_id(g, object_)
            obj_to_room(g, object_, room)
            load_otrigger(g, object_)
            return
        who, target = take_arg(target)
        where, target = take_arg(target)
        tch = get_char_near_obj(g, obj, who)
        if tch is not None:
            if where:
                pos = find_eq_pos_script(where)
                if pos >= 0 and tch.equipment[pos] is None and can_wear_on_pos(object_, pos):
                    equip_char(g, tch, object_, pos)
                    load_otrigger(g, object_)
                    return
            obj_to_char(g, object_, tch)
            load_otrigger(g, object_)
            return
        cnt = get_obj_near_obj(g, obj, who)
        if cnt is not None and cnt.type_flag == ITEM_CONTAINER:
            obj_to_obj(g, object_, cnt)
            load_otrigger(g, object_)
            return
        # neither char nor container found - just dump it in room
        add_unique_id(g, object_)
        obj_to_room(g, object_, room)
        load_otrigger(g, object_)
    else:
        _obj_log(g, obj, "oload: bad type")


def do_odamage(g: GameWorld, obj: obj_data, argument: str, cmd: int, subcmd: int) -> None:
    from dbat.dg.dg_misc import script_damage

    name, rest = take_arg(argument)
    amount, rest = take_arg(rest)
    # who cares if it's a number ? if not it'll just be 0
    if not name or not amount:
        _obj_log(g, obj, "odamage: bad syntax")
        return
    dam = parse_int(amount)
    ch = get_char_by_obj(g, obj, name)
    if ch is None:
        _obj_log(g, obj, "odamage: target not found")
        return
    script_damage(g, ch, dam)


def do_oasound(g: GameWorld, obj: obj_data, argument: str, cmd: int, subcmd: int) -> None:
    from dbat.dg.dg_comm import sub_write

    text = skip_spaces(argument)
    if not text:
        _obj_log(g, obj, "oasound called with no args")
        return
    room = obj_room(obj)
    if room is None:
        _obj_log(g, obj, "oecho called by object in NOWHERE")
        return
    r = room_of(g, room)
    for door in range(NUM_OF_DIRS):
        exit_ = r.dir_option[door] if r is not None else None
        if exit_ is not None and exit_.to_room is not None and exit_.to_room != room and _people(g, exit_.to_room):
            sub_write(g, text, _first(g, exit_.to_room), act_to.room)
            sub_write(g, text, _first(g, exit_.to_room), act_to.actor)


def do_odoor(g: GameWorld, obj: obj_data, argument: str, cmd: int, subcmd: int) -> None:
    from dbat.consts import dg_door_fields, dirs
    from dbat.dg.dg_misc import dg_door_apply

    target, value = take_arg(argument)
    direction, value = take_arg(value)
    field, value = take_arg(value)
    value = skip_spaces(value)
    if not target or not direction or not field:
        _obj_log(g, obj, "odoor called with too few args")
        return
    rm = get_room(g, target)
    if rm is None:
        _obj_log(g, obj, "odoor: invalid target")
        return
    dir_ = search_block(direction, dirs, False)
    if dir_ == -1:
        _obj_log(g, obj, "odoor: invalid direction")
        return
    fd = search_block(field, dg_door_fields, False)
    if fd == -1:
        _obj_log(g, obj, "odoor: invalid field")
        return
    if not dg_door_apply(g, rm, dir_, fd, value):
        _obj_log(g, obj, "odoor: invalid door target")


def do_osetval(g: GameWorld, obj: obj_data, argument: str, cmd: int, subcmd: int) -> None:
    arg1, rest = take_arg(argument)
    arg2, rest = take_arg(rest)
    if not arg1 or not arg2 or not is_number(arg1) or not is_number(arg2):
        _obj_log(g, obj, "osetval: bad syntax")
        return
    position = parse_int(arg1)
    new_value = parse_int(arg2)
    if 0 <= position < NUM_OBJ_VAL_POSITIONS:
        obj.value[position] = new_value
    else:
        _obj_log(g, obj, "osetval: position out of bounds!")


def do_oat(g: GameWorld, obj: obj_data, argument: str, cmd: int, subcmd: int) -> None:
    """Submitted by PurpleOnyx."""
    from dbat.entities.extract import extract_obj
    from dbat.entities.objects import add_unique_id, obj_get_vnum, read_object
    from dbat.entities.relocate import obj_to_room

    loc: room_vnum | None = None
    where, command = take_word(argument)
    if not where:
        _obj_log(g, obj, "oat called with no args")
        return
    command = skip_spaces(command)
    if not command:
        _obj_log(g, obj, "oat called without a command")
        return
    if is_digit(where[0]):
        loc = room_vnum(parse_int(where))
    else:
        ch = get_char_by_obj(g, obj, where)
        if ch is not None:
            loc = ch.in_room
    if room_of(g, loc) is None:
        _obj_log(g, obj, str_format("oat: location not found ({})", where))
        return
    vnum = obj_get_vnum(g, obj)
    object_ = read_object(g, vnum if vnum is not None else obj_vnum(-1))  # none reads no object, as -1 did
    if object_ is None:
        return
    add_unique_id(g, object_)
    obj_to_room(g, object_, loc)
    obj_command_interpreter(g, object_, command)
    if object_.in_room == loc:
        extract_obj(g, object_)


_OBJ_CMD_INFO: tuple[tuple[str, _OCMD | None, int], ...] = (
    ("RESERVED", None, 0),  # this must be first -- for specprocs
    ("oasound ", do_oasound, 0),
    ("oat ", do_oat, 0),
    ("odoor ", do_odoor, 0),
    ("odupe ", do_dupe, 0),
    ("odamage ", do_odamage, 0),
    ("oecho ", do_oecho, 0),
    ("oechoaround ", do_osend, SCMD_OECHOAROUND),
    ("oforce ", do_oforce, 0),
    ("ogoto ", do_ogoto, 0),
    ("oload ", do_dgoload, 0),
    ("opurge ", do_opurge, 0),
    ("orecho ", do_orecho, 0),
    ("osend ", do_osend, SCMD_OSEND),
    ("osetval ", do_osetval, 0),
    ("oteleport ", do_oteleport, 0),
    ("otimer ", do_otimer, 0),
    ("otransform ", do_otransform, 0),
    ("ozoneecho ", do_ozoneecho, 0),  # fix by Rumble
)


def obj_command_interpreter(g: GameWorld, obj: obj_data, argument: str) -> None:
    """The command interpreter used by objects, called by script_driver."""
    argument = skip_spaces(argument)
    if not argument:  # just drop to next line for hitting CR
        return
    arg, line = take_word(argument)
    # find the command: the first whose name begins with the word
    for i, (name, fn, subcmd) in enumerate(_OBJ_CMD_INFO):
        if name.startswith(arg):
            assert fn is not None, "an object command that is a start of RESERVED"
            fn(g, obj, line, i, subcmd)
            return
    _obj_log(g, obj, str_format("Unknown object cmd: '{}'", argument))

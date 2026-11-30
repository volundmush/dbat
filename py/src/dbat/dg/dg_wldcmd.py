"""The rooms' script commands, as libs/dbat/src/dg/dg_wldcmd.cpp: wecho, wsend, wload, wpurge and the rest, and the
command interpreter that runs them for a room's script."""

from __future__ import annotations

from collections.abc import Callable

from dbat.consts import ITEM_CONTAINER, NUM_OF_DIRS, UID_CHAR, RoomFlag, act_to
from dbat.dg.dg_find import (
    can_wear_on_pos,
    find_eq_pos_script,
    get_char,
    get_char_by_room,
    get_char_in_room,
    get_obj,
    get_obj_in_room,
    get_room,
)
from dbat.dg.errors import script_log
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.iterate import first_char, obj_list, room_people
from dbat.entities.room_utils import room_of
from dbat.structs import GameWorld, room_data
from dbat.util.args import skip_spaces, take_arg, take_word
from dbat.util.formatting import Char, str_format
from dbat.util.stringutils import is_abbrev, is_number, parse_int, search_block, str_eq_nocase
from dbat.vnum import mob_vnum, obj_vnum, room_vnum

__all__ = ["wld_command_interpreter"]

type _WCMD = Callable[[GameWorld, room_data, str, int, int], None]

# do_wsend
SCMD_WSEND = 0
SCMD_WECHOAROUND = 1


def _wld_log(g: GameWorld, room: room_data, text: str) -> None:
    """Attaches room vnum to msg and sends it to script_log."""
    script_log(g, "Room {:d} :: {}", room.number, text)


def _act_to_room(g: GameWorld, text: str, room: room_data) -> None:
    """Sends str to room."""
    from dbat.net.messages import act, act_target

    if not room.people:  # no one is in the room
        return
    # since you can't use act(..., act_to.room) for an room, send it act_to.room and act_to.actor for some char in
    # the room. (just dont use $n or you might get strange results)
    act(g, text, False, first_char(g, room.people), None, None, act_target(act_to.room))
    act(g, text, False, first_char(g, room.people), None, None, act_target(act_to.actor))


# ---- World commands -----------------------------------------------------------------------------------------------


def do_weffect(g: GameWorld, room: room_data, argument: str, cmd: int, subcmd: int) -> None:
    """Changes gravity, light, or lava levels of a room."""
    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)
    if not arg:
        _wld_log(g, room, "weffect called without type argument")
        return
    if not arg2:
        _wld_log(g, room, "weffect called without setting argument")
        return
    num = parse_int(arg2)
    target = room_vnum(num)

    if str_eq_nocase(arg, "gravity"):  # Set gravity
        if num < 0 or num > 10000:
            _wld_log(g, room, "weffect setting out of bounds, 0 - 10000 only.")
            return
        r = room_of(g, room.number)
        if r is not None:
            r.gravity = num
    elif str_eq_nocase(arg, "light"):
        if room_of(g, target) is None:
            _wld_log(g, room, "weffect target is NOWHERE.")
            return
        set_flag(room_of(g, target), RoomFlag.INDOORS, not has_flag(room_of(g, target), RoomFlag.INDOORS))
    elif str_eq_nocase(arg, "lava"):
        r = room_of(g, target)
        if r is None:
            _wld_log(g, room, "weffect target is NOWHERE.")
            return
        if r.geffect != 0:
            r.geffect = 5
        else:
            _wld_log(g, room, "weffect target already has lava.")
            return


def do_wasound(g: GameWorld, room: room_data, argument: str, cmd: int, subcmd: int) -> None:
    """Prints the argument to all the rooms aroud the room."""
    text = skip_spaces(argument)
    if not text:
        _wld_log(g, room, "wasound called with no argument")
        return
    for door in range(NUM_OF_DIRS):
        newexit = room.dir_option[door]
        if newexit is not None and newexit.to_room is not None and room is not room_of(g, newexit.to_room):
            to = room_of(g, newexit.to_room)
            assert to is not None
            _act_to_room(g, text, to)


def do_wecho(g: GameWorld, room: room_data, argument: str, cmd: int, subcmd: int) -> None:
    text = skip_spaces(argument)
    if not text:
        _wld_log(g, room, "wecho called with no args")
    else:
        _act_to_room(g, text, room)


def do_wsend(g: GameWorld, room: room_data, argument: str, cmd: int, subcmd: int) -> None:
    from dbat.dg.dg_comm import sub_write

    name, msg = take_word(argument)
    if not name:
        _wld_log(g, room, "wsend called with no args")
        return
    msg = skip_spaces(msg)
    if not msg:
        _wld_log(g, room, "wsend called without a message")
        return
    ch = get_char_by_room(g, room, name)
    if ch is not None:
        if subcmd == SCMD_WSEND:
            sub_write(g, msg, ch, act_to.actor)
        elif subcmd == SCMD_WECHOAROUND:
            sub_write(g, msg, ch, act_to.room)
    else:
        _wld_log(g, room, "no target found for wsend")


def do_wzoneecho(g: GameWorld, room: room_data, argument: str, cmd: int, subcmd: int) -> None:
    from dbat.dg.dg_comm import send_to_zone
    from dbat.olc.genzon import find_zone_by_thing

    room_num, msg = take_word(argument)
    msg = skip_spaces(msg)
    if not room_num or not msg:
        _wld_log(g, room, "wzoneecho called with too few args")
        return
    zone = find_zone_by_thing(g, parse_int(room_num))
    if zone is None:
        _wld_log(g, room, "wzoneecho called for nonexistant zone")
    else:
        send_to_zone(g, msg + "\r\n", zone)


def do_wrecho(g: GameWorld, room: room_data, argument: str, cmd: int, subcmd: int) -> None:
    """Prints the message to everyone in the range of numbers (Thx to Jamie Nelson of 4D for this contribution)."""
    from dbat.net.messages import send_to_range

    start, msg = take_arg(argument)
    finish, msg = take_arg(msg)
    msg = skip_spaces(msg)
    if not msg or not start or not finish or not is_number(start) or not is_number(finish):
        _wld_log(g, room, "wrecho: too few args")
    else:
        send_to_range(g, room_vnum(parse_int(start)), room_vnum(parse_int(finish)), str_format("{}\r\n", msg))


def do_wdoor(g: GameWorld, room: room_data, argument: str, cmd: int, subcmd: int) -> None:
    from dbat.consts import dg_door_fields
    from dbat.dg.dg_misc import dg_door_apply

    target, value = take_arg(argument)
    direction, value = take_arg(value)
    field, value = take_arg(value)
    value = skip_spaces(value)
    if not target or not direction or not field:
        _wld_log(g, room, "wdoor called with too few args")
        return
    rm = get_room(g, target)
    if rm is None:
        _wld_log(g, room, "wdoor: invalid target")
        return
    if 0 <= parse_int(direction) <= 11:
        dir_ = parse_int(direction)
    else:
        _wld_log(g, room, "wdoor: invalid direction")
        return
    fd = search_block(field, dg_door_fields, False)
    if fd == -1:
        _wld_log(g, room, "wdoor: invalid field")
        return
    if not dg_door_apply(g, rm, dir_, fd, value):
        _wld_log(g, room, "wdoor: invalid door target")


def do_wteleport(g: GameWorld, room: room_data, argument: str, cmd: int, subcmd: int) -> None:
    from dbat.dg.dg_triggers import dg_gods, enter_wtrigger, valid_dg_target
    from dbat.entities.relocate import char_from_room, char_to_room

    arg1, rest = take_arg(argument)
    arg2, rest = take_arg(rest)
    if not arg1 or not arg2:
        _wld_log(g, room, "wteleport called with too few args")
        return
    nr = room_vnum(parse_int(arg2))
    target = nr

    if room_of(g, target) is None:
        _wld_log(g, room, "wteleport target is an invalid room")
    elif str_eq_nocase(arg1, "all"):
        if nr == room.number:
            _wld_log(g, room, "wteleport all target is itself")
            return
        for tch in room_people(g, room):
            if not valid_dg_target(g, tch, dg_gods.allow):
                continue
            char_from_room(g, tch)
            char_to_room(g, tch, target)
            to = room_of(g, tch.in_room)
            assert to is not None
            enter_wtrigger(g, to, tch, -1)
    else:
        ch = get_char_by_room(g, room, arg1)
        if ch is not None:
            if valid_dg_target(g, ch, dg_gods.allow):
                char_from_room(g, ch)
                char_to_room(g, ch, target)
                to = room_of(g, ch.in_room)
                assert to is not None
                enter_wtrigger(g, to, ch, -1)
        else:
            _wld_log(g, room, "wteleport: no target found")


def do_wforce(g: GameWorld, room: room_data, argument: str, cmd: int, subcmd: int) -> None:
    from dbat.commands.command_interpreter import command_interpreter
    from dbat.dg.dg_triggers import dg_gods, valid_dg_target

    arg1, line = take_arg(argument)  # the command, as it is, spaces and all
    if not arg1 or not line:
        _wld_log(g, room, "wforce called with too few args")
        return
    if str_eq_nocase(arg1, "all"):
        for tch in room_people(g, room):
            if valid_dg_target(g, tch, dg_gods.refuse):
                command_interpreter(g, tch, line)
    else:
        ch = get_char_by_room(g, room, arg1)
        if ch is not None:
            if valid_dg_target(g, ch, dg_gods.refuse):
                command_interpreter(g, ch, line)
        else:
            _wld_log(g, room, "wforce: no target found")


def do_wpurge(g: GameWorld, room: room_data, argument: str, cmd: int, subcmd: int) -> None:
    """Purges all objects and npcs in room, or the specified object or mob."""
    from dbat.entities.character_utils import char_is_npc
    from dbat.entities.extract import extract_char, extract_obj

    arg, _ = take_arg(argument)
    if not arg:  # purge all
        for tch in room_people(g, room):
            if char_is_npc(tch):
                extract_char(g, tch)
        for item in obj_list(g, room.contents):
            extract_obj(g, item)
        return

    uid = arg[0] == chr(UID_CHAR)
    ch = get_char(g, arg) if uid else get_char_in_room(g, room, arg)
    if ch is None:
        obj = get_obj(g, arg) if uid else get_obj_in_room(g, room, arg)
        if obj is not None:
            extract_obj(g, obj)
        else:
            _wld_log(g, room, "wpurge: bad argument")
        return
    if not char_is_npc(ch):
        _wld_log(g, room, "wpurge: purging a PC")
        return
    extract_char(g, ch)


def do_wload(g: GameWorld, room: room_data, argument: str, cmd: int, subcmd: int) -> None:
    """Loads a mobile or object into the room."""
    from dbat.dg.dg_triggers import load_mtrigger, load_otrigger
    from dbat.dg.dg_variables import add_var
    from dbat.entities.characters import read_mobile
    from dbat.entities.objects import add_unique_id, read_object
    from dbat.entities.relocate import char_to_room, equip_char, obj_to_char, obj_to_obj, obj_to_room
    from dbat.util.ctype import is_digit

    type_, target = take_arg(argument)
    vnum, target = take_arg(target)  # what follows the type and number, as it is
    number = parse_int(vnum) if vnum and is_number(vnum) else 0
    if not type_ or not vnum or not is_number(vnum) or number < 0:
        _wld_log(g, room, "wload: bad syntax")
        return

    if is_abbrev(type_, "mob"):  # load mob to target room - Jamie Nelson, April 13 2004
        if not target:
            rnum = room.number
        else:
            rnum = room_vnum(parse_int(target)) if is_digit(target[0]) else None
            if rnum is None or room_of(g, rnum) is None:
                _wld_log(g, room, str_format("wload: room target vnum doesn't exist (loading mob vnum {:d} to room {})",
                                             number, target))  # fmt: skip
                return
        mob = read_mobile(g, mob_vnum(number))
        if mob is None:
            _wld_log(g, room, "mload: bad mob vnum")
            return
        char_to_room(g, mob, rnum)
        if room.script is not None:  # It _should_ have, but it might be detached.
            add_var(room.script.global_vars, "lastloaded", str_format("{:c}{:d}", Char(UID_CHAR), mob.id), 0)
        load_mtrigger(g, mob)
    elif is_abbrev(type_, "obj"):
        object_ = read_object(g, obj_vnum(number))
        if object_ is None:
            _wld_log(g, room, "wload: bad object vnum")
            return
        # special handling to make objects able to load on a person/in a container/worn etc.
        if not target:
            add_unique_id(g, object_)
            obj_to_room(g, object_, room.number)
            if room.script is not None:  # It _should_ have, but it might be detached.
                add_var(room.script.global_vars, "lastloaded", str_format("{:c}{:d}", Char(UID_CHAR), object_.id), 0)
            load_otrigger(g, object_)
            return
        who, target = take_arg(target)
        where, target = take_arg(target)
        tch = get_char_in_room(g, room, who)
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
        cnt = get_obj_in_room(g, room, who)
        if cnt is not None and cnt.type_flag == ITEM_CONTAINER:
            obj_to_obj(g, object_, cnt)
            load_otrigger(g, object_)
            return
        # neither char nor container found - just dump it in room
        add_unique_id(g, object_)
        obj_to_room(g, object_, room.number)
        load_otrigger(g, object_)
    else:
        _wld_log(g, room, "wload: bad type")


def do_wdamage(g: GameWorld, room: room_data, argument: str, cmd: int, subcmd: int) -> None:
    from dbat.dg.dg_misc import script_damage

    name, rest = take_arg(argument)
    amount, rest = take_arg(rest)
    # who cares if it's a number ? if not it'll just be 0
    if not name or not amount:
        _wld_log(g, room, "wdamage: bad syntax")
        return
    dam = parse_int(amount)
    ch = get_char_by_room(g, room, name)
    if ch is None:
        _wld_log(g, room, "wdamage: target not found")
        return
    script_damage(g, ch, dam)


def do_wat(g: GameWorld, room: room_data, argument: str, cmd: int, subcmd: int) -> None:
    from dbat.util.ctype import is_digit

    loc: room_vnum | None = None
    where, command = take_word(argument)
    if not where:
        _wld_log(g, room, "wat called with no args")
        return
    command = skip_spaces(command)
    if not command:
        _wld_log(g, room, "wat called without a command")
        return
    if is_digit(where[0]):
        loc = room_vnum(parse_int(where))
    else:
        ch = get_char_by_room(g, room, where)
        if ch is not None:
            loc = ch.in_room
    at = room_of(g, loc)
    if at is None:
        _wld_log(g, room, str_format("wat: location not found ({})", where))
        return
    wld_command_interpreter(g, at, command)


_WLD_CMD_INFO: tuple[tuple[str, _WCMD | None, int], ...] = (
    ("RESERVED", None, 0),  # this must be first -- for specprocs
    ("wasound ", do_wasound, 0),
    ("wdoor ", do_wdoor, 0),
    ("wecho ", do_wecho, 0),
    ("wechoaround ", do_wsend, SCMD_WECHOAROUND),
    ("wforce ", do_wforce, 0),
    ("wload ", do_wload, 0),
    ("wpurge ", do_wpurge, 0),
    ("wrecho ", do_wrecho, 0),
    ("wsend ", do_wsend, SCMD_WSEND),
    ("wteleport ", do_wteleport, 0),
    ("wzoneecho ", do_wzoneecho, 0),
    ("wdamage ", do_wdamage, 0),
    ("wat ", do_wat, 0),
    ("weffect ", do_weffect, 0),
)


def wld_command_interpreter(g: GameWorld, room: room_data, argument: str) -> None:
    """The command interpreter used by rooms, called by script_driver."""
    argument = skip_spaces(argument)
    if not argument:  # just drop to next line for hitting CR
        return
    arg, line = take_word(argument)
    # find the command: the first whose name begins with the word
    for i, (name, fn, subcmd) in enumerate(_WLD_CMD_INFO):
        if name.startswith(arg):
            assert fn is not None, "a room command that is a start of RESERVED"
            fn(g, room, line, i, subcmd)
            return
    _wld_log(g, room, str_format("Unknown world cmd: '{}'", argument))

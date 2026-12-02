"""Script commands that change rooms and objects: door (one command for every kind), weffect, otimer and osetval
(dg_mobcmd.cpp, dg_objcmd.cpp and dg_wldcmd.cpp)."""

from __future__ import annotations

from dbat.commands.base import Match
from dbat.commands.command import ported
from dbat.consts import NUM_OBJ_VAL_POSITIONS, RoomFlag, dg_door_fields
from dbat.dg.commands.runner import AnyRunner, MobRunner, ObjectRunner, RoomRunner, mob_cmd_allowed
from dbat.dg.uids import find_room
from dbat.entities import Character
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.room_utils import room_of
from dbat.structs import GameWorld
from dbat.util.args import skip_spaces, take_arg
from dbat.util.ctype import is_digit
from dbat.util.formatting import str_format
from dbat.util.stringutils import is_number, parse_int, search_block, str_eq_nocase
from dbat.vnum import room_vnum

__all__ = ["do_mdoor", "door", "osetval", "otimer", "weffect"]


def door(r: AnyRunner, argument: str) -> None:
    """mdoor, odoor, wdoor <room> <direction> <field> [<value>]: changes the exit's field."""
    from dbat.dg.effects import change_door

    target, value = take_arg(argument)
    direction, value = take_arg(value)
    field, value = take_arg(value)
    value = skip_spaces(value)
    if not target or not direction or not field:
        r.log(str_format("{}door called with too few args", r.letter))
        return
    rm = find_room(r.g, target)
    if rm is None:
        r.log(str_format("{}door: invalid target", r.letter))
        return
    dir_ = r.door_direction(direction)
    if dir_ == -1:
        r.log(str_format("{}door: invalid direction", r.letter))
        return
    fd = search_block(field, dg_door_fields, False)
    if fd == -1:
        r.log(r.choose("odoor: invalid field", "odoor: invalid field", "wdoor: invalid field"))  # quirk: mdoor's
        return
    if not change_door(r.g, rm, dir_, fd, value):
        r.log(str_format("{}door: invalid door target", r.letter))


@ported("do_mdoor")
def do_mdoor(g: GameWorld, ch: Character, argument: str, cmd: Match | None, subcmd: int) -> None:
    if mob_cmd_allowed(g, ch, True):
        door(MobRunner(ch), argument)


def weffect(r: RoomRunner, argument: str) -> None:
    """Changes gravity, light, or lava levels of a room."""
    g, room = r.g, r.owner
    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)
    if not arg:
        r.log("weffect called without type argument")
        return
    if not arg2:
        r.log("weffect called without setting argument")
        return
    num = parse_int(arg2)
    target = room_vnum(num)

    if str_eq_nocase(arg, "gravity"):  # Set gravity
        if num < 0 or num > 10000:
            r.log("weffect setting out of bounds, 0 - 10000 only.")
            return
        here = room_of(g, room.number)
        if here is not None:
            here.gravity = num
    elif str_eq_nocase(arg, "light"):
        if room_of(g, target) is None:
            r.log("weffect target is NOWHERE.")
            return
        set_flag(room_of(g, target), RoomFlag.INDOORS, not has_flag(room_of(g, target), RoomFlag.INDOORS))
    elif str_eq_nocase(arg, "lava"):
        there = room_of(g, target)
        if there is None:
            r.log("weffect target is NOWHERE.")
            return
        if there.geffect != 0:
            there.geffect = 5
        else:
            r.log("weffect target already has lava.")
            return


def otimer(r: ObjectRunner, argument: str) -> None:
    """Sets the object's timer value."""
    arg, _ = take_arg(argument)
    if not arg:
        r.log("otimer: missing argument")
    elif not is_digit(arg[0]):
        r.log("otimer: bad argument")
    else:
        r.owner.timer = parse_int(arg)


def osetval(r: ObjectRunner, argument: str) -> None:
    """osetval <position> <value>: one of the object's values."""
    arg1, rest = take_arg(argument)
    arg2, rest = take_arg(rest)
    if not arg1 or not arg2 or not is_number(arg1) or not is_number(arg2):
        r.log("osetval: bad syntax")
        return
    position = parse_int(arg1)
    new_value = parse_int(arg2)
    if 0 <= position < NUM_OBJ_VAL_POSITIONS:
        r.owner.value[position] = new_value
    else:
        r.log("osetval: position out of bounds!")

"""Script commands that move people and things: teleport and at (one command for objects and rooms; a mob's are its
own, going where its wizard-style room search finds), mgoto, ogoto and mfollow (dg_mobcmd.cpp, dg_objcmd.cpp and
dg_wldcmd.cpp)."""

from __future__ import annotations

from dbat.commands.command import ported
from dbat.consts import UID_CHAR, AffFlag, FindFlag
from dbat.dg.commands.runner import MobRunner, ObjectRunner, RoomRunner, first_char, mob_cmd_allowed, search_again
from dbat.entities import Character
from dbat.entities.flags import has_flag
from dbat.entities.iterate import room_people
from dbat.entities.room_utils import room_of
from dbat.structs import GameWorld
from dbat.systems.search import get_char_vis, search_target
from dbat.util.args import skip_spaces, take_arg, take_word
from dbat.util.ctype import is_digit
from dbat.util.formatting import str_format
from dbat.util.stringutils import parse_int, str_eq_nocase
from dbat.vnum import mob_vnum, room_vnum
lazy from dbat.dg import events
lazy from dbat.dg.dispatch import Gods, is_valid_target
lazy from dbat.entities.relocate import char_to_room

__all__ = ["at", "do_mat", "do_mfollow", "do_mgoto", "do_mteleport", "ogoto", "teleport"]

_UID = chr(UID_CHAR)


def _move(g: GameWorld, ch: Character, to: room_vnum) -> None:
    """ch taken to the room to, which greets them."""
    ch.leave()
    char_to_room(g, ch, to)
    there = room_of(g, ch.in_room)
    assert there is not None
    events.enter(there, ch, -1)


def teleport(r: ObjectRunner | RoomRunner, argument: str) -> None:
    """oteleport, wteleport <who | all> <room>: the one named, or everyone in the owner's room, taken there."""
    g = r.g
    arg1, rest = take_arg(argument)
    arg2, rest = take_arg(rest)
    if not arg1 or not arg2:
        r.log(str_format("{}teleport called with too few args", r.letter))
        return
    target = r.destination(arg2)
    if target is None:
        r.log(str_format("{}teleport target is an invalid room", r.letter))
    elif str_eq_nocase(arg1, "all"):
        rm = r.room()
        if target == rm:
            r.log(r.choose("", "oteleport target is itself", "wteleport all target is itself"))
            if isinstance(r, RoomRunner):  # quirk: an object teleports them all the same
                return
        for tch in room_people(g, rm):
            if is_valid_target(g, tch, Gods.allow):
                _move(g, tch, target)
    else:
        ch, _ = r.target(arg1)
        if ch is None:
            r.log(str_format("{}teleport: no target found", r.letter))
        elif is_valid_target(g, ch, Gods.allow):
            _move(g, ch, target)


def at(r: ObjectRunner | RoomRunner, argument: str) -> None:
    """oat, wat <room | who> <command>: the command run there (by a copy of an object, or by that room). Submitted by
    PurpleOnyx."""
    where, command = take_word(argument)
    if not where:
        r.log(str_format("{}at called with no args", r.letter))
        return
    command = skip_spaces(command)
    if not command:
        r.log(str_format("{}at called without a command", r.letter))
        return
    loc: room_vnum | None = None
    if is_digit(where[0]):
        loc = room_vnum(parse_int(where))
    else:
        ch, _ = r.target(where)
        if ch is not None:
            loc = ch.in_room
    if loc is None or room_of(r.g, loc) is None:
        r.log(str_format("{}at: location not found ({})", r.letter, where))
        return
    r.run_at(loc, command)


def ogoto(r: ObjectRunner, argument: str) -> None:
    """(ogoto) Written by Iovan -- 4/5/10. Allows objects to move into specific rooms on their own."""
    from dbat.entities.relocate import obj_to_room

    obj = r.owner
    arg1, _ = take_arg(argument)
    if not arg1:
        r.log("ogoto called with too few args")
        return
    target = r.destination(arg1)
    if target is None:
        r.log("ogoto target is an invalid room")
    elif obj.in_room is None:
        r.log("ogoto tried to leave nowhere")
    else:
        obj.leave()
        obj_to_room(r.g, obj, target)


# ---- a mob's --------------------------------------------------------------------------------------------------------


@ported("do_mteleport")
def do_mteleport(g: GameWorld, ch: Character, argument: str, cmd: int, subcmd: int) -> None:
    """Lets the mobile transfer people. The all argument transfers everyone in the current room to the specified
    location."""
    from dbat.commands.wizard.world import find_target_room

    if not mob_cmd_allowed(g, ch, True):
        return
    r = MobRunner(ch)
    arg1, rest = take_arg(argument)
    arg2, rest = take_arg(rest)
    if not arg1 or not arg2:
        r.log("mteleport: bad syntax")
        return
    target = find_target_room(g, ch, arg2)
    if target is None:
        r.log("mteleport target is an invalid room")
        return
    if str_eq_nocase(arg1, "all"):
        if target == ch.in_room:
            r.log("mteleport all target is itself")
            return
        for tch in room_people(g, ch.in_room):
            if is_valid_target(g, tch, Gods.allow):
                tch.leave()
                char_to_room(g, tch, target)
                to = room_of(g, ch.in_room)  # quirk: the mob's room, and the mob, not the one teleported
                assert to is not None
                events.enter(to, ch, -1)
    else:
        t = search_target(arg1)
        vict = r.victim(t, FindFlag.CHAR_WORLD)
        if vict is None:
            r.log(str_format("mteleport: victim ({}) does not exist", t.name))
            return
        if is_valid_target(g, vict, Gods.allow):
            _move(g, vict, target)


@ported("do_mat")
def do_mat(g: GameWorld, ch: Character, argument: str, cmd: int, subcmd: int) -> None:
    """Lets the mobile do a command at another location. Very useful."""
    from dbat.commands.command_interpreter import command_interpreter
    from dbat.commands.wizard.world import find_target_room

    if not mob_cmd_allowed(g, ch, True):
        return
    arg, rest = take_arg(argument)
    if not arg or not rest:
        MobRunner(ch).log("mat: bad argument")
        return
    location = find_target_room(g, ch, arg)
    if location is None:
        MobRunner(ch).log("mat: invalid location")
        return
    original = ch.in_room
    ch.leave()
    char_to_room(g, ch, location)
    command_interpreter(g, ch, rest)
    # See if 'ch' still exists before continuing! Handles 'at XXXX quit' case.
    if ch.in_room == location:
        ch.leave()
        char_to_room(g, ch, original)


@ported("do_mgoto")
def do_mgoto(g: GameWorld, ch: Character, argument: str, cmd: int, subcmd: int) -> None:
    """Lets the mobile goto any location it wishes that is not private."""
    from dbat.commands.wizard.world import find_target_room
    from dbat.systems.fight import stop_fighting

    if not mob_cmd_allowed(g, ch, True):
        return
    arg, _ = take_arg(argument)
    if not arg:
        MobRunner(ch).log("mgoto called with no argument")
        return
    location = find_target_room(g, ch, arg)
    if location is None and ch.mob_vnum() != mob_vnum(3):
        MobRunner(ch).log("mgoto: invalid location")
        return
    location = find_target_room(g, ch, arg)
    if location is None:
        return
    if ch.fighting is not None:
        stop_fighting(g, ch)
    _move(g, ch, location)


@ported("do_mfollow")
def do_mfollow(g: GameWorld, ch: Character, argument: str, cmd: int, subcmd: int) -> None:
    if not mob_cmd_allowed(g, ch, True):
        return
    r = MobRunner(ch)
    buf, _ = take_arg(argument)
    if not buf:
        r.log("mfollow: bad syntax")
        return
    t = search_target(buf)
    if first_char(t.name) == _UID:
        from dbat.dg.uids import find_character_anywhere

        leader = find_character_anywhere(g, t.name)
        if leader is None:
            r.log(str_format("mfollow: victim ({}) does not exist", t.name))
            return
    else:
        leader = get_char_vis(g, ch, search_again(t), FindFlag.CHAR_ROOM)
        if leader is None:
            r.log(str_format("mfollow: victim ({}) not found", t.name))
            return
    if ch.master is leader:  # already following
        return
    if has_flag(ch, AffFlag.CHARM) and ch.master is not None:  # can't override charm
        return
    # stop following someone else first
    master = ch.master
    if master is not None:
        master.follower_ids.remove(ch.id)
        ch.master_uid = 0
    if ch is leader:
        return
    if ch.would_follow_in_circle(leader):
        r.log("mfollow: Following in circles.")
        return
    ch.master_uid = leader.id
    leader.follower_ids.add(ch.id)

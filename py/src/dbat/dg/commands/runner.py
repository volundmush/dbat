"""Who runs a script command: a mob, an object or a room (dg_mobcmd.cpp, dg_objcmd.cpp and dg_wldcmd.cpp each wrote
every command again for its kind). A command is written once, against a Runner; what each kind does its own way is a
method of the Runner (how it logs, where it is, how it finds who a command names, how it echoes), and the texts that
differ by kind are chosen with Runner.choose(), each difference kept as the C++ had it.

The C++ finders take the name by reference and change it (search.py's docstring): each name given to a mob's finders
is one search_target here, its count reset before each search (the C++ passes no count), and what is logged
afterwards is the name as the searches left it."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, ClassVar

from dbat.consts import ADMLVL_IMPL, UID_CHAR, AffFlag, FindFlag, RoomFlag, act_to
from dbat.dg.diagnostics import obj_room, script_log
from dbat.dg.uids import (
    find_character_anywhere,
    find_object_anywhere,
    get_char_by_obj,
    get_char_by_room,
    get_char_in_room,
    get_char_near_obj,
    get_obj_by_obj,
    get_obj_in_room,
    get_obj_near_obj,
)
from dbat.entities.flags import has_flag
from dbat.entities.room_utils import room_of
from dbat.util.args import take_arg
from dbat.util.ctype import is_digit
from dbat.util.formatting import Char, str_format
from dbat.util.stringutils import parse_int
from dbat.vnum import raw_or_none, room_vnum
lazy from dbat.systems.search import get_char_room_vis, get_char_vis, get_obj_vis, search_target

if TYPE_CHECKING:
    from dbat.entities import Character, Object, Room
    from dbat.structs import GameWorld

__all__ = [
    "AnyRunner",
    "MobRunner",
    "ObjectRunner",
    "RoomRunner",
    "Runner",
    "echo_around",
    "first_char",
    "mob_cmd_allowed",
    "search_again",
]

_UID = chr(UID_CHAR)


@dataclass(slots=True)
class Runner[O: Character | Object | Room]:
    """The owner of the script running a command, and its kind's ways."""

    owner: O
    letter: ClassVar[str]  # the command names' first letter: m, o or w

    @property
    def g(self) -> GameWorld:
        return self.owner.world

    def choose[T](self, mob: T, obj: T, room: T) -> T:
        """What a mob, an object or a room says or does (a log's text, where the kinds' C++ differs)."""
        return mob if self.letter == "m" else obj if self.letter == "o" else room

    def log(self, text: str) -> None:
        """text in the script log, saying who logs it."""
        raise NotImplementedError

    def room(self) -> room_vnum | None:
        """Where it is: the room it is in, or is."""
        raise NotImplementedError

    def target(self, name: str) -> tuple[Character | None, str]:
        """Who a command names (send, damage, force, teleport, at), and the name as the search left it."""
        raise NotImplementedError

    def nearby(self, name: str) -> Character | Object | None:
        """Who, or failing that what, a command names close by (load's destination, purge's victim)."""
        raise NotImplementedError

    def door_direction(self, word: str) -> int:
        """The direction a door command names, -1 for none: a mob or an object names it, a room numbers it."""
        from dbat.consts import dirs
        from dbat.util.stringutils import search_block

        return search_block(word, dirs, False)

    def set_lastloaded(self, id_: int) -> None:
        """The owner's script global "lastloaded": what it loaded last."""
        from dbat.dg.variables import add_var

        sc = self.owner.script
        if sc is not None:  # It _should_ have, but it might be detached.
            add_var(sc.global_vars, "lastloaded", str_format("{:c}{:d}", Char(UID_CHAR), id_), 0)


def mob_cmd_allowed(g: GameWorld, ch: Character, check_charm: bool) -> bool:
    """The check every mob command starts with: only NPCs may use them, and a player switched into one only if an
    implementor. check_charm also refuses a charmed mob, so players can't order their followers to run these."""
    desc = ch.desc
    mob_or_impl = ch.is_npc() and (
        desc is None or (desc.original is not None and desc.original.admlevel >= ADMLVL_IMPL)
    )
    if not mob_or_impl:
        ch.send("Huh?!?\r\n")
        return False
    return not (check_charm and has_flag(ch, AffFlag.CHARM))


def search_again(t: search_target) -> search_target:
    """t for a search the C++ gives no count: the count worked out from the name again."""
    t.number = None
    return t


def first_char(s: str) -> str:
    """s[0] as a std::string gives it: '\\0' for an empty one."""
    return s[0] if s else "\0"


def echo_around(g: GameWorld, msg: str, ch: Character) -> None:
    """msg to everyone in ch's room but ch, with ch's name in it made $n."""
    from dbat.net.messages import act, act_target
    from dbat.util.stringutils import search_replace

    who = ch.display_name()
    if who:  # empty for a mob with no short description
        msg = search_replace(msg, who, "$n")
    act(g, msg, True, ch, None, None, act_target(act_to.room))


@dataclass(slots=True)
class MobRunner(Runner["Character"]):
    letter: ClassVar[str] = "m"

    def log(self, text: str) -> None:
        ch = self.owner
        script_log(self.g, "Mob ({}, VNum {:d}):: {}", ch.short_descr, raw_or_none(ch.mob_vnum()), text)

    def room(self) -> room_vnum | None:
        return self.owner.in_room

    def victim(self, t: search_target, where: FindFlag | None = None) -> Character | None:
        """By UID, or as the mob sees them in its room (or where)."""
        if first_char(t.name) == _UID:
            return find_character_anywhere(self.g, t.name)
        if where is None:
            return get_char_room_vis(self.g, self.owner, search_again(t))
        return get_char_vis(self.g, self.owner, search_again(t), where)

    def target(self, name: str) -> tuple[Character | None, str]:
        t = search_target(name)
        return self.victim(t), t.name

    def nearby(self, name: str) -> Character | Object | None:
        """By UID anywhere, or someone the mob sees in its room, then something it sees (the second search reads the
        name as the first left it)."""
        g, ch = self.g, self.owner
        t = search_target(name)
        uid = first_char(t.name) == _UID
        who = find_character_anywhere(g, t.name) if uid else get_char_room_vis(g, ch, search_again(t))
        if who is not None:
            return who
        return find_object_anywhere(g, t.name) if first_char(t.name) == _UID else get_obj_vis(g, ch, search_again(t))


@dataclass(slots=True)
class ObjectRunner(Runner["Object"]):
    letter: ClassVar[str] = "o"

    def log(self, text: str) -> None:
        from dbat.entities.objects import obj_get_vnum

        obj = self.owner
        script_log(self.g, "Obj ({}, VNum {:d}):: {}", obj.short_description, raw_or_none(obj_get_vnum(self.g, obj)),
                   text)  # fmt: skip

    def room(self) -> room_vnum | None:
        return obj_room(self.owner)

    def target(self, name: str) -> tuple[Character | None, str]:
        return get_char_by_obj(self.g, self.owner, name), name

    def nearby(self, name: str) -> Character | Object | None:
        """Someone in the object's room, then something in, around, or in the room of, it."""
        who = get_char_near_obj(self.g, self.owner, name)
        return who if who is not None else get_obj_near_obj(self.g, self.owner, name)

    def nearby_for_purge(self, name: str) -> Character | Object | None:
        """purge's victim: someone, then something, searched from the object outward, and then the world."""
        who = get_char_by_obj(self.g, self.owner, name)
        return who if who is not None else get_obj_by_obj(self.g, self.owner, name)

    def echo_to(self, room: room_vnum, text: str) -> None:
        """text to everyone in room, as its first occupant sees it and the rest."""
        from dbat.dg.messages import write_with_names

        r = room_of(self.g, room)
        if r is None or not r.people:
            return
        first = r.occupants.first()
        assert first is not None
        write_with_names(self.g, text, first, act_to.room)
        first = r.occupants.first()  # (looked up again, as the C++ does)
        assert first is not None
        write_with_names(self.g, text, first, act_to.actor)

    def echo_around(self, msg: str, ch: Character) -> None:
        echo_around(self.g, msg, ch)

    def destination(self, word: str) -> room_vnum | None:
        """The room a teleport names (a vnum, or where a character or object is), or None if not found, invalid, or a
        god's or private room."""
        g, obj = self.g, self.owner
        roomstr, _ = take_arg(word)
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
                if target_obj is None or target_obj.in_room is None:
                    return None
                location = target_obj.in_room
        # a room has been found.  Check for permission
        if has_flag(room_of(g, location), RoomFlag.GODROOM) or has_flag(room_of(g, location), RoomFlag.PRIVATE):
            return None
        return location

    def run_at(self, loc: room_vnum, command: str) -> None:
        """oat: a copy of the object, made in loc, runs the command there, and goes if it is still there."""
        from dbat.dg.commands.tables import obj_command_interpreter
        from dbat.entities.objects import obj_get_vnum, read_object
        from dbat.entities.relocate import obj_to_room
        from dbat.vnum import obj_vnum

        vnum = obj_get_vnum(self.g, self.owner)
        copy = read_object(self.g, vnum if vnum is not None else obj_vnum(-1))  # none reads no object, as -1 did
        if copy is None:
            return
        copy.add_unique_id()
        obj_to_room(self.g, copy, loc)
        obj_command_interpreter(self.g, copy, command)
        if copy.in_room == loc:
            copy.extract()


@dataclass(slots=True)
class RoomRunner(Runner["Room"]):
    letter: ClassVar[str] = "w"

    def log(self, text: str) -> None:
        script_log(self.g, "Room {:d} :: {}", self.owner.number, text)

    def room(self) -> room_vnum | None:
        return self.owner.number

    def target(self, name: str) -> tuple[Character | None, str]:
        return get_char_by_room(self.g, self.owner, name), name

    def nearby(self, name: str) -> Character | Object | None:
        """Someone, then something, in the room."""
        who = get_char_in_room(self.g, self.owner, name)
        return who if who is not None else get_obj_in_room(self.g, self.owner, name)

    def nearby_for_purge(self, name: str) -> Character | Object | None:
        """purge's victim: by UID anywhere, or in the room."""
        g, room = self.g, self.owner
        uid = name[0] == _UID
        who = find_character_anywhere(g, name) if uid else get_char_in_room(g, room, name)
        if who is not None:
            return who
        return find_object_anywhere(g, name) if uid else get_obj_in_room(g, room, name)

    def door_direction(self, word: str) -> int:
        n = parse_int(word)
        return n if 0 <= n <= 11 else -1

    def echo_to(self, room: room_vnum, text: str) -> None:
        """text to everyone in room: since you can't use act(..., act_to.room) for a room, it goes to the room and the
        actor for its first occupant. (just dont use $n or you might get strange results)"""
        from dbat.net.messages import act, act_target

        r = room_of(self.g, room)
        assert r is not None
        if not r.people:  # no one is in the room
            return
        act(self.g, text, False, r.occupants.first(), None, None, act_target(act_to.room))
        act(self.g, text, False, r.occupants.first(), None, None, act_target(act_to.actor))

    def echo_around(self, msg: str, ch: Character) -> None:
        """quirk: a room's echoaround is write_with_names(), so the name isn't made $n"""
        from dbat.dg.messages import write_with_names

        write_with_names(self.g, msg, ch, act_to.room)

    def destination(self, word: str) -> room_vnum | None:
        """The room a teleport numbers, None if there's none."""
        nr = room_vnum(parse_int(word))
        return nr if room_of(self.g, nr) is not None else None

    def run_at(self, loc: room_vnum, command: str) -> None:
        """wat: the room at loc runs the command."""
        from dbat.dg.commands.tables import wld_command_interpreter

        at = room_of(self.g, loc)
        assert at is not None
        wld_command_interpreter(self.g, at, command)


type AnyRunner = MobRunner | ObjectRunner | RoomRunner

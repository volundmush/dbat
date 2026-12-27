"""Who runs a script command: a mob, an object or a room (dg_mobcmd.cpp, dg_objcmd.cpp and dg_wldcmd.cpp each wrote
every command again for its kind). A command is written once, against a Runner; what each kind does its own way is a
method of the Runner (how it logs, where it is, how it finds who a command names, how it echoes), and the texts that
differ by kind are chosen with Runner.choose(), each difference kept as the C++ had it.

The C++ finders take the name by reference and change it (search.py's docstring): each name given to a mob's finders
is one SearchTarget here, its count reset before each search (the C++ passes no count), and what is logged
afterwards is the name as the searches left it."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, ClassVar

from dbat.consts import UID_CHAR, AdminLevel, AffFlag, Direction, FindFlag, RoomFlag
from dbat.dg.diagnostics import obj_room, script_log
from dbat.dg.uids import (
    get_char_by_obj,
    get_char_by_room,
    get_char_in_room,
    get_char_near_obj,
    get_obj_by_obj,
    get_obj_in_room,
    get_obj_near_obj,
    uid_text,
)
from dbat.entities.areas import Tile
from dbat.entities.flags import has_flag
from dbat.entities.location import Location, means_place
from dbat.util.args import take_arg
from dbat.util.log import mud_log
from dbat.util.stringutils import parse_int
from dbat.vnum import raw_or_none
lazy from dbat.net.messages import To
lazy from dbat.systems.search import SearchTarget, get_char_room_vis, get_char_vis, get_obj_vis

if TYPE_CHECKING:
    from dbat.entities import Character, Object
    from dbat.entities.place import Place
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
class Runner[O: Character | Object | Place]:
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

    def room(self) -> Location:
        """Where it is: the room it is in, or is."""
        raise NotImplementedError

    def target(self, name: str) -> tuple[Character | None, str]:
        """Who a command names (send, damage, force, teleport, at), and the name as the search left it."""
        raise NotImplementedError

    def nearby(self, name: str) -> Character | Object | None:
        """Who, or failing that what, a command names close by (load's destination, purge's victim)."""
        raise NotImplementedError

    def door_direction(self, word: str) -> Direction | None:
        """The direction a door command names None for none: a mob or an object names it, a room numbers it."""
        return Direction.find(word, abbreviations=False)

    def set_lastloaded(self, thing: Character | Object) -> None:
        """The owner's script global "lastloaded": what it loaded last."""

        sc = self.owner.script
        if sc is not None:  # It _should_ have, but it might be detached.
            sc.global_vars.set("lastloaded", uid_text(thing), 0)


def mob_cmd_allowed(ch: Character, check_charm: bool) -> bool:
    """The check every mob command starts with: only NPCs may use them, and a player switched into one only if an
    implementor. check_charm also refuses a charmed mob, so players can't order their followers to run these."""
    desc = ch.desc
    mob_or_impl = ch.is_npc() and (
        desc is None or (desc.original is not None and desc.original.admlevel >= AdminLevel.IMPLEMENTOR)
    )
    if not mob_or_impl:
        ch.send("Huh?!?\r\n")
        return False
    return not (check_charm and has_flag(ch, AffFlag.CHARM))


def search_again(t: SearchTarget) -> SearchTarget:
    """t for a search the C++ gives no count: the count worked out from the name again."""
    t.number = None
    return t


def first_char(s: str) -> str:
    """s[0] as a std::string gives it: '\\0' for an empty one."""
    return s[0] if s else "\0"


def echo_around(msg: str, ch: Character) -> None:
    """msg to everyone in ch's room but ch, with ch's name in it made $n."""
    from dbat.net.messages import act
    from dbat.util.stringutils import search_replace

    who = ch.display_name()
    if who:  # empty for a mob with no short description
        msg = search_replace(msg, who, "$n")
    act(msg, ch)


@dataclass(slots=True)
class MobRunner(Runner["Character"]):
    letter: ClassVar[str] = "m"

    def log(self, text: str) -> None:
        ch = self.owner
        script_log(self.g, f"Mob ({ch.short_descr}, VNum {raw_or_none(ch.mob_vnum())}):: {text}")

    def room(self) -> Location:
        return self.owner.location

    def victim(self, t: SearchTarget, where: FindFlag | None = None) -> Character | None:
        """By UID, or as the mob sees them in its room (or where)."""
        if first_char(t.name) == _UID:
            return self.g.find_character(t.name)
        if where is None:
            return get_char_room_vis(self.owner, search_again(t))
        return get_char_vis(self.owner, search_again(t), where)

    def target(self, name: str) -> tuple[Character | None, str]:
        t = SearchTarget(name)
        return self.victim(t), t.name

    def nearby(self, name: str) -> Character | Object | None:
        """By UID anywhere, or someone the mob sees in its room, then something it sees (the second search reads the
        name as the first left it)."""
        g, ch = self.g, self.owner
        t = SearchTarget(name)
        uid = first_char(t.name) == _UID
        who = g.find_character(t.name) if uid else get_char_room_vis(ch, search_again(t))
        if who is not None:
            return who
        return g.find_object(t.name) if first_char(t.name) == _UID else get_obj_vis(ch, search_again(t))


@dataclass(slots=True)
class ObjectRunner(Runner["Object"]):
    letter: ClassVar[str] = "o"

    def log(self, text: str) -> None:

        obj = self.owner
        script_log(self.g, f"Obj ({obj.short_description}, VNum {raw_or_none(obj.item_number)}):: {text}")

    def room(self) -> Location:
        return obj_room(self.owner)

    def target(self, name: str) -> tuple[Character | None, str]:
        return get_char_by_obj(self.owner, name), name

    def nearby(self, name: str) -> Character | Object | None:
        """Someone in the object's room, then something in, around, or in the room of, it."""
        who = get_char_near_obj(self.owner, name)
        return who if who is not None else get_obj_near_obj(self.owner, name)

    def nearby_for_purge(self, name: str) -> Character | Object | None:
        """purge's victim: someone, then something, searched from the object outward, and then the world."""
        who = get_char_by_obj(self.owner, name)
        return who if who is not None else get_obj_by_obj(self.owner, name)

    def echo_to(self, where: Location, text: str) -> None:
        """text to everyone there, as its first occupant sees it and the rest."""
        from dbat.dg.messages import write_with_names

        r = where.place
        if r is None or not r.people:
            return
        first = r.occupants.first()
        assert first is not None
        write_with_names(text, first, To.ROOM)
        first = r.occupants.first()  # (looked up again, as the C++ does)
        assert first is not None
        write_with_names(text, first, To.ACTOR)

    def echo_around(self, msg: str, ch: Character) -> None:
        echo_around(msg, ch)

    def destination(self, word: str) -> Location | None:
        """The room a teleport names (a vnum, or where a character or object is), or None if not found, invalid, or a
        god's or private room."""
        g, obj = self.g, self.owner
        roomstr, _ = take_arg(word)
        if not roomstr:
            return None
        location = g.find_location(roomstr)
        if location is None:
            if means_place(roomstr):
                return None
            target_mob = get_char_by_obj(obj, roomstr)
            if target_mob is not None:
                location = target_mob.location
            else:
                target_obj = get_obj_by_obj(obj, roomstr)
                if target_obj is None or not target_obj.location:
                    return None
                location = target_obj.location
        # a room has been found.  Check for permission
        if RoomFlag.GODROOM in location.room_flags or RoomFlag.PRIVATE in location.room_flags:
            return None
        return location or None

    def run_at(self, where: Location, command: str) -> None:
        """oat: a copy of the object, made there, runs the command, and goes if it is still there."""
        from dbat.vnum import obj_vnum

        vnum = self.owner.item_number
        copy = self.g.read_object(vnum if vnum is not None else obj_vnum(-1))  # none reads no object, as -1 did
        if copy is None:
            return
        copy.add_unique_id()
        copy.put_at(where)
        copy.execute_command(command)
        if copy.location == where:
            copy.extract()


@dataclass(slots=True)
class RoomRunner(Runner["Place"]):
    letter: ClassVar[str] = "w"

    def log(self, text: str) -> None:
        script_log(self.g, f"{self._where()} :: {text}")

    def _where(self) -> str:
        owner = self.owner
        return f"Tile {owner.location}" if isinstance(owner, Tile) else f"Room {owner.number}"

    def room(self) -> Location:
        return self.owner.location

    def target(self, name: str) -> tuple[Character | None, str]:
        return get_char_by_room(self.owner, name), name

    def nearby(self, name: str) -> Character | Object | None:
        """Someone, then something, in the room."""
        who = get_char_in_room(self.g, self.owner, name)
        return who if who is not None else get_obj_in_room(self.owner, name)

    def nearby_for_purge(self, name: str) -> Character | Object | None:
        """purge's victim: by UID anywhere, or in the room."""
        g, room = self.g, self.owner
        uid = name[0] == _UID
        who = g.find_character(name) if uid else get_char_in_room(g, room, name)
        if who is not None:
            return who
        return g.find_object(name) if uid else get_obj_in_room(room, name)

    def door_direction(self, word: str) -> Direction | None:
        return Direction.by_id(parse_int(word))

    def echo_to(self, where: Location, text: str) -> None:
        """text to everyone there: since you can't use act(..., to=To.ROOM) for a room, it goes to the room and the
        actor for its first occupant. (just dont use $n or you might get strange results)"""
        from dbat.net.messages import act

        r = where.place
        assert r is not None
        if not r.people:  # no one is in the room
            return
        act(text, r.occupants.first(), hide_invisible=False)
        act(text, r.occupants.first(), to=To.ACTOR)

    def echo_around(self, msg: str, ch: Character) -> None:
        """A room's echoaround is write_with_names(), so the name isn't made $n: a room has no name (kept)."""
        from dbat.dg.messages import write_with_names

        write_with_names(msg, ch, To.ROOM)

    def destination(self, word: str) -> Location | None:
        """The room a teleport numbers, None if there's none."""
        return self.g.find_location(word)

    def run_at(self, where: Location, command: str) -> None:
        """wat: the room there runs the command."""

        at = where.room
        if at is None:  # a tile has no scripts to run a command
            mud_log(f"SYSERR: wat {where}: only a room runs commands")
            return
        at.execute_command(command)


type AnyRunner = MobRunner | ObjectRunner | RoomRunner

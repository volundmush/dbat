"""Finding things for scripts, as the rest of libs/dbat/src/dg/dg_lookup.cpp (and owner.cpp): by UID and by name, as
a mob, an object or a room looks. (The C++ keeps these with the id tables, in dbat.dg.dg_lookup; they are here, a layer
up, because they need the game's entities, and the id tables are needed below them.)

A UID's range says what it is: a player or legacy mob below ROOM_ID_BASE, a room from it (its vnum added), an
object from OBJ_ID_BASE and a mob from MOB_ID_BASE. A script writes one with the } prefix, as %actor% gives it.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum

from dbat.consts import (
    ITEM_CONTAINER,
    MOB_ID_BASE,
    NUM_WEARS,
    OBJ_ID_BASE,
    OBJ_ID_MAX,
    PLAYER_ID_MAX,
    ROOM_ID_BASE,
    UID_CHAR,
    WEAR_ABOUT,
    WEAR_ARMS,
    WEAR_BACKPACK,
    WEAR_BODY,
    WEAR_EAR_L,
    WEAR_EAR_R,
    WEAR_EYE,
    WEAR_FEET,
    WEAR_FINGER_L,
    WEAR_FINGER_R,
    WEAR_HANDS,
    WEAR_HEAD,
    WEAR_LEGS,
    WEAR_NECK_1,
    WEAR_NECK_2,
    WEAR_SH,
    WEAR_WAIST,
    WEAR_WIELD1,
    WEAR_WIELD2,
    WEAR_WRIST_L,
    WEAR_WRIST_R,
    wear_flag,
)
from dbat.dg.dg_triggers import dg_gods, valid_dg_target
from dbat.dg.errors import dg_context, obj_room
from dbat.entities.accessors import char_by_id, obj_by_id
from dbat.entities.room_utils import room_of
from dbat.registry import id_list
from dbat.structs import GameWorld, char_data, obj_data, room_data
from dbat.systems.search import get_number, isname, search_target
from dbat.util.cint import int32
from dbat.util.formatting import Char, str_format
from dbat.util.log import mud_log
from dbat.util.stringutils import is_number, parse_int, str_eq_nocase
from dbat.vnum import obj_vnum, raw_or_none, room_vnum

__all__ = [
    "can_wear_on_pos",
    "find_char",
    "find_eq_pos_script",
    "find_obj",
    "find_room",
    "get_char",
    "get_char_by_obj",
    "get_char_by_room",
    "get_char_in_room",
    "get_char_near_obj",
    "get_obj",
    "get_obj_by_obj",
    "get_obj_by_room",
    "get_obj_in_list",
    "get_obj_in_room",
    "get_obj_near_obj",
    "get_object_in_equip",
    "get_room",
    "item_in_list",
    "owner_kind",
    "owner_uid",
    "script_owner",
    "trgvar_in_room",
    "uid_text",
]

type owner_ptr = char_data | obj_data | room_data

_UID = chr(UID_CHAR)


def uid_text(id_: int) -> str:
    """A DG UID as a script sees it, as in %actor%."""
    return str_format("{:c}{:d}", Char(UID_CHAR), id_)


def owner_uid(go: owner_ptr) -> int:
    """(owner.cpp) The UID of what a script runs on."""
    if isinstance(go, char_data):
        return go.id
    if isinstance(go, obj_data):
        return go.id
    return go.number.value + ROOM_ID_BASE


class owner_kind(IntEnum):
    mob = 0
    obj = 1
    room = 2


@dataclass(slots=True)
class script_owner:
    """(owner.cpp) What a waiting script runs on, by kind and UID, to find again when the wait is over."""

    kind: owner_kind = owner_kind.mob
    id: int = 0

    @staticmethod
    def of(go: owner_ptr) -> script_owner:
        kind = (
            owner_kind.mob
            if isinstance(go, char_data)
            else owner_kind.obj
            if isinstance(go, obj_data)
            else (owner_kind.room)
        )
        return script_owner(kind, owner_uid(go))

    def resolve(self, g: GameWorld) -> owner_ptr | None:
        if self.kind == owner_kind.mob:
            return char_by_id(g, self.id)
        if self.kind == owner_kind.obj:
            return obj_by_id(g, self.id)
        return room_of(g, room_vnum(self.id - ROOM_ID_BASE))


def _uid_range_name(uid: int) -> str:
    if uid < 0:
        return "invalid"
    if uid < PLAYER_ID_MAX:
        return "player"
    if uid < ROOM_ID_BASE:
        return "legacy mob"
    if uid < OBJ_ID_BASE:
        return "room"
    if uid <= OBJ_ID_MAX:
        return "object"
    return "mob"


def _log_lookup_miss(g: GameWorld, what: str, uid: int, found_other: bool) -> None:
    """found_other: the uid belongs to an entity of the other kind."""
    ctx = dg_context(g)
    is_obj = what == "find_obj"
    if found_other:
        mud_log("{}: uid {:d} ({} range) belongs to a {}, not a {}{}", what, uid, _uid_range_name(uid),
                "character" if is_obj else "object", "object" if is_obj else "character", ctx)  # fmt: skip
    else:
        mud_log("{}: no entity with uid {:d} ({} range; next mob uid {:d}, next obj uid {:d}){}", what, uid,
                _uid_range_name(uid), g.max_mob_id, g.max_obj_id, ctx)  # fmt: skip


def find_char(g: GameWorld, n: int) -> char_data | None:
    """The character of UID n. (Players and legacy mobs live below ROOM_ID_BASE; mobs from MOB_ID_BASE.)"""
    if n < 0 or ROOM_ID_BASE <= n < MOB_ID_BASE:
        return None
    ch = char_by_id(g, n)
    if ch is None:
        _log_lookup_miss(g, "find_char", n, obj_by_id(g, n) is not None)
    return ch


def find_obj(g: GameWorld, n: int) -> obj_data | None:
    """The object of UID n."""
    if n < OBJ_ID_BASE or n > OBJ_ID_MAX:
        return None
    obj = obj_by_id(g, n)
    if obj is None:
        _log_lookup_miss(g, "find_obj", n, char_by_id(g, n) is not None)
    return obj


def find_room(g: GameWorld, n: int) -> room_data | None:
    """The room of UID n."""
    n -= ROOM_ID_BASE
    if n < 0:
        return None
    return room_of(g, room_vnum(int32(n)))


def trgvar_in_room(g: GameWorld, vnum: room_vnum) -> int:
    """How many are in the room."""
    from dbat.dg.errors import script_log

    room = room_of(g, vnum)
    if room is None:
        script_log(g, "people.vnum: world[rnum] does not exist")
        return -1
    return len(room.people)


def _objs(g: GameWorld, list_: id_list) -> list[obj_data]:
    """The objects of the list, newest first, as they are now (whatever goes meanwhile is passed over)."""
    out: list[obj_data] = []
    for id_ in list_.ids():
        o = obj_by_id(g, id_)
        if o is not None:
            out.append(o)
    return out


def _people(g: GameWorld, room: room_data | None) -> list[char_data]:
    if room is None:
        return []
    out: list[char_data] = []
    for id_ in room.people.ids():
        c = char_by_id(g, id_)
        if c is not None:
            out.append(c)
    return out


def item_in_list(g: GameWorld, item: str, list_: id_list) -> int:
    """How many objects in list, and in the containers in it, item names: by UID, by vnum or by name. (Jamie
    Nelson; by vnum, and the count, Welcor)"""
    count = 0
    if not item:
        return 0
    for i in _objs(g, list_):
        if item[0] == _UID:
            from dbat.io.reader import c_atol

            if c_atol(item[1:]) == i.id:
                count += 1
        elif is_number(item):  # by vnum (quirk: -1 matches an object with no prototype)
            if raw_or_none(i.item_number) == parse_int(item):
                count += 1
        elif isname(item, i.name):
            count += 1
        if i.type_flag == ITEM_CONTAINER:
            count += item_in_list(g, item, i.contains)
    return count


def get_obj_in_list(g: GameWorld, name: str, list_: id_list) -> obj_data | None:
    if name.startswith(_UID):
        id_ = parse_int(name[1:])
        return next((i for i in _objs(g, list_) if i.id == id_), None)
    return next((i for i in _objs(g, list_) if isname(name, i.name)), None)


def get_object_in_equip(g: GameWorld, ch: char_data, name: str) -> obj_data | None:
    if name.startswith(_UID):
        id_ = parse_int(name[1:])
        return next((o for o in ch.equipment if o is not None and o.id == id_), None)
    if is_number(name):
        ovnum = obj_vnum(parse_int(name))
        return next((o for o in ch.equipment if o is not None and o.item_number == ovnum), None)
    t = search_target(name)
    number = get_number(t)
    if not number:
        return None
    n = 0
    for j in range(NUM_WEARS):
        if n > number:
            break
        o = ch.equipment[j]
        if o is not None and isname(t.name, o.name):
            n += 1
            if n == number:
                return o
    return None


_EQ_POS = (("hold", WEAR_WIELD2), ("held", WEAR_WIELD2), ("light", WEAR_WIELD2), ("wield", WEAR_WIELD1),
           ("rfinger", WEAR_FINGER_R), ("lfinger", WEAR_FINGER_L), ("neck1", WEAR_NECK_1), ("neck2", WEAR_NECK_2),
           ("body", WEAR_BODY), ("head", WEAR_HEAD), ("legs", WEAR_LEGS), ("feet", WEAR_FEET), ("hands", WEAR_HANDS),
           ("arms", WEAR_ARMS), ("shield", WEAR_WIELD2), ("about", WEAR_ABOUT), ("waist", WEAR_WAIST),
           ("rwrist", WEAR_WRIST_R), ("lwrist", WEAR_WRIST_L), ("backpack", WEAR_BACKPACK), ("rear", WEAR_EAR_R),
           ("lear", WEAR_EAR_L), ("shoulders", WEAR_SH), ("scouter", WEAR_EYE))  # fmt: skip


def find_eq_pos_script(arg: str) -> int:
    """A wear position by its number or name ('held', 'light' and 'wield' too - Welcor), or -1."""
    if is_number(arg):
        i = parse_int(arg)
        if 0 <= i < NUM_WEARS:
            return i
    return next((where for pos, where in _EQ_POS if str_eq_nocase(pos, arg)), -1)


_WEAR_ON = {WEAR_WIELD1: wear_flag.wield, WEAR_WIELD2: wear_flag.take, WEAR_FINGER_R: wear_flag.finger,
            WEAR_FINGER_L: wear_flag.finger, WEAR_NECK_1: wear_flag.neck, WEAR_NECK_2: wear_flag.neck,
            WEAR_BODY: wear_flag.body, WEAR_HEAD: wear_flag.head, WEAR_LEGS: wear_flag.legs, WEAR_FEET: wear_flag.feet,
            WEAR_HANDS: wear_flag.hands, WEAR_ARMS: wear_flag.arms, WEAR_ABOUT: wear_flag.about,
            WEAR_WAIST: wear_flag.waist, WEAR_WRIST_R: wear_flag.wrist, WEAR_WRIST_L: wear_flag.wrist,
            WEAR_BACKPACK: wear_flag.pack, WEAR_EAR_R: wear_flag.ear, WEAR_EAR_L: wear_flag.ear,
            WEAR_SH: wear_flag.sh, WEAR_EYE: wear_flag.eye}  # fmt: skip


def can_wear_on_pos(obj: obj_data, pos: int) -> bool:
    flag = _WEAR_ON.get(pos)
    return flag is not None and obj.wear_flags.test(flag)


def _targetable(g: GameWorld, ch: char_data | None) -> char_data | None:
    return ch if ch is not None and valid_dg_target(g, ch, dg_gods.allow) else None


def _named(g: GameWorld, name: str, chars: list[char_data]) -> char_data | None:
    return next((c for c in chars if isname(name, c.name) and valid_dg_target(g, c, dg_gods.allow)), None)


def _everyone(g: GameWorld) -> list[char_data]:
    return [c for _, c in list(g.characters.visit())]


def get_char(g: GameWorld, name: str) -> char_data | None:
    """The first character in the world by name, or by UID."""
    if name.startswith(_UID):
        return _targetable(g, find_char(g, parse_int(name[1:])))
    return _named(g, name, _everyone(g))


def get_char_near_obj(g: GameWorld, obj: obj_data, name: str) -> char_data | None:
    """A character in the same room as the object."""
    if name.startswith(_UID):
        return _targetable(g, find_char(g, parse_int(name[1:])))
    num = obj_room(obj)
    return _named(g, name, _people(g, room_of(g, num))) if num is not None else None


def get_char_in_room(g: GameWorld, room: room_data | None, name: str) -> char_data | None:
    if name.startswith(_UID):
        return _targetable(g, find_char(g, parse_int(name[1:])))
    return _named(g, name, _people(g, room))


def get_obj_near_obj(g: GameWorld, obj: obj_data, name: str) -> obj_data | None:
    """An object in, around, or in the room of, obj."""
    if str_eq_nocase(name, "self") or str_eq_nocase(name, "me"):
        return obj
    if obj.contains:  # is it inside ?
        i = get_obj_in_list(g, name, obj.contains)
        if i is not None:
            return i
    if obj.in_obj is not None:  # or outside ?
        if name.startswith(_UID):
            if parse_int(name[1:]) == obj.in_obj.id:
                return obj.in_obj
        elif isname(name, obj.in_obj.name):
            return obj.in_obj
    elif obj.worn_by is not None and (i := get_object_in_equip(g, obj.worn_by, name)) is not None:  # or worn ?
        return i
    elif obj.carried_by is not None and (i := get_obj_in_list(g, name, obj.carried_by.carrying)) is not None:
        return i  # or carried ?
    elif (rm := obj_room(obj)) is not None:
        room = room_of(g, rm)
        if room is not None:
            i = get_obj_in_list(g, name, room.contents)  # check the floor
            if i is not None:
                return i
        for ch in _people(g, room):  # check peoples' inventory
            i = get_object_in_equip(g, ch, name)
            if i is not None:
                return i
    return None


def get_obj(g: GameWorld, name: str) -> obj_data | None:
    """The object in the world with that name, or UID."""
    if name.startswith(_UID):
        return find_obj(g, parse_int(name[1:]))
    return next((o for _, o in list(g.objects.visit()) if isname(name, o.name)), None)


def get_room(g: GameWorld, name: str) -> room_data | None:
    """A room by UID or vnum."""
    if name.startswith(_UID):
        return find_room(g, parse_int(name[1:]))
    return room_of(g, room_vnum(parse_int(name)))


def get_char_by_obj(g: GameWorld, obj: obj_data, name: str) -> char_data | None:
    """The first character in the world by name, starting with whoever has the object."""
    if name.startswith(_UID):
        return _targetable(g, find_char(g, parse_int(name[1:])))
    for who in (obj.carried_by, obj.worn_by):
        if who is not None and isname(name, who.name) and valid_dg_target(g, who, dg_gods.allow):
            return who
    return _named(g, name, _everyone(g))


def get_char_by_room(g: GameWorld, room: room_data, name: str) -> char_data | None:
    """The first character by name, in the room and then the world."""
    if name.startswith(_UID):
        return _targetable(g, find_char(g, parse_int(name[1:])))
    found = _named(g, name, _people(g, room))
    return found if found is not None else _named(g, name, _everyone(g))


def get_obj_by_obj(g: GameWorld, obj: obj_data, name: str) -> obj_data | None:
    """An object by name, searched from obj outward, and then the world."""
    if name.startswith(_UID):
        return find_obj(g, parse_int(name[1:]))
    if str_eq_nocase(name, "self") or str_eq_nocase(name, "me"):
        return obj
    if obj.contains and (i := get_obj_in_list(g, name, obj.contains)) is not None:
        return i
    if obj.in_obj is not None and isname(name, obj.in_obj.name):
        return obj.in_obj
    if obj.worn_by is not None and (i := get_object_in_equip(g, obj.worn_by, name)) is not None:
        return i
    if obj.carried_by is not None and (i := get_obj_in_list(g, name, obj.carried_by.carrying)) is not None:
        return i
    rm = obj_room(obj)
    room = room_of(g, rm) if rm is not None else None
    if room is not None and (i := get_obj_in_list(g, name, room.contents)) is not None:
        return i
    return get_obj(g, name)


def get_obj_in_room(g: GameWorld, room: room_data, name: str) -> obj_data | None:
    """An object in the room only."""
    if name.startswith(_UID):
        id_ = parse_int(name[1:])
        return next((o for o in _objs(g, room.contents) if o.id == id_), None)
    return next((o for o in _objs(g, room.contents) if isname(name, o.name)), None)


def get_obj_by_room(g: GameWorld, room: room_data, name: str) -> obj_data | None:
    """An object by name, in the room and then the world."""
    if name.startswith(_UID):
        return find_obj(g, parse_int(name[1:]))
    found = next((o for o in _objs(g, room.contents) if isname(name, o.name)), None)
    if found is not None:
        return found
    return next((o for _, o in list(g.objects.visit()) if isname(name, o.name)), None)

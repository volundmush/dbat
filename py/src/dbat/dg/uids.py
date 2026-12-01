"""Finding things for scripts, as the rest of libs/dbat/src/dg/dg_lookup.cpp (and owner.cpp): by UID and by name, as
a mob, an object or a room looks. (The C++ keeps these with the id tables, in dbat.dg.registry; they are here, a layer
up, because they need the game's entities, and the id tables are needed below them.)

A UID names a character, an object or a room, and says which: %actor% gives }C305 (character id 305), an object
}O1300005, a room }R300 (its vnum). The old form, } and a bare number, is still read, by the number's range: a player
or legacy mob below ROOM_ID_BASE, a room from it (its vnum added), an object from OBJ_ID_BASE and a mob from
MOB_ID_BASE. %x.id% still gives that bare number, which remote, rdelete, attach, detach and makeuid read as well.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum, StrEnum

from dbat.consts import (
    ITEM_CONTAINER,
    NUM_WEARS,
    OBJ_ID_BASE,
    OBJ_ID_MAX,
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
    WearFlag,
)
from dbat.dg.diagnostics import context_text, obj_room
from dbat.dg.dispatch import Gods, is_valid_target
from dbat.entities import Character, Object, Room
from dbat.entities.room_utils import room_of
from dbat.registry import id_list
from dbat.structs import GameWorld
from dbat.systems.search import get_number, isname, search_target
from dbat.util.log import mud_log
from dbat.util.stringutils import is_number, parse_int, str_eq_nocase
from dbat.vnum import obj_vnum, raw_or_none, room_vnum

__all__ = [
    "OwnerKind",
    "OwnerRef",
    "Uid",
    "UidKind",
    "can_wear_on_pos",
    "character_by_uid",
    "character_uid",
    "count_items",
    "find_by_uid",
    "find_character_anywhere",
    "find_in_list",
    "find_object_anywhere",
    "find_room",
    "get_char_by_obj",
    "get_char_by_room",
    "get_char_in_room",
    "get_char_near_obj",
    "get_obj_by_obj",
    "get_obj_by_room",
    "get_obj_in_room",
    "get_obj_near_obj",
    "get_object_in_equip",
    "object_by_id",
    "object_by_uid",
    "object_uid",
    "players_in_room",
    "room_by_uid",
    "room_uid",
    "uid_text",
    "wear_position",
]

type owner_ptr = Character | Object | Room

_UID = chr(UID_CHAR)


class UidKind(StrEnum):
    CHARACTER = "C"
    OBJECT = "O"
    ROOM = "R"


@dataclass(frozen=True, slots=True)
class Uid:
    """What a script's UID names: a character or object by its id, or a room by its vnum."""

    kind: UidKind
    id: int

    def __str__(self) -> str:
        return _UID + self.kind + str(self.id)

    @staticmethod
    def of(thing: Character | Object | Room) -> Uid:
        if isinstance(thing, Character):
            return Uid(UidKind.CHARACTER, thing.id)
        if isinstance(thing, Object):
            return Uid(UidKind.OBJECT, thing.id)
        return Uid(UidKind.ROOM, thing.number.value)

    @staticmethod
    def by_number(n: int) -> Uid | None:
        """The old UID n, by its range (None if negative)."""
        if n < 0:
            return None
        if n < ROOM_ID_BASE:
            return Uid(UidKind.CHARACTER, n)
        if n < OBJ_ID_BASE:
            return Uid(UidKind.ROOM, n - ROOM_ID_BASE)
        if n <= OBJ_ID_MAX:
            return Uid(UidKind.OBJECT, n)
        return Uid(UidKind.CHARACTER, n)

    @staticmethod
    def parse(text: str, bare: bool = False) -> Uid | None:
        """The UID text is, if it starts with }: }C305, }O1300005, }R300 (the letter in either case), or the old
        }12345. If bare, a number above 0 is one too, by the old ranges. None if text isn't one."""
        if text.startswith(_UID):
            rest = text[1:]
            if (letter := rest[:1].upper()) in ("C", "O", "R"):  # (a command's argument may come lowercased)
                return Uid(UidKind(letter), parse_int(rest[1:]))
            n = parse_int(rest)
            return Uid.by_number(n) or Uid(UidKind.CHARACTER, n)  # (a negative one names no one)
        if bare and (n := parse_int(text)) > 0:
            return Uid.by_number(n)
        return None


def uid_text(thing: Character | Object | Room) -> str:
    """thing's UID as a script sees it, as in %actor%."""
    return str(Uid.of(thing))


def character_uid(id_: int) -> str:
    return str(Uid(UidKind.CHARACTER, id_))


def object_uid(id_: int) -> str:
    return str(Uid(UidKind.OBJECT, id_))


def room_uid(vnum: room_vnum | None) -> str:
    """The room's UID (for none, the void's)."""
    return str(Uid(UidKind.ROOM, vnum.value if vnum is not None else 0))


class OwnerKind(IntEnum):
    mob = 0
    obj = 1
    room = 2


@dataclass(slots=True)
class OwnerRef:
    """(owner.cpp) What a waiting script runs on, by kind and UID, to find again when the wait is over."""

    kind: OwnerKind = OwnerKind.mob
    id: int = 0

    @staticmethod
    def of(go: owner_ptr) -> OwnerRef:
        return OwnerRef(go.owner_kind(), go.uid)

    def resolve(self, g: GameWorld) -> owner_ptr | None:
        if self.kind == OwnerKind.mob:
            return g.characters.find(self.id)
        if self.kind == OwnerKind.obj:
            return g.objects.find(self.id)
        return room_of(g, room_vnum(self.id - ROOM_ID_BASE))


def _log_lookup_miss(g: GameWorld, what: str, kind: str, uid: Uid) -> None:
    mud_log("{}: no {} with uid {} (next mob uid {:d}, next obj uid {:d}){}", what, kind, str(uid), g.max_mob_id,
            g.max_obj_id, context_text(g))  # fmt: skip


def character_by_uid(g: GameWorld, uid: Uid) -> Character | None:
    """The character uid names (none, quietly, if it names something else)."""
    if uid.kind is not UidKind.CHARACTER:
        return None
    ch = g.characters.find(uid.id)
    if ch is None:
        _log_lookup_miss(g, "find_char", "character", uid)
    return ch


def object_by_uid(g: GameWorld, uid: Uid) -> Object | None:
    """The object uid names (none, quietly, if it names something else)."""
    if uid.kind is not UidKind.OBJECT:
        return None
    obj = g.objects.find(uid.id)
    if obj is None:
        _log_lookup_miss(g, "find_obj", "object", uid)
    return obj


def object_by_id(g: GameWorld, id_: int) -> Object | None:
    """The object of that id (a miss logged, as by UID)."""
    return object_by_uid(g, Uid(UidKind.OBJECT, id_))


def room_by_uid(g: GameWorld, uid: Uid) -> Room | None:
    """The room uid names."""
    return room_of(g, room_vnum(uid.id)) if uid.kind is UidKind.ROOM and uid.id >= 0 else None


def find_by_uid(g: GameWorld, uid: Uid) -> Character | Object | Room | None:
    """Whatever uid names."""
    if uid.kind is UidKind.CHARACTER:
        return character_by_uid(g, uid)
    if uid.kind is UidKind.OBJECT:
        return object_by_uid(g, uid)
    return room_by_uid(g, uid)


def _is_object(uid: Uid, obj: Object) -> bool:
    return uid.kind is UidKind.OBJECT and uid.id == obj.id


def players_in_room(g: GameWorld, vnum: room_vnum) -> int:
    """How many are in the room."""
    from dbat.dg.diagnostics import script_log

    room = room_of(g, vnum)
    if room is None:
        script_log(g, "people.vnum: world[rnum] does not exist")
        return -1
    return len(room.people)


def _objs(g: GameWorld, list_: id_list) -> list[Object]:
    """The objects of the list, newest first, as they are now (whatever goes meanwhile is passed over)."""
    out: list[Object] = []
    for id_ in list_.ids():
        o = g.objects.find(id_)
        if o is not None:
            out.append(o)
    return out


def _people(g: GameWorld, room: Room | None) -> list[Character]:
    if room is None:
        return []
    out: list[Character] = []
    for id_ in room.people.ids():
        c = g.characters.find(id_)
        if c is not None:
            out.append(c)
    return out


def count_items(g: GameWorld, item: str, list_: id_list) -> int:
    """How many objects in list, and in the containers in it, item names: by UID, by vnum or by name. (Jamie
    Nelson; by vnum, and the count, Welcor)"""
    count = 0
    if not item:
        return 0
    for i in _objs(g, list_):
        if (uid := Uid.parse(item)) is not None:
            if _is_object(uid, i):
                count += 1
        elif is_number(item):  # by vnum (quirk: -1 matches an object with no prototype)
            if raw_or_none(i.item_number) == parse_int(item):
                count += 1
        elif isname(item, i.name):
            count += 1
        if i.type_flag == ITEM_CONTAINER:
            count += count_items(g, item, i.contains)
    return count


def find_in_list(g: GameWorld, name: str, list_: id_list) -> Object | None:
    if (uid := Uid.parse(name)) is not None:
        return next((i for i in _objs(g, list_) if _is_object(uid, i)), None)
    return next((i for i in _objs(g, list_) if isname(name, i.name)), None)


def get_object_in_equip(g: GameWorld, ch: Character, name: str) -> Object | None:
    if (uid := Uid.parse(name)) is not None:
        return next((o for o in ch.worn if o is not None and _is_object(uid, o)), None)
    if is_number(name):
        ovnum = obj_vnum(parse_int(name))
        return next((o for o in ch.worn if o is not None and o.item_number == ovnum), None)
    t = search_target(name)
    number = get_number(t)
    if not number:
        return None
    n = 0
    for j in range(NUM_WEARS):
        if n > number:
            break
        o = ch.worn[j]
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


def wear_position(arg: str) -> int:
    """A wear position by its number or name ('held', 'light' and 'wield' too - Welcor), or -1."""
    if is_number(arg):
        i = parse_int(arg)
        if 0 <= i < NUM_WEARS:
            return i
    return next((where for pos, where in _EQ_POS if str_eq_nocase(pos, arg)), -1)


_WEAR_ON = {WEAR_WIELD1: WearFlag.WIELD, WEAR_WIELD2: WearFlag.TAKE, WEAR_FINGER_R: WearFlag.FINGER,
            WEAR_FINGER_L: WearFlag.FINGER, WEAR_NECK_1: WearFlag.NECK, WEAR_NECK_2: WearFlag.NECK,
            WEAR_BODY: WearFlag.BODY, WEAR_HEAD: WearFlag.HEAD, WEAR_LEGS: WearFlag.LEGS, WEAR_FEET: WearFlag.FEET,
            WEAR_HANDS: WearFlag.HANDS, WEAR_ARMS: WearFlag.ARMS, WEAR_ABOUT: WearFlag.ABOUT,
            WEAR_WAIST: WearFlag.WAIST, WEAR_WRIST_R: WearFlag.WRIST, WEAR_WRIST_L: WearFlag.WRIST,
            WEAR_BACKPACK: WearFlag.PACK, WEAR_EAR_R: WearFlag.EAR, WEAR_EAR_L: WearFlag.EAR,
            WEAR_SH: WearFlag.SH, WEAR_EYE: WearFlag.EYE}  # fmt: skip


def can_wear_on_pos(obj: Object, pos: int) -> bool:
    flag = _WEAR_ON.get(pos)
    return flag is not None and flag in obj.wear_flags


def _targetable(g: GameWorld, ch: Character | None) -> Character | None:
    return ch if ch is not None and is_valid_target(g, ch, Gods.allow) else None


def _named(g: GameWorld, name: str, chars: list[Character]) -> Character | None:
    return next((c for c in chars if isname(name, c.name) and is_valid_target(g, c, Gods.allow)), None)


def _everyone(g: GameWorld) -> list[Character]:
    return [c for _, c in list(g.characters.visit())]


def find_character_anywhere(g: GameWorld, name: str) -> Character | None:
    """The first character in the world by name, or by UID."""
    if (uid := Uid.parse(name)) is not None:
        return _targetable(g, character_by_uid(g, uid))
    return _named(g, name, _everyone(g))


def get_char_near_obj(g: GameWorld, obj: Object, name: str) -> Character | None:
    """A character in the same room as the object."""
    if (uid := Uid.parse(name)) is not None:
        return _targetable(g, character_by_uid(g, uid))
    num = obj_room(obj)
    return _named(g, name, _people(g, room_of(g, num))) if num is not None else None


def get_char_in_room(g: GameWorld, room: Room | None, name: str) -> Character | None:
    if (uid := Uid.parse(name)) is not None:
        return _targetable(g, character_by_uid(g, uid))
    return _named(g, name, _people(g, room))


def get_obj_near_obj(g: GameWorld, obj: Object, name: str) -> Object | None:
    """An object in, around, or in the room of, obj."""
    if str_eq_nocase(name, "self") or str_eq_nocase(name, "me"):
        return obj
    if obj.contains:  # is it inside ?
        i = find_in_list(g, name, obj.contains)
        if i is not None:
            return i
    if obj.in_obj is not None:  # or outside ?
        if (uid := Uid.parse(name)) is not None:
            if _is_object(uid, obj.in_obj):
                return obj.in_obj
        elif isname(name, obj.in_obj.name):
            return obj.in_obj
    elif obj.worn_by is not None and (i := get_object_in_equip(g, obj.worn_by, name)) is not None:  # or worn ?
        return i
    elif obj.carried_by is not None and (i := find_in_list(g, name, obj.carried_by.carrying)) is not None:
        return i  # or carried ?
    elif (rm := obj_room(obj)) is not None:
        room = room_of(g, rm)
        if room is not None:
            i = find_in_list(g, name, room.contents)  # check the floor
            if i is not None:
                return i
        for ch in _people(g, room):  # check peoples' inventory
            i = get_object_in_equip(g, ch, name)
            if i is not None:
                return i
    return None


def find_object_anywhere(g: GameWorld, name: str) -> Object | None:
    """The object in the world with that name, or UID."""
    if (uid := Uid.parse(name)) is not None:
        return object_by_uid(g, uid)
    return next((o for _, o in list(g.objects.visit()) if isname(name, o.name)), None)


def find_room(g: GameWorld, name: str) -> Room | None:
    """A room by UID or vnum."""
    if (uid := Uid.parse(name)) is not None:
        return room_by_uid(g, uid)
    return room_of(g, room_vnum(parse_int(name)))


def get_char_by_obj(g: GameWorld, obj: Object, name: str) -> Character | None:
    """The first character in the world by name, starting with whoever has the object."""
    if (uid := Uid.parse(name)) is not None:
        return _targetable(g, character_by_uid(g, uid))
    for who in (obj.carried_by, obj.worn_by):
        if who is not None and isname(name, who.name) and is_valid_target(g, who, Gods.allow):
            return who
    return _named(g, name, _everyone(g))


def get_char_by_room(g: GameWorld, room: Room, name: str) -> Character | None:
    """The first character by name, in the room and then the world."""
    if (uid := Uid.parse(name)) is not None:
        return _targetable(g, character_by_uid(g, uid))
    found = _named(g, name, _people(g, room))
    return found if found is not None else _named(g, name, _everyone(g))


def get_obj_by_obj(g: GameWorld, obj: Object, name: str) -> Object | None:
    """An object by name, searched from obj outward, and then the world."""
    if (uid := Uid.parse(name)) is not None:
        return object_by_uid(g, uid)
    if str_eq_nocase(name, "self") or str_eq_nocase(name, "me"):
        return obj
    if obj.contains and (i := find_in_list(g, name, obj.contains)) is not None:
        return i
    if obj.in_obj is not None and isname(name, obj.in_obj.name):
        return obj.in_obj
    if obj.worn_by is not None and (i := get_object_in_equip(g, obj.worn_by, name)) is not None:
        return i
    if obj.carried_by is not None and (i := find_in_list(g, name, obj.carried_by.carrying)) is not None:
        return i
    rm = obj_room(obj)
    room = room_of(g, rm) if rm is not None else None
    if room is not None and (i := find_in_list(g, name, room.contents)) is not None:
        return i
    return find_object_anywhere(g, name)


def get_obj_in_room(g: GameWorld, room: Room, name: str) -> Object | None:
    """An object in the room only."""
    if (uid := Uid.parse(name)) is not None:
        return next((o for o in _objs(g, room.contents) if _is_object(uid, o)), None)
    return next((o for o in _objs(g, room.contents) if isname(name, o.name)), None)


def get_obj_by_room(g: GameWorld, room: Room, name: str) -> Object | None:
    """An object by name, in the room and then the world."""
    if (uid := Uid.parse(name)) is not None:
        return object_by_uid(g, uid)
    found = next((o for o in _objs(g, room.contents) if isname(name, o.name)), None)
    if found is not None:
        return found
    return next((o for _, o in list(g.objects.visit()) if isname(name, o.name)), None)

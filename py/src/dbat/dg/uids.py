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
    OBJ_ID_BASE,
    OBJ_ID_MAX,
    ROOM_ID_BASE,
    UID_CHAR,
    ItemType,
    WearFlag,
    WearSlot,
)
from dbat.dg.diagnostics import context_text, obj_room
from dbat.dg.dispatch import Gods, is_valid_target
from dbat.entities import Character, Object, Room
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
    "character_named",
    "character_uid",
    "count_items",
    "everyone",
    "find_in_list",
    "get_char_by_obj",
    "get_char_by_room",
    "get_char_in_room",
    "get_char_near_obj",
    "get_obj_by_obj",
    "get_obj_by_room",
    "get_obj_in_room",
    "get_obj_near_obj",
    "get_object_in_equip",
    "log_lookup_miss",
    "object_uid",
    "players_in_room",
    "room_uid",
    "targetable_character",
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
        return g.room(room_vnum(self.id - ROOM_ID_BASE))


def log_lookup_miss(g: GameWorld, what: str, kind: str, uid: Uid) -> None:
    mud_log("{}: no {} with uid {} (next mob uid {:d}, next obj uid {:d}){}", what, kind, str(uid), g.max_mob_id,
            g.max_obj_id, context_text(g))  # fmt: skip


def _is_object(uid: Uid, obj: Object) -> bool:
    return uid.kind is UidKind.OBJECT and uid.id == obj.id


def players_in_room(g: GameWorld, vnum: room_vnum) -> int:
    """How many are in the room."""
    from dbat.dg.diagnostics import script_log

    room = g.room(vnum)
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
        if i.type_flag == ItemType.CONTAINER:
            count += count_items(g, item, i.contains)
    return count


def find_in_list(g: GameWorld, name: str, list_: id_list) -> Object | None:
    if (uid := Uid.parse(name)) is not None:
        return next((i for i in _objs(g, list_) if _is_object(uid, i)), None)
    return next((i for i in _objs(g, list_) if isname(name, i.name)), None)


def get_object_in_equip(ch: Character, name: str) -> Object | None:
    if (uid := Uid.parse(name)) is not None:
        return next((o for o in ch.equipment if _is_object(uid, o)), None)
    if is_number(name):
        ovnum = obj_vnum(parse_int(name))
        return next((o for o in ch.equipment if o.item_number == ovnum), None)
    t = search_target(name)
    number = get_number(t)
    if not number:
        return None
    n = 0
    for j in WearSlot:
        if n > number:
            break
        o = ch.equipment[j]
        if o is not None and isname(t.name, o.name):
            n += 1
            if n == number:
                return o
    return None


_EQ_POS = (
    ("hold", WearSlot.OFFHAND),
    ("held", WearSlot.OFFHAND),
    ("light", WearSlot.OFFHAND),
    ("wield", WearSlot.WIELD),
    ("rfinger", WearSlot.FINGER_RIGHT),
    ("lfinger", WearSlot.FINGER_LEFT),
    ("neck1", WearSlot.NECK_1),
    ("neck2", WearSlot.NECK_2),
    ("body", WearSlot.BODY),
    ("head", WearSlot.HEAD),
    ("legs", WearSlot.LEGS),
    ("feet", WearSlot.FEET),
    ("hands", WearSlot.HANDS),
    ("arms", WearSlot.ARMS),
    ("shield", WearSlot.OFFHAND),
    ("about", WearSlot.ABOUT),
    ("waist", WearSlot.WAIST),
    ("rwrist", WearSlot.WRIST_RIGHT),
    ("lwrist", WearSlot.WRIST_LEFT),
    ("backpack", WearSlot.BACKPACK),
    ("rear", WearSlot.EAR_RIGHT),
    ("lear", WearSlot.EAR_LEFT),
    ("shoulders", WearSlot.SHOULDERS),
    ("scouter", WearSlot.EYE),
)


def wear_position(arg: str) -> WearSlot | None:
    """A wear position by its number or name ('held', 'light' and 'wield' too - Welcor), or None."""
    if is_number(arg) and (slot := WearSlot.by_id(parse_int(arg))) is not None:
        return slot
    return next((where for pos, where in _EQ_POS if str_eq_nocase(pos, arg)), None)


_WEAR_ON = {
    WearSlot.WIELD: WearFlag.WIELD,
    WearSlot.OFFHAND: WearFlag.TAKE,
    WearSlot.FINGER_RIGHT: WearFlag.FINGER,
    WearSlot.FINGER_LEFT: WearFlag.FINGER,
    WearSlot.NECK_1: WearFlag.NECK,
    WearSlot.NECK_2: WearFlag.NECK,
    WearSlot.BODY: WearFlag.BODY,
    WearSlot.HEAD: WearFlag.HEAD,
    WearSlot.LEGS: WearFlag.LEGS,
    WearSlot.FEET: WearFlag.FEET,
    WearSlot.HANDS: WearFlag.HANDS,
    WearSlot.ARMS: WearFlag.ARMS,
    WearSlot.ABOUT: WearFlag.ABOUT,
    WearSlot.WAIST: WearFlag.WAIST,
    WearSlot.WRIST_RIGHT: WearFlag.WRIST,
    WearSlot.WRIST_LEFT: WearFlag.WRIST,
    WearSlot.BACKPACK: WearFlag.PACK,
    WearSlot.EAR_RIGHT: WearFlag.EAR,
    WearSlot.EAR_LEFT: WearFlag.EAR,
    WearSlot.SHOULDERS: WearFlag.SH,
    WearSlot.EYE: WearFlag.EYE,
}


def can_wear_on_pos(obj: Object, pos: WearSlot) -> bool:
    flag = _WEAR_ON.get(pos)
    return flag is not None and flag in obj.wear_flags


def targetable_character(g: GameWorld, ch: Character | None) -> Character | None:
    return ch if ch is not None and is_valid_target(ch, Gods.allow) else None


def character_named(g: GameWorld, name: str, chars: list[Character]) -> Character | None:
    return next((c for c in chars if isname(name, c.name) and is_valid_target(c, Gods.allow)), None)


def everyone(g: GameWorld) -> list[Character]:
    return [c for _, c in list(g.characters.visit())]


def get_char_near_obj(obj: Object, name: str) -> Character | None:
    """A character in the same room as the object."""
    g = obj.world
    if (uid := Uid.parse(name)) is not None:
        return targetable_character(g, g.character_by_uid(uid))
    num = obj_room(obj)
    return character_named(g, name, _people(g, g.room(num))) if num is not None else None


def get_char_in_room(g: GameWorld, room: Room | None, name: str) -> Character | None:
    if (uid := Uid.parse(name)) is not None:
        return targetable_character(g, g.character_by_uid(uid))
    return character_named(g, name, _people(g, room))


def get_obj_near_obj(obj: Object, name: str) -> Object | None:
    """An object in, around, or in the room of, obj."""
    g = obj.world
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
    elif obj.worn_by is not None and (i := get_object_in_equip(obj.worn_by, name)) is not None:  # or worn ?
        return i
    elif obj.carried_by is not None and (i := find_in_list(g, name, obj.carried_by.carrying)) is not None:
        return i  # or carried ?
    elif (rm := obj_room(obj)) is not None:
        room = g.room(rm)
        if room is not None:
            i = find_in_list(g, name, room.contents)  # check the floor
            if i is not None:
                return i
        for ch in _people(g, room):  # check peoples' inventory
            i = get_object_in_equip(ch, name)
            if i is not None:
                return i
    return None


def get_char_by_obj(obj: Object, name: str) -> Character | None:
    """The first character in the world by name, starting with whoever has the object."""
    g = obj.world
    if (uid := Uid.parse(name)) is not None:
        return targetable_character(g, g.character_by_uid(uid))
    for who in (obj.carried_by, obj.worn_by):
        if who is not None and isname(name, who.name) and is_valid_target(who, Gods.allow):
            return who
    return character_named(g, name, everyone(g))


def get_char_by_room(room: Room, name: str) -> Character | None:
    """The first character by name, in the room and then the world."""
    g = room.world
    if (uid := Uid.parse(name)) is not None:
        return targetable_character(g, g.character_by_uid(uid))
    found = character_named(g, name, _people(g, room))
    return found if found is not None else character_named(g, name, everyone(g))


def get_obj_by_obj(obj: Object, name: str) -> Object | None:
    """An object by name, searched from obj outward, and then the world."""
    g = obj.world
    if (uid := Uid.parse(name)) is not None:
        return g.object_by_uid(uid)
    if str_eq_nocase(name, "self") or str_eq_nocase(name, "me"):
        return obj
    if obj.contains and (i := find_in_list(g, name, obj.contains)) is not None:
        return i
    if obj.in_obj is not None and isname(name, obj.in_obj.name):
        return obj.in_obj
    if obj.worn_by is not None and (i := get_object_in_equip(obj.worn_by, name)) is not None:
        return i
    if obj.carried_by is not None and (i := find_in_list(g, name, obj.carried_by.carrying)) is not None:
        return i
    rm = obj_room(obj)
    room = g.room(rm) if rm is not None else None
    if room is not None and (i := find_in_list(g, name, room.contents)) is not None:
        return i
    return g.find_object(name)


def get_obj_in_room(room: Room, name: str) -> Object | None:
    """An object in the room only."""
    g = room.world
    if (uid := Uid.parse(name)) is not None:
        return next((o for o in _objs(g, room.contents) if _is_object(uid, o)), None)
    return next((o for o in _objs(g, room.contents) if isname(name, o.name)), None)


def get_obj_by_room(room: Room, name: str) -> Object | None:
    """An object by name, in the room and then the world."""
    g = room.world
    if (uid := Uid.parse(name)) is not None:
        return g.object_by_uid(uid)
    found = next((o for o in _objs(g, room.contents) if isname(name, o.name)), None)
    if found is not None:
        return found
    return next((o for _, o in list(g.objects.visit()) if isname(name, o.name)), None)

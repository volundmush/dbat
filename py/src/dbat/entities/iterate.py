"""Walking the game's entities, as libs/dbat/include/dbat/iterate.hpp.

Each range takes a snapshot of its members when the loop starts, then visits them in order, skipping any that has
been destroyed, or is no longer where it was, by the time its turn comes. Members added during the loop are not
visited. So a loop may extract, move or create entities freely, including the ones it hasn't reached yet.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import TYPE_CHECKING

from dbat.entities.accessors import char_by_id, obj_by_id
from dbat.registry import id_list
from dbat.structs import id_table

if TYPE_CHECKING:
    from dbat.structs import GameWorld, char_data, descriptor_data, obj_data, room_data
    from dbat.vnum import room_vnum

__all__ = [
    "char_followers",
    "char_inventory",
    "char_list",
    "char_list_from",
    "each_affected",
    "each_char",
    "each_desc",
    "each_fighting",
    "each_obj",
    "first_char",
    "first_obj",
    "obj_contents",
    "obj_list",
    "obj_list_from",
    "place_of",
    "room_contents",
    "room_people",
]

type obj_place = tuple[room_vnum | None, int, int, int]


def place_of(o: obj_data) -> obj_place:
    """Where an object is. An object is still in the list being walked if this hasn't changed."""
    return (
        o.in_room,
        o.carried_by.id if o.carried_by is not None else 0,
        o.worn_by.id if o.worn_by is not None else 0,
        o.in_obj.id if o.in_obj is not None else 0,
    )


def _walk[T, K](
    entries: list[tuple[int, K]], resolve: Callable[[int], T | None], where: Callable[[T], K]
) -> Iterator[T]:
    for id_, key in entries:
        x = resolve(id_)
        if x is not None and where(x) == key:
            yield x


def _chars_in_room_list(g: GameWorld, list_: id_list) -> Iterator[char_data]:
    """The characters in list, which must be one room's people."""
    entries: list[tuple[int, room_vnum | None]] = []
    for id_ in list_.ids():
        ch = char_by_id(g, id_)
        if ch is not None:
            entries.append((id_, ch.in_room))
    return _walk(entries, lambda id_: char_by_id(g, id_), lambda ch: ch.in_room)


def _objs_in_content_list(g: GameWorld, list_: id_list) -> Iterator[obj_data]:
    """The objects in list: a room's contents, an inventory or a container's."""
    entries: list[tuple[int, obj_place]] = []
    for id_ in list_.ids():
        o = obj_by_id(g, id_)
        if o is not None:
            entries.append((id_, place_of(o)))
    return _walk(entries, lambda id_: obj_by_id(g, id_), place_of)


def each_char(g: GameWorld) -> Iterator[char_data]:
    """Every character in the game, NPCs and players alike."""
    return _walk([(id_, 0) for id_, _ in g.characters.visit()], lambda id_: char_by_id(g, id_), lambda _: 0)


def each_obj(g: GameWorld) -> Iterator[obj_data]:
    """Every object in the game, wherever it is."""
    return _walk([(id_, 0) for id_, _ in g.objects.visit()], lambda id_: obj_by_id(g, id_), lambda _: 0)


def each_desc(g: GameWorld) -> Iterator[descriptor_data]:
    """Every connection, playing or not."""
    return _walk([(num, 0) for num, _ in g.descriptors.visit()], g.descriptors.find, lambda _: 0)


_NONE = id_list()


def room_people(g: GameWorld, room: room_vnum | room_data | None) -> Iterator[char_data]:
    """The characters in a room (by its vnum, or the room itself)."""
    from dbat.entities.room_utils import room_of
    from dbat.structs import room_data

    r = room if isinstance(room, room_data) else room_of(g, room)
    return _chars_in_room_list(g, r.people if r is not None else _NONE)


def room_contents(g: GameWorld, room: room_vnum | room_data | None) -> Iterator[obj_data]:
    """The objects lying in a room."""
    from dbat.entities.room_utils import room_of
    from dbat.structs import room_data

    r = room if isinstance(room, room_data) else room_of(g, room)
    return _objs_in_content_list(g, r.contents if r is not None else _NONE)


def char_inventory(g: GameWorld, ch: char_data) -> Iterator[obj_data]:
    """What a character carries, not what it wears."""
    return _objs_in_content_list(g, ch.carrying)


def obj_contents(g: GameWorld, obj: obj_data) -> Iterator[obj_data]:
    """What is inside a container."""
    return _objs_in_content_list(g, obj.contains)


def obj_list(g: GameWorld, list_: id_list) -> Iterator[obj_data]:
    """The objects in list: any of the three lists above, for code that is handed one."""
    return _objs_in_content_list(g, list_)


def char_list(g: GameWorld, list_: id_list) -> Iterator[char_data]:
    """The characters in list, which must be a room's people, for code that is handed one."""
    return _chars_in_room_list(g, list_)


def first_obj(g: GameWorld, list_: id_list) -> obj_data | None:
    """The newest member of a list, as the head of the old linked lists was, or None if it is empty."""
    return obj_by_id(g, list_.newest()) if list_ else None


def first_char(g: GameWorld, list_: id_list) -> char_data | None:
    return char_by_id(g, list_.newest()) if list_ else None


def char_followers(g: GameWorld, ch: char_data) -> Iterator[char_data]:
    """The characters following ch; one who has stopped following ch by their turn is passed over."""

    def master_id(f: char_data) -> int:
        from dbat.entities.accessors import char_get_master

        m = char_get_master(g, f)
        return m.id if m is not None else 0

    entries: list[tuple[int, int]] = []
    for id_ in ch.followers.ids():
        f = char_by_id(g, id_)
        if f is not None:
            entries.append((id_, master_id(f)))
    return _walk(entries, lambda id_: char_by_id(g, id_), master_id)


def obj_list_from(g: GameWorld, list_: id_list, start: obj_data | None) -> Iterator[obj_data]:
    """The members of list from start on, newest first: what the old linked lists gave by following start. If start
    isn't a member, just start."""
    entries: list[tuple[int, obj_place]] = []
    if start is None:
        return iter(())
    if not list_.contains(start.id):
        entries.append((start.id, place_of(start)))
        return _walk(entries, lambda id_: obj_by_id(g, id_), place_of)
    on = False
    for id_ in list_.ids():
        on = on or id_ == start.id
        o = obj_by_id(g, id_) if on else None
        if o is not None:
            entries.append((id_, place_of(o)))
    return _walk(entries, lambda id_: obj_by_id(g, id_), place_of)


def char_list_from(g: GameWorld, list_: id_list, start: char_data | None) -> Iterator[char_data]:
    """The same, for a room's people (empty if start isn't one of them)."""
    entries: list[tuple[int, room_vnum | None]] = []
    if start is None:
        return iter(())
    on = False
    for id_ in list_.ids():
        on = on or id_ == start.id
        ch = char_by_id(g, id_) if on else None
        if ch is not None:
            entries.append((id_, ch.in_room))
    return _walk(entries, lambda id_: char_by_id(g, id_), lambda ch: ch.in_room)


def _each_member_of(list_: id_table[char_data]) -> Iterator[char_data]:
    """The characters in a list of them (the fighting, the affected), found through the list itself: a player at the
    menu is unregistered, but their affects still wear off."""
    return _walk([(id_, 0) for id_, _ in list_.visit()], list_.find, lambda _: 0)


def each_fighting(g: GameWorld) -> Iterator[char_data]:
    return _each_member_of(g.combat_list)


def each_affected(g: GameWorld) -> Iterator[char_data]:
    return _each_member_of(g.affect_list)

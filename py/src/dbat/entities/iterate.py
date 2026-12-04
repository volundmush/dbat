"""Walking the game's entities, as libs/dbat/include/dbat/iterate.hpp.

Each range takes a snapshot of its members when the loop starts, then visits them in order, skipping any that has
been destroyed, or is no longer where it was, by the time its turn comes. Members added during the loop are not
visited. So a loop may extract, move or create entities freely, including the ones it hasn't reached yet.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import TYPE_CHECKING

from dbat.registry import id_list
from dbat.structs import id_table

if TYPE_CHECKING:
    from dbat.entities import Character, Object
    from dbat.structs import GameWorld
    from dbat.vnum import room_vnum

__all__ = [
    "char_list_from",
    "chars_in_room_list",
    "each_member_of",
    "obj_list_from",
    "objs_in_content_list",
    "place_of",
    "walk",
]

type obj_place = tuple[room_vnum | None, int, int, int]


def place_of(o: Object) -> obj_place:
    """Where an object is. An object is still in the list being walked if this hasn't changed."""
    return (
        o.in_room,
        o.carried_by.id if o.carried_by is not None else 0,
        o.worn_by.id if o.worn_by is not None else 0,
        o.in_obj.id if o.in_obj is not None else 0,
    )


def walk[T, K](
    entries: list[tuple[int, K]], resolve: Callable[[int], T | None], where: Callable[[T], K]
) -> Iterator[T]:
    for id_, key in entries:
        x = resolve(id_)
        if x is not None and where(x) == key:
            yield x


def chars_in_room_list(g: GameWorld, list_: id_list) -> Iterator[Character]:
    """The characters in list, which must be one room's people."""
    entries: list[tuple[int, room_vnum | None]] = []
    for id_ in list_.ids():
        ch = g.characters.find(id_)
        if ch is not None:
            entries.append((id_, ch.in_room))
    return walk(entries, lambda id_: g.characters.find(id_), lambda ch: ch.in_room)


def objs_in_content_list(g: GameWorld, list_: id_list) -> Iterator[Object]:
    """The objects in list: a room's contents, an inventory or a container's."""
    entries: list[tuple[int, obj_place]] = []
    for id_ in list_.ids():
        o = g.objects.find(id_)
        if o is not None:
            entries.append((id_, place_of(o)))
    return walk(entries, lambda id_: g.objects.find(id_), place_of)


def obj_list_from(g: GameWorld, list_: id_list, start: Object | None) -> Iterator[Object]:
    """The members of list from start on, newest first: what the old linked lists gave by following start. If start
    isn't a member, just start."""
    entries: list[tuple[int, obj_place]] = []
    if start is None:
        return iter(())
    if not list_.contains(start.id):
        entries.append((start.id, place_of(start)))
        return walk(entries, lambda id_: g.objects.find(id_), place_of)
    on = False
    for id_ in list_.ids():
        on = on or id_ == start.id
        o = g.objects.find(id_) if on else None
        if o is not None:
            entries.append((id_, place_of(o)))
    return walk(entries, lambda id_: g.objects.find(id_), place_of)


def char_list_from(g: GameWorld, list_: id_list, start: Character | None) -> Iterator[Character]:
    """The same, for a room's people (empty if start isn't one of them)."""
    entries: list[tuple[int, room_vnum | None]] = []
    if start is None:
        return iter(())
    on = False
    for id_ in list_.ids():
        on = on or id_ == start.id
        ch = g.characters.find(id_) if on else None
        if ch is not None:
            entries.append((id_, ch.in_room))
    return walk(entries, lambda id_: g.characters.find(id_), lambda ch: ch.in_room)


def each_member_of(list_: id_table[Character]) -> Iterator[Character]:
    """The characters in a list of them (the fighting, the affected), found through the list itself: a player at the
    menu is unregistered, but their affects still wear off."""
    return walk([(id_, 0) for id_, _ in list_.visit()], list_.find, lambda _: 0)

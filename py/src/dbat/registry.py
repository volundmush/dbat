"""The game's entity containers, as libs/dbat/include/dbat/registry.hpp.

  vnum_table  entities numbered by vnum (shops, guilds, zones, rooms, prototypes), visited in vnum order
  id_table    entities that come and go, numbered by id (characters, objects, connections, triggers), newest first
  id_list     the members of one container (a room's people or contents, an inventory), by id, newest first

The orders matter: they reach the save files and what players see. A C++ owned<T> is a field of type T | None.
"""

from __future__ import annotations

import bisect
from collections.abc import Callable, Iterator

from dbat.vnum import vnum

__all__ = ["id_list", "id_table", "vnum_table"]


class vnum_table[V: vnum, T]:
    """Entities numbered by vnum. all() takes a snapshot of the vnums when the loop starts, then passes over any
    erased before their turn, as the C++'s does."""

    __slots__ = ("_items", "_make", "_order")

    def __init__(self, make: Callable[[], T]) -> None:
        self._items: dict[V, T] = {}
        self._order: list[V] = []  # the vnums, sorted
        self._make = make  # a new, value-initialized T, for emplace()

    def find(self, v: V) -> T | None:
        """The entity numbered v, or None."""
        return self._items.get(v)

    def emplace(self, v: V) -> T:
        """The entity numbered v, made value-initialized if there wasn't one."""
        item = self._items.get(v)
        if item is None:
            item = self._make()
            self._add(v, item)
        return item

    def insert(self, v: V, item: T) -> T | None:
        """Adds item as v, which must be free: None (and nothing added) if it isn't."""
        if v in self._items:
            return None
        self._add(v, item)
        return item

    def _add(self, v: V, item: T) -> None:
        self._items[v] = item
        bisect.insort(self._order, v)

    def take(self, v: V) -> T | None:
        """Removes the entity numbered v, handing it to the caller."""
        item = self._items.pop(v, None)
        if item is not None:
            del self._order[bisect.bisect_left(self._order, v)]
        return item

    def before(self, v: V) -> T | None:
        """The neighbour before v in vnum order, or None at the start."""
        i = bisect.bisect_left(self._order, v)
        return self._items[self._order[i - 1]] if i > 0 else None

    def after(self, v: V) -> T | None:
        """The neighbour after v in vnum order, or None at the end."""
        i = bisect.bisect_right(self._order, v)
        return self._items[self._order[i]] if i < len(self._order) else None

    def nth(self, n: int) -> V:
        """The vnum in place n of vnum order, from 0."""
        return self._order[n]

    def place(self, v: V) -> int:
        """v's place in vnum order, from 0, or -1."""
        if v not in self._items:
            return -1
        return bisect.bisect_left(self._order, v)

    def clear(self) -> None:
        self._items.clear()
        self._order.clear()

    def __len__(self) -> int:
        return len(self._items)

    def size(self) -> int:
        return len(self._items)

    def empty(self) -> bool:
        return not self._items

    def all(self) -> Iterator[T]:
        """Every entity, in vnum order, from a snapshot of the vnums: one erased before its turn is passed over."""
        for v in list(self._order):
            item = self._items.get(v)
            if item is not None:
                yield item

    def visit(self) -> Iterator[tuple[V, T]]:
        """(vnum, entity) for each, in order, without a snapshot: the table mustn't change meanwhile."""
        return ((v, self._items[v]) for v in self._order)

    def vnums_in(self, lo: V, hi: V) -> list[V]:
        """The vnums from lo to hi that are in use, in order."""
        return self._order[bisect.bisect_left(self._order, lo) : bisect.bisect_right(self._order, hi)]

    def vnums(self) -> list[V]:
        """Every vnum, in order, as they are now."""
        return list(self._order)


class id_table[T]:
    """Entities numbered by id, which the table doesn't own: kept in the order they were added, visited newest
    first."""

    __slots__ = ("_items",)

    def __init__(self) -> None:
        self._items: dict[int, T] = {}  # oldest first: a dict keeps the order things were added in

    def find(self, id_: int | None) -> T | None:
        """The entity with this id, or None (as for None, nobody's)."""
        return self._items.get(id_) if id_ is not None else None

    def add(self, id_: int, item: T) -> bool:
        """Adds item as the newest. False if the id is taken, or isn't positive."""
        if id_ <= 0 or id_ in self._items:
            return False
        self._items[id_] = item
        return True

    def remove(self, id_: int, item: T) -> bool:
        """Removes item, if it is the one with this id."""
        if self._items.get(id_) is not item:
            return False
        del self._items[id_]
        return True

    def __len__(self) -> int:
        return len(self._items)

    def size(self) -> int:
        return len(self._items)

    def empty(self) -> bool:
        return not self._items

    def newest(self) -> T | None:
        """The entity added most recently that is still here, or None."""
        return next(reversed(self._items.values()), None)

    def ids(self) -> list[int]:
        """Every id, newest first, as they are now."""
        return list(reversed(self._items))

    def visit(self) -> Iterator[tuple[int, T]]:
        """(id, entity) for each, newest first, without a snapshot: the table mustn't change meanwhile."""
        return reversed(self._items.items())

    def clear(self) -> None:
        self._items.clear()


class id_list:
    """The members of one container, by id, newest first. A member that isn't registered in an id_table can't be
    found from its id, so whatever goes into a container must be."""

    __slots__ = ("_ids",)

    def __init__(self) -> None:
        self._ids: list[int] = []  # oldest first

    def add(self, id_: int) -> None:
        """Adds id as the newest member."""
        self._ids.append(id_)

    def remove(self, id_: int) -> bool:
        """Removes id (the newest, if it is in twice), keeping the others in order. False if it wasn't a member."""
        for i in range(len(self._ids) - 1, -1, -1):
            if self._ids[i] == id_:
                del self._ids[i]
                return True
        return False

    def place_after(self, id_: int, anchor: int) -> None:
        """Moves member id to just after anchor, newest first, where the old lists spliced it in."""
        self.remove(id_)
        for i in range(len(self._ids) - 1, -1, -1):
            if self._ids[i] == anchor:
                self._ids.insert(i, id_)
                return
        self._ids.append(id_)

    def has_duplicates(self) -> bool:
        """Does any id appear twice? A container holds each member once."""
        return len(set(self._ids)) != len(self._ids)

    def contains(self, id_: int) -> bool:
        return id_ in self._ids

    def empty(self) -> bool:
        return not self._ids

    def __bool__(self) -> bool:
        return bool(self._ids)

    def __len__(self) -> int:
        return len(self._ids)

    def size(self) -> int:
        return len(self._ids)

    def newest(self) -> int:
        """The newest member, or 0 if there are none."""
        return self._ids[-1] if self._ids else 0

    def after(self, id_: int) -> int:
        """The member after id, newest first, or 0 if id is the oldest or not a member."""
        for i in range(len(self._ids) - 1, -1, -1):
            if self._ids[i] == id_:
                return self._ids[i - 1] if i > 0 else 0
        return 0

    def ids(self) -> list[int]:
        """The members, newest first, as they are now."""
        return self._ids[::-1]

    def ids_oldest_first(self) -> list[int]:
        return list(self._ids)

    def clear(self) -> None:
        self._ids.clear()

    def copy(self) -> id_list:
        out = id_list()
        out._ids = list(self._ids)
        return out

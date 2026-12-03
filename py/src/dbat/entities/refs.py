"""References to a character or an object by id: who someone is fighting, what they're sitting on."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Literal, Self, overload

if TYPE_CHECKING:
    from dbat.entities.character import Character
    from dbat.entities.object import Object

__all__ = ["Ref", "character_ref", "object_ref"]


class Ref[T: (Character, Object)]:
    """`fighting = character_ref()` beside a field `fighting_uid: int | None`: reading fighting is the entity with that
    id, or None if it's None or names none in the game now; setting it, which is the one place a reference changes,
    sets the id."""

    __slots__ = ("_field", "_table")

    def __init__(self, table: Literal["characters", "objects"]) -> None:
        self._table = table
        self._field = ""

    def __set_name__(self, owner: type, name: str) -> None:
        self._field = f"{name}_uid"

    @overload
    def __get__(self, entity: None, owner: type) -> Self: ...
    @overload
    def __get__(self, entity: Any, owner: type) -> T | None: ...
    def __get__(self, entity: Any, owner: type) -> Self | T | None:
        if entity is None:
            return self
        uid = getattr(entity, self._field)
        return getattr(entity.world, self._table).find(uid) if uid is not None else None

    def __set__(self, entity: Any, v: T | None) -> None:
        setattr(entity, self._field, (v.id or None) if v is not None else None)  # (one with no id can't be found)


def character_ref() -> Ref[Character]:
    return Ref("characters")


def object_ref() -> Ref[Object]:
    return Ref("objects")

"""The fields a script reads off a character, object or room, as in %actor.gold% or %self.room% (PYTHON_PORT.md §8.9;
libs/dbat/src/dg/fields_char.cpp, fields_obj.cpp and fields_room.cpp).

Each of Character, Object and Room answers entity.script_field(name, arg, reader), the same on all three: the name is
looked up in the class's own table, SCRIPT_FIELDS, which character.py, object.py and room.py fill. A field given an
argument in brackets, as in %actor.gold(10)%, may change the entity as well. A field's function gives None when the
field turns out not to be one after all (a few take an argument that makes them so); then, or for a name not in the
table, the kind's fallback has the last word: its global variables, and failing that it gives nothing and is logged.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, overload

from dbat.consts import ScriptType
from dbat.entities.field_paths import get_path
from dbat.util.ctype import lower
from dbat.util.formatting import str_format

if TYPE_CHECKING:
    from dbat.dg.triggers import Trigger, owner_ptr
    from dbat.structs import GameWorld

__all__ = ["FieldQuery", "FieldReader", "FieldTable", "number", "read_field", "yes_no"]


@dataclass(slots=True)
class FieldReader:
    """Whose script reads a field: its owner, the trigger running, and the owner's trigger type (for the logs)."""

    go: owner_ptr
    trig: Trigger | None
    type: ScriptType


@dataclass(slots=True)
class FieldQuery:
    """One field being read: who asks, the field's name, and its argument in brackets ("" if none)."""

    g: GameWorld
    go: owner_ptr  # whose script reads it
    trig: Trigger | None
    type: ScriptType  # go's trigger type, for the logs
    field: str
    subfield: str

    def has_arg(self) -> bool:
        return bool(self.subfield)


type FieldFunction[E] = Callable[[FieldQuery, E], str | None]


class FieldTable[E]:
    """A class's script fields, by name (without regard to case), and what reads a name it doesn't have: as
    cls.SCRIPT_FIELDS. Registered as

        fields = FieldTable(Character, unknown)
        fields.path("alias", "name")                # the entity's field at that path, as text
        fields("cha", lambda q, c: ...)             # a function of the query and the entity

        @fields("align")
        def _align(q: FieldQuery, c: Character) -> str: ...
    """

    __slots__ = ("_fields", "_paths", "before", "unknown")

    def __init__(self, cls: type[E], unknown: Callable[[FieldQuery, E, bool], str],
                 before: FieldFunction[E] | None = None) -> None:  # fmt: skip
        """unknown(q, entity, in_table) reads what the table doesn't (in_table: whether the name was there, its
        function having given None); before, if any, is asked first, and has the field if it gives other than
        None."""
        self._fields: dict[str, FieldFunction[E]] = {}
        self._paths: dict[str, str] = {}
        self.unknown = unknown
        self.before = before
        cls.SCRIPT_FIELDS = self  # pyright: ignore[reportAttributeAccessIssue]

    @overload
    def __call__(self, name: str) -> Callable[[FieldFunction[E]], FieldFunction[E]]: ...
    @overload
    def __call__(self, name: str, get: FieldFunction[E]) -> FieldFunction[E]: ...

    def __call__(self, name: str, get: FieldFunction[E] | None = None) -> Any:
        """Registers get as the field name; without get, a decorator that does."""
        if get is None:

            def register(f: FieldFunction[E]) -> FieldFunction[E]:
                return self(name, f)

            return register
        key = lower(name)
        assert key not in self._fields, f"script field {name} twice"
        self._fields[key] = get
        return get

    def path(self, name: str, path: str) -> None:
        """The field name is the entity's field at path (dbat.entities.field_paths), as text."""
        self(name, lambda q, e: _text(get_path(e, path)))
        self._paths[lower(name)] = path

    def get(self, name: str) -> FieldFunction[E] | None:
        return self._fields.get(lower(name))

    def names(self) -> list[str]:
        return list(self._fields)

    def paths(self) -> dict[str, str]:
        """The fields that are paths, and their paths."""
        return dict(self._paths)

    def read(self, q: FieldQuery, entity: E) -> str:
        if self.before is not None:
            value = self.before(q, entity)
            if value is not None:
                return value
        get = self.get(q.field)
        if get is not None:
            value = get(q, entity)
            if value is not None:
                return value
        return self.unknown(q, entity, get is not None)


def _text(value: object) -> str:
    return value if isinstance(value, str) else number(int(value))  # pyright: ignore[reportArgumentType]


def number(n: int) -> str:
    return str_format("{:d}", n)


def yes_no(b: bool) -> str:
    return "1" if b else "0"


def read_field(entity: Any, name: str, arg: str, reader: FieldReader) -> str:
    """entity.script_field(): the field name (with arg) of entity, as reader's script reads it."""
    q = FieldQuery(entity.world, reader.go, reader.trig, reader.type, name, arg)
    return entity.SCRIPT_FIELDS.read(q, entity)


# the tables (aliased: "object" would hide the builtin here)
from dbat.dg.fields import character as _character  # noqa: E402, F401  # pyright: ignore[reportUnusedImport]
from dbat.dg.fields import object as _object  # noqa: E402, F401  # pyright: ignore[reportUnusedImport]
from dbat.dg.fields import room as _room  # noqa: E402, F401  # pyright: ignore[reportUnusedImport]

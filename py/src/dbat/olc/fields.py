"""What the OLC edits, described once per field (PORT_HISTORY.md §8.16): each kind of thing has a table of its editable
fields (fields_of(SocialMessages)), giving each one's attribute, kind, limits, label and help. The editors read and
check what a builder types through them, and admin mode (§7.2) will build its generic list, show and set from the same
tables.

A field's attribute may be a path ("exit.dclock"); its value is read and set on the thing being edited."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum, auto
from typing import Any

from dbat.consts import ContextHelp
from dbat.util.stringutils import parse_int

__all__ = ["REFUSED", "Field", "FieldKind", "fields", "fields_of"]


class FieldKind(Enum):
    TEXT = auto()  # a line of text
    TEXT_BLOCK = auto()  # lines, written in the text editor
    NUMBER = auto()  # a whole number, between low and high
    DECIMAL = auto()  # a number with a fraction
    CHOICE = auto()  # one member of an enum, chosen by its id
    FLAGS = auto()  # a set of flags of a family, each toggled
    TOGGLE = auto()  # on or off
    VNUM = auto()  # the number of a thing of some kind
    LIST = auto()  # a list of things, edited in a menu of its own


class _Refused:
    """What Field.read() gives for text it won't take"""

    def __repr__(self) -> str:
        return "REFUSED"


REFUSED = _Refused()


@dataclass(frozen=True, slots=True)
class Field:
    """One editable field. read() turns what was typed into its value, or REFUSED; the editor says why."""

    attr: str
    kind: FieldKind
    label: str
    help: ContextHelp | None = None
    choices: type[Enum] | None = None  # a CHOICE's or FLAGS' family
    low: int | None = None  # a NUMBER's least
    high: int | None = None  # and most
    limit: int | None = None  # a TEXT's longest
    one_word: bool = False  # a TEXT that may not hold a space
    empty_is_none: bool = False  # a TEXT for which nothing typed is None
    clean: Callable[[str], str] | None = None  # what is done to a TEXT before it is kept

    def get(self, thing: object) -> Any:
        for name in self.attr.split("."):
            thing = getattr(thing, name)
        return thing

    def set(self, thing: object, value: object) -> None:
        *path, last = self.attr.split(".")
        for name in path:
            thing = getattr(thing, name)
        setattr(thing, last, value)

    def clamp(self, n: int) -> int:
        """n within the field's low and high"""
        if self.low is not None and n < self.low:
            return self.low
        if self.high is not None and n > self.high:
            return self.high
        return n

    def read(self, text: str) -> Any:
        """The value text gives, or REFUSED."""
        match self.kind:
            case FieldKind.TEXT:
                if not text:
                    return None if self.empty_is_none else REFUSED
                if self.one_word and " " in text:
                    return REFUSED
                if self.clean is not None:
                    text = self.clean(text)
                return text if self.limit is None else text[: self.limit]
            case FieldKind.NUMBER:
                if not text:
                    return REFUSED
                n = parse_int(text)
                if (self.low is not None and n < self.low) or (self.high is not None and n > self.high):
                    return REFUSED
                return n
            case FieldKind.CHOICE:
                by_id: Callable[[int], Enum | None] = getattr(_choices(self), "by_id")  # noqa: B009 - every family has one
                member = by_id(parse_int(text)) if text else None
                return REFUSED if member is None else member
            case _:
                raise NotImplementedError(f"{self.kind} is read by its own editor")


def _choices(field: Field) -> type[Enum]:
    assert field.choices is not None, field.attr
    return field.choices


_TABLES: dict[type, tuple[Field, ...]] = {}


def fields(kind: type, *table: Field) -> tuple[Field, ...]:
    """The fields of kind, registered for fields_of()."""
    _TABLES[kind] = table
    return table


def fields_of(kind: type) -> tuple[Field, ...]:
    """kind's editable fields (none, if no editor has described them)."""
    return _TABLES.get(kind, ())

"""Records kept as "<tag>: <value>" lines, a field to a line (PORT_HISTORY.md §8.15): each field described once, as a
TagField, by how its value is read and written, so a kind's table is the whole of its format."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

from dbat.legacy.text import scanf

__all__ = ["TagField", "dumps_tagged", "number_field", "read_tagged"]


@dataclass(frozen=True, slots=True)
class TagField[R]:
    """A field of an R: its tag, how its value is read (from the text after the ":"; False if it can't be), and how
    it is written (the text after the ":", or None to leave the line out)."""

    tag: str
    read: Callable[[R, str], bool]
    write: Callable[[R], str | None]


def number_field(tag: str, attr: str, from_file: Callable[[int], Any] = int,
                 to_file: Callable[[Any], int] = int) -> TagField[Any]:  # fmt: skip
    """ "<tag>: <number>", the number read as %lld into the record's attribute attr, through from_file (and written
    back through to_file)."""

    def read(record: Any, text: str) -> bool:
        (n,) = scanf(text, "%lld")
        if n is None:
            return False
        setattr(record, attr, from_file(n))
        return True

    return TagField(tag, read, lambda record: f" {to_file(getattr(record, attr)):d}")


def read_tagged[R](record: R, table: Iterable[TagField[R]], line: str) -> TagField[R] | bool | None:
    """line, "<tag>: <value>", read into record by its field in table: the field if it was read, False if the field
    couldn't read its value, None if the line names no field."""
    colon = line.find(":")
    if colon == -1:
        return None
    field = next((f for f in table if f.tag == line[:colon]), None)
    if field is None:
        return None
    return field if field.read(record, line[colon + 1 :]) else False


def dumps_tagged[R](record: R, table: Iterable[TagField[R]]) -> str:
    """record's lines, a field to a line in the table's order (each field that has one)."""
    return "".join(f"{f.tag}:{text}\n" for f in table if (text := f.write(record)) is not None)

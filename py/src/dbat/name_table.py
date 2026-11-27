"""A table of names read by number, as libs/dbat/include/dbat/name_table.hpp.

The C++ tables were arrays of C strings ended by a "\\n", and the game indexes them with numbers it doesn't always
check: one at the end read the "\\n", one past it whatever memory followed. So a name past the end is "\\n" (quirk),
and so is one at a negative number (which the C++ makes a huge size_t).
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence

__all__ = ["name_table", "type_name"]


class name_table(Sequence[str]):
    __slots__ = ("_names",)

    def __init__(self, names: Sequence[str]) -> None:
        self._names = tuple(names)

    def __getitem__(self, i: int) -> str:  # type: ignore[override] - no slices: the C++ has none
        return self._names[i] if 0 <= i < len(self._names) else "\n"

    def __len__(self) -> int:
        return len(self._names)

    def __iter__(self) -> Iterator[str]:
        return iter(self._names)

    def __repr__(self) -> str:
        return f"name_table({self._names!r})"

    @property
    def names(self) -> tuple[str, ...]:
        """All the names, as the C++'s span()."""
        return self._names


def type_name(names: Sequence[str], type_: int) -> str:
    """names[type_] as a description shows a type (a sector, an item type, an apply): UNDEFINED past the end, and for
    a negative type the first name (quirk)."""
    nr = 0 if type_ < 0 else type_
    if isinstance(names, name_table):
        names = names.names
    return names[nr] if nr < len(names) else "UNDEFINED"

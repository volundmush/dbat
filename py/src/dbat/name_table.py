"""A table of names read by number, as libs/dbat/include/dbat/NameTable.hpp.

The C++ tables were arrays of C strings ended by a "\\n", and the game indexes them with numbers it doesn't always
check. A name past the end, or at a negative number, is "UNDEFINED".
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence

__all__ = ["NameTable", "type_name"]


class NameTable(Sequence[str]):
    __slots__ = ("_names",)

    def __init__(self, names: Sequence[str]) -> None:
        self._names = tuple(names)

    def __getitem__(self, i: int) -> str:  # type: ignore[override] - no slices: the C++ has none
        return self._names[i] if 0 <= i < len(self._names) else "UNDEFINED"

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
    """names[type_] as a description shows a type (a sector, an item type, an apply): UNDEFINED past either end."""
    if isinstance(names, NameTable):
        names = names.names
    return names[type_] if 0 <= type_ < len(names) else "UNDEFINED"

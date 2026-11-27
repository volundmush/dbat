"""Script variables, as libs/dbat/src/dg/vars.cpp: a store of named values, each with the context it belongs to."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass

from dbat.util.stringutils import compare_nocase_n

__all__ = ["var_store", "variable"]


@dataclass(slots=True, eq=False)
class variable:
    name: str = ""
    value: str = ""
    context: int = 0  # 0: seen from any context


def _same_name(a: str, b: str) -> bool:
    return len(a) == len(b) and compare_nocase_n(a, b, len(a)) == 0


class var_store:
    """Variables, oldest first inside, visited newest first."""

    __slots__ = ("_vars",)

    def __init__(self) -> None:
        self._vars: list[variable] = []

    def find(self, name: str) -> variable | None:
        """The newest variable called name, or None."""
        for v in reversed(self._vars):
            if _same_name(name, v.name):
                return v
        return None

    def find_in(self, name: str, context: int) -> variable | None:
        """The newest called name that is seen from context: its own, or 0's."""
        for v in reversed(self._vars):
            if _same_name(name, v.name) and (v.context == 0 or v.context == context):
                return v
        return None

    def set(self, name: str, value: str, context: int) -> None:
        """Sets name to value. The newest variable of that name takes it, unless it belongs to another context than
        context; then a new variable does, as the newest."""
        v = self.find(name)
        if v is None or (v.context and v.context != context):
            v = variable(name, "", context)
            self._vars.append(v)
        v.value = value

    def erase(self, name: str) -> bool:
        """Removes the newest variable called name; False if there is none."""
        v = self.find(name)
        if v is None:
            return False
        self._vars.remove(v)
        return True

    def erase_variable(self, v: variable) -> None:
        """Removes this one, which find() gave."""
        for i, mine in enumerate(self._vars):
            if mine is v:
                del self._vars[i]
                return

    def empty(self) -> bool:
        return not self._vars

    def clear(self) -> None:
        self._vars.clear()

    def __iter__(self) -> Iterator[variable]:
        """Newest first."""
        return reversed(self._vars)

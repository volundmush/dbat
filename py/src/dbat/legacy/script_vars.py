"""A player's saved script variables, plrvars/<bucket>/<name>.mem: "<name> <context> <value>" a line
(libs/dbat/src/db/players/script_vars.cpp)."""

from __future__ import annotations

from collections.abc import Iterable

from dbat.dg.variables import Variable
from dbat.legacy.text import TextReader, c_atol
from dbat.util.args import skip_spaces, take_word

__all__ = ["dumps", "loads"]


def loads(reader: TextReader) -> list[tuple[str, str, int]]:
    """Each variable: its name, value and context."""
    out: list[tuple[str, str, int]] = []
    for line in reader.lines():
        name, rest = take_word(line)
        context, rest = take_word(rest)
        out.append((name, skip_spaces(rest), c_atol(context)))
    return out


def dumps(variables: Iterable[Variable]) -> str:
    """The file: every variable whose name doesn't begin with "-" (the context is always zero for now)."""
    return "".join(f"{v.name} {v.context:d} {v.value}\n" for v in variables if not v.name.startswith("-"))

"""Account files, user/<bucket>/<name>.usr, as libs/dbat/src/db/players/accounts.cpp: a field a line, in the order
ACCOUNT_FIELDS gives them. And the files read the same way: the customs beside them, and two of the intro directory's
(a player's introductions, looked up by what they're called, and the lockout list).

The lines are read by get_line()'s rules (blank lines and "*" comments passed over); a file that ends early leaves
the fields after its last line as they were.
"""

from __future__ import annotations

from dbat.legacy.text import TextReader, scanf
from dbat.structs import Account
from dbat.util.stringutils import str_eq_nocase

__all__ = ["ACCOUNT_FIELDS", "customs", "customs_with", "dumps", "intro_name", "loads", "locked_out", "lockout_names"]

# The fields of an account, in the order the file has them: (its name in account, its kind)
ACCOUNT_FIELDS: tuple[tuple[str, str], ...] = (
    ("user", "str"),
    ("email", "str"),
    ("password", "str"),
    ("total", "int"),
    ("rpp", "int"),
    *((f"slots.{i}", "str") for i in range(5)),
    ("level", "int"),
    ("customfile", "bool"),
    ("rbank", "int"),
)


def _get(a: Account, name: str) -> object:
    if name.startswith("slots."):
        return a.slots[int(name[6:])]
    return getattr(a, name)


def _set(a: Account, name: str, value: object) -> None:
    if name.startswith("slots."):
        a.slots[int(name[6:])] = value  # type: ignore[assignment]
    else:
        setattr(a, name, value)


def loads(text: str, a: Account) -> None:
    """An account file read over a, field by field."""
    r = TextReader("", text)
    for name, kind in ACCOUNT_FIELDS:
        line = r.line()
        if line is None:
            break
        if kind == "str":
            _set(a, name, scanf(line, "%99s").get(0, ""))
        elif kind == "int":
            _set(a, name, scanf(line, "%d").get(0, _get(a, name)))  # a line that isn't one leaves it
        else:
            _set(a, name, scanf(line, "%d").get(0, int(bool(_get(a, name)))) == 1)  # only a 1 ever said yes


def dumps(a: Account) -> str:
    lines = (f"{int(bool(_get(a, f))):d}\n" if kind == "bool" else f"{_get(a, f)}\n" for f, kind in ACCOUNT_FIELDS)
    return "".join(lines)


def customs_with(reader: TextReader | None, short_description: str) -> str:
    """The customs file (or none) with short_description added, without the lines that repeat the one before."""
    out: list[str] = []
    if reader is not None:
        prev = ""
        for line in reader.lines():
            if not str_eq_nocase(prev, line):
                out.append(f"{line}\n")
            prev = line
    out.append(f"{short_description}\n\n")
    return "".join(out)


def customs(reader: TextReader, for_another: bool) -> str:
    """The customs, as shown: without the lines that repeat the one before."""
    out: list[str] = []
    prev = ""
    for line in reader.lines():
        if not str_eq_nocase(prev, line):
            out.append(f"{line}\n")
        prev = line
    return "".join(out)


def intro_name(text: str, called: str) -> str:
    """Whose name a player knows by what they call them, from their introductions; or "NOTHING"."""
    name = "NOTHING"
    r = TextReader("", text)
    while (line := r.line()) is not None:
        s = scanf(line, "%49s %99s")
        if s.read == 2 and str_eq_nocase(called, s[1]):
            name = s[0]
    return name


def locked_out(text: str, name: str) -> bool:
    """Whether name is in the lockout file."""
    r = TextReader("", text)
    known = False
    while (line := r.line()) is not None:
        (word,) = scanf(line, "%49s")
        if word is not None and str_eq_nocase(name, word):
            known = True
    return known


def lockout_names(reader: TextReader) -> list[str]:
    """The lockout file's names: each line's first word."""
    return [word for line in reader.lines() if (word := scanf(line, "%49s")[0]) is not None]

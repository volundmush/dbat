"""Account files, user/<bucket>/<name>.usr, as libs/dbat/src/db/players/accounts.cpp: a field a line, in the order
ACCOUNT_FIELDS gives them. And the files read the same way: the customs beside them, and two of the intro directory's
(a player's introductions, looked up by what they're called, and the lockout list).

The account files are read as std::getline() read them, with get_line()'s rules for blank lines and comments:
reading goes on while the end of the file hasn't been met (quirk), so a file ending in a line end gives its last line
to the field after it too, and an empty one gives the first field an empty line.
"""

from __future__ import annotations

from dbat.consts import READ_SIZE
from dbat.legacy.text import LineCursor, TextReader, scanf
from dbat.structs import account
from dbat.util.stringutils import str_eq_nocase, until_nul

__all__ = ["ACCOUNT_FIELDS", "customs", "customs_with", "dumps", "intro_name", "loads", "locked_out", "lockout_names"]

# The fields of an account, in the order the file has them: (its name in account, its kind)
ACCOUNT_FIELDS: tuple[tuple[str, str], ...] = (
    ("user", "str"),
    ("email", "str"),
    ("pass_", "str"),
    ("total", "int"),
    ("rpp", "int"),
    *((f"slots.{i}", "str") for i in range(5)),
    ("level", "int"),
    ("customfile", "bool"),
    ("rbank", "int"),
)


class _getline_reader:
    """A file read as an istream with std::getline()."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.at = 0
        self.eof = False

    def good(self) -> bool:
        """As istream::good(): false once the end of the file has been met."""
        return not self.eof

    def next_line(self, line: str) -> str:
        """The next line that isn't blank or a "*" comment, without its line end, cut to READ_SIZE - 1; line, as it
        was, at the end of the file."""
        got = self.read_line()
        return line if got is None else got

    def read_line(self) -> str | None:
        """The next line that isn't blank or a "*" comment, as next_line() reads it, or None at the end of the file
        (the C++'s next_line() returning false)."""
        while True:
            if self.at >= len(self.text):
                self.eof = True
                return None
            end = self.text.find("\n", self.at)
            if end == -1:
                raw = self.text[self.at :]
                self.at = len(self.text)
                self.eof = True
            else:
                raw = self.text[self.at : end]
                self.at = end + 1
            if raw and raw[0] not in "*\r":
                break
        cut = len(raw)
        for stop in ("\r", "\n", "\0"):
            i = raw.find(stop)
            if i != -1:
                cut = min(cut, i)
        return raw[: min(cut, READ_SIZE - 1)]


def _get(a: account, name: str) -> object:
    if name.startswith("slots."):
        return a.slots[int(name[6:])]
    return getattr(a, name)


def _set(a: account, name: str, value: object) -> None:
    if name.startswith("slots."):
        a.slots[int(name[6:])] = value  # type: ignore[assignment]
    else:
        setattr(a, name, value)


def loads(text: str, a: account) -> None:
    """An account file read over a, field by field."""
    r = _getline_reader(text)
    line = ""
    for name, kind in ACCOUNT_FIELDS:
        if not r.good():
            break
        line = r.next_line(line)
        if kind == "str":
            _set(a, name, scanf(line, "%99s").get(0, ""))
        elif kind == "int":
            _set(a, name, scanf(line, "%d").get(0, _get(a, name)))  # a line that isn't one leaves it
        else:
            _set(a, name, scanf(line, "%d").get(0, int(bool(_get(a, name)))) == 1)  # only a 1 ever said yes


def dumps(a: account) -> str:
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
    """The customs, as shown: without the lines that repeat the one before (quirk: someone else's show their
    repeats)."""
    out: list[str] = []
    prev = ""
    for line in reader.lines():
        if not str_eq_nocase(prev, line):
            out.append(f"{line}\n")
        if not for_another:
            prev = line
    return "".join(out)


def intro_name(text: str, called: str) -> str:
    """Whose name a player knows by what they call them, from their introductions; or "NOTHING"."""
    # quirk: as an account file, the last line is read twice; and a line of one word keeps the last line's second
    name = "NOTHING"
    r = _getline_reader(text)
    line = filler = scrap = ""
    while r.good():
        line = r.next_line(line)
        s = scanf(line, "%49s %99s")
        filler, scrap = s.get(0, filler), s.get(1, scrap)
        if str_eq_nocase(called, scrap):
            name = filler
    return name


def locked_out(text: str, name: str) -> bool:
    """Whether name is in the lockout file."""
    r = _getline_reader(text)
    known = False
    while (line := r.read_line()) is not None:
        (word,) = scanf(line, "%49s")
        if word is not None and str_eq_nocase(name, word):
            known = True
    return known


def lockout_names(reader: TextReader, at_least: int = 0) -> list[str]:
    """The lockout file's names (each line's first word, or ""), with the last line read twice (quirk: as feof() was
    tested before reading); at least at_least of them, the last standing in for those past the end."""
    names: list[str] = []
    lines = LineCursor(reader)
    while not lines.eof or len(names) < at_least:
        lines.next()
        names.append(scanf(until_nul(lines.line), "%49s").get(0, ""))
    return names

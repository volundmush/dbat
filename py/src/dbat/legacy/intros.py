"""A player's introductions, intro/<bucket>/<name>.itr: "<name> <what they call them>" a line, for each player
they've been introduced to (libs/dbat/src/commands/informative/rp.cpp)."""

from __future__ import annotations

from dbat.legacy.text import LineCursor, TextReader, scanf
from dbat.util.stringutils import CAP, str_eq_nocase, until_nul

__all__ = ["NEW_FILE", "called", "dumps", "entries", "knows"]

NEW_FILE = "Gibbles Gibbles\n"  # what a new player's file holds


def knows(reader: TextReader, name: str) -> bool:
    """Whether the file has a line for name."""
    for line in reader.lines():
        (first,) = scanf(until_nul(line), "%49s")
        if first is not None and str_eq_nocase(name, first):
            return True
    return False


def entries(reader: TextReader) -> list[tuple[str, str]]:
    """The file's lines, each name and what they're called, up to 499 (one is kept free for a new one)."""
    known: list[tuple[str, str]] = []
    lines = reader.lines()
    while len(known) < 499:
        line = next(lines, None)
        if line is None:
            break
        s = scanf(until_nul(line), "%49s %99s")
        if s.read < 1:
            continue
        known.append((s[0], s.get(1, "")))
    return known


def dumps(known: list[tuple[str, str]], name: str, called: str) -> str:
    """The file with name called so, in place of any line for name there already (and without runs of lines for the
    same name)."""
    out = [
        f"{first} {second}\n"
        for x, (first, second) in enumerate(known)
        if (x == 0 or not str_eq_nocase(known[x - 1][0], first)) and not str_eq_nocase(first, name)
    ]
    return "".join(out) + f"{name} {CAP(called)}\n"


def called(reader: TextReader, name: str) -> str | None:
    """What the file calls name: the last line naming them (quirk: a line short of a word keeps the last line's, as
    sscanf() left them, and the last line is read twice, as feof() was tested before reading); None if none does."""
    filler = scrap = ""
    known: str | None = None
    lines = LineCursor(reader)
    while not lines.eof:
        lines.next()
        s = scanf(lines.line, "%49s %99s")
        filler, scrap = s.get(0, filler), s.get(1, scrap)
        if str_eq_nocase(name, filler):
            known = scrap[:49]  # as it fit in the name returned
    return known

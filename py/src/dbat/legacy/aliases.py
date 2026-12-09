"""A player's aliases, plralias/<bucket>/<name>.alias, as libs/dbat/src/db/players/aliases.cpp: each alias as five
lines, "<length>", the alias, "<length>", its replacement and its type."""

from __future__ import annotations

from dbat.consts import MAX_STRING_LENGTH
from dbat.legacy.text import scanf, until_nul
from dbat.systems.aliases import Alias
from dbat.util.ctype import is_space

__all__ = ["dumps", "loads"]


class _AliasReader:
    def __init__(self, text: str) -> None:
        self.text = text
        self.at = 0

    def number(self) -> int | None:
        """fscanf("%d\\n"): a number and all the whitespace after it; None if there's no number."""
        s = scanf(self.text[self.at :], "%d")
        if not s.read:
            return None
        self.at = len(self.text) - len(s.rest)
        while self.at < len(self.text) and is_space(self.text[self.at]):
            self.at += 1
        return s[0]

    def read_text(self, length: int) -> str:
        """fgets(buf, length + 1): up to length characters, stopping after a line end; as a C string, up to a
        "\\0"."""
        piece = self.text[self.at : self.at + length]
        end = piece.find("\n")
        if end != -1:
            piece = piece[: end + 1]
        self.at += len(piece)
        return until_nul(piece)

    def at_end(self) -> bool:
        return self.at >= len(self.text)


def _read_alias(r: _AliasReader) -> Alias | None:
    """One alias; None if the file ends or is malformed partway through it."""
    a = Alias()
    length = r.number()
    if length is None or length < 0 or length >= MAX_STRING_LENGTH - 1:
        return None
    a.alias = r.read_text(length)
    length = r.number()
    if length is None or length < 0 or length >= MAX_STRING_LENGTH - 1:
        return None
    a.replacement = " " + r.read_text(length)
    type_ = r.number()
    if type_ is None:
        return None
    a.type = type_
    return a


def loads(text: str) -> list[Alias]:
    """The aliases; a malformed record is dropped along with everything after it, the records before it kept."""
    loaded: list[Alias] = []
    r = _AliasReader(text)
    while not r.at_end():
        a = _read_alias(r)
        if a is None:
            break
        loaded.append(a)
    return loaded


def dumps(aliases: list[Alias]) -> str:
    out: list[str] = []
    for a in aliases:
        replacement = a.replacement[1:]  # its leading space
        out.append(f"{len(a.alias):d}\n{a.alias}\n{len(a.replacement) - 1:d}\n{replacement}\n{a.type:d}\n")
    return "".join(out)

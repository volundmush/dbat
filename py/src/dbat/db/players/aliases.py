"""A player's aliases, plralias/<bucket>/<name>.alias, as libs/dbat/src/db/players/aliases.cpp: each alias is five
lines,

  <length of the alias>
  <the alias>
  <length of what it stands for>
  <what it stands for>
  <its type: simple, or complex with ";" and $ arguments>

read as fscanf("%d\\n") and fgets() read them: a length passes over all the whitespace after it, the next line's
leading spaces too (quirk), and the text is that many characters, or up to and including a line end before them.
"""

from __future__ import annotations

import os

from dbat.consts import ALIAS_FILE, MAX_STRING_LENGTH
from dbat.db.fileop import player_path
from dbat.entities.character_utils import char_aliases, char_get_name
from dbat.io.load_error import load_error
from dbat.io.paths import why_unreadable
from dbat.io.reader import fields, text_reader
from dbat.io.writer import text_writer
from dbat.structs import GameWorld, alias_data, char_data
from dbat.util.ctype import is_space
from dbat.util.log import mud_log
from dbat.util.stringutils import until_nul

__all__ = ["delete_aliases", "read_aliases", "write_aliases"]


class _alias_reader:
    def __init__(self, text: str) -> None:
        self.text = text
        self.at = 0

    def number(self) -> int | None:
        """fscanf("%d\\n"): a number and all the whitespace after it; None if there's no number."""
        f = fields(self.text[self.at :])
        n = f.number(0)
        if not f.count:
            return None
        self.at = len(self.text) - len(f.rest)
        while self.at < len(self.text) and is_space(self.text[self.at]):
            self.at += 1
        return n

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


def _read_alias(r: _alias_reader) -> alias_data | None:
    """One alias; None if the file ends or is malformed partway through it."""
    a = alias_data()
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


def write_aliases(g: GameWorld, ch: char_data) -> None:
    fn = player_path(ALIAS_FILE, char_get_name(ch))
    if fn is None:
        return
    aliases = char_aliases(g, ch)
    if not aliases:
        if os.path.exists(fn):
            os.remove(fn)
        return
    out = text_writer(fn, True)
    for a in aliases:
        replacement = a.replacement[1:]  # its leading space
        out.write(f"{len(a.alias):d}\n{a.alias}\n{len(a.replacement) - 1:d}\n{replacement}\n{a.type:d}\n")
    out.commit()


def read_aliases(g: GameWorld, ch: char_data) -> None:
    fn = player_path(ALIAS_FILE, char_get_name(ch))
    if fn is None:
        return
    try:
        reader = text_reader.open(fn)
    except load_error:
        if os.path.exists(fn):
            mud_log("SYSERR: Couldn't open alias file '{}' for {}: {}", fn, char_get_name(ch), why_unreadable(fn))
        return
    # A malformed record is dropped along with everything after it; the records before it are kept.
    loaded: list[alias_data] = []
    r = _alias_reader(reader.text)
    while not r.at_end():
        a = _read_alias(r)
        if a is None:
            break
        loaded.append(a)
    aliases = char_aliases(g, ch)
    if aliases is not None:
        aliases[:] = loaded


def delete_aliases(charname: str) -> None:
    fn = player_path(ALIAS_FILE, charname)
    if fn is not None and os.path.exists(fn):
        os.remove(fn)

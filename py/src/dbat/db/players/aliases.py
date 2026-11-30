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

from dbat.consts import (
    ALIAS_COMPLEX,
    ALIAS_FILE,
    ALIAS_GLOB_CHAR,
    ALIAS_SEP_CHAR,
    ALIAS_SIMPLE,
    ALIAS_VAR_CHAR,
    MAX_INPUT_LENGTH,
    MAX_RAW_INPUT_LENGTH,
    MAX_STRING_LENGTH,
)
from dbat.db.fileop import player_path
from dbat.entities import Character
from dbat.entities.character_utils import char_aliases, char_get_name, char_is_npc, send_to_char
from dbat.io.load_error import load_error
from dbat.io.paths import why_unreadable
from dbat.io.reader import fields, text_reader
from dbat.io.writer import text_writer
from dbat.net.input import write_to_q
from dbat.structs import GameWorld, alias_data, txt_q
from dbat.util.args import take_word
from dbat.util.ctype import is_space
from dbat.util.log import mud_log
from dbat.util.stringutils import delete_doubledollar, str_eq_nocase, until_nul

__all__ = ["delete_aliases", "do_alias", "find_alias", "perform_complex_alias", "read_aliases", "write_aliases"]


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


def write_aliases(g: GameWorld, ch: Character) -> None:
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


def read_aliases(g: GameWorld, ch: Character) -> None:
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


def find_alias(aliases: list[alias_data], s: str) -> alias_data | None:
    """(command.cpp) The alias named s exactly."""
    return next((a for a in aliases if a.alias == s), None)


def do_alias(g: GameWorld, ch: Character, argument: str, cmd: int, subcmd: int) -> None:
    aliases = char_aliases(g, ch) if not char_is_npc(ch) else None
    if aliases is None:
        return

    arg, repl = take_word(argument)  # the rest of the line, from the space after the alias

    if not arg:  # no argument specified -- list currently defined aliases
        send_to_char(g, ch, "Currently defined aliases:\r\n")
        if not aliases:
            send_to_char(g, ch, " None.\r\n")
        else:
            for each in aliases:
                send_to_char(g, ch, "{:<15} {}\r\n", each.alias, each.replacement)
        return

    # otherwise, add or remove aliases: is this an alias we've already defined?
    a = find_alias(aliases, arg)
    had = a is not None
    if had:
        aliases[:] = [each for each in aliases if each is not a]
    # if no replacement string is specified, assume we want to delete
    if not repl:
        send_to_char(g, ch, "Alias deleted.\r\n" if had else "No such alias.\r\n")
        return
    # otherwise, either add or redefine an alias
    if str_eq_nocase(arg, "alias"):
        send_to_char(g, ch, "You can't alias 'alias'.\r\n")
        return
    repl = delete_doubledollar(repl)
    complex_ = chr(ALIAS_SEP_CHAR) in repl or chr(ALIAS_VAR_CHAR) in repl
    aliases.insert(0, alias_data(alias=arg, replacement=repl, type=ALIAS_COMPLEX if complex_ else ALIAS_SIMPLE))
    send_to_char(g, ch, "Alias added.\r\n")


# Valid numeric replacements are only $1 .. $9 (makes parsing a little easier, and it's not that much of a limitation
# anyway.) Also valid is "$*", which stands for the entire original line after the alias. ";" is used to delimit
# commands.
NUM_TOKENS = 9


def perform_complex_alias(input_q: txt_q, orig: str, a: alias_data) -> None:
    """The alias's lines, put at the front of the input queue: each at most MAX_RAW_INPUT_LENGTH - 1 long as it is
    built, then queued cut to a command's length."""
    temp_queue = txt_q()
    line = ""

    def append(more: str) -> None:
        nonlocal line
        line += more[: max(0, MAX_RAW_INPUT_LENGTH - 1 - len(line))]

    def queue() -> None:
        write_to_q(line[: MAX_INPUT_LENGTH - 1], temp_queue, True)

    # First, parse the original string: its words, split at spaces
    words = orig[: MAX_RAW_INPUT_LENGTH - 1]
    tokens = [w for w in words.split(" ") if w][:NUM_TOKENS]

    # now parse the alias
    rep = a.replacement
    i = 0
    while i < len(rep):
        c = rep[i]
        if c == chr(ALIAS_SEP_CHAR):
            queue()
            line = ""
        elif c == chr(ALIAS_VAR_CHAR):
            i += 1
            if i == len(rep):  # a '$' at the very end: keep it
                append("$")
                break
            c = rep[i]
            if c >= "1" and ord(c) - ord("1") < len(tokens):
                append(tokens[ord(c) - ord("1")])
            elif c == chr(ALIAS_GLOB_CHAR):
                append(orig)
            else:
                append(c)
                if c == "$":  # redouble $ for act safety
                    append("$")
        else:
            append(c)
        i += 1
    queue()

    # push our temp_queue on to the _front_ of the input queue
    input_q.lines[0:0] = temp_queue.lines

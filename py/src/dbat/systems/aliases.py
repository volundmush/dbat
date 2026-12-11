"""A player's aliases, plralias/<bucket>/<name>.alias, as libs/dbat/src/db/players/aliases.cpp: each alias is five
lines,

  <length of the alias>
  <the alias>
  <length of what it stands for>
  <what it stands for>
  <its type: simple, or complex with ";" and $ arguments>

read as fscanf("%d\\n") and fgets() read them: a length passes over all the whitespace after it, the next line's
leading spaces too (kept: the file format), and the text is that many characters, or up to and including a line end
before them.
"""

from __future__ import annotations

from dataclasses import dataclass

from dbat.consts import (
    ALIAS_COMPLEX,
    ALIAS_GLOB_CHAR,
    ALIAS_SEP_CHAR,
    ALIAS_SIMPLE,
    ALIAS_VAR_CHAR,
    MAX_INPUT_LENGTH,
    MAX_RAW_INPUT_LENGTH,
)
from dbat.entities import Character
from dbat.util.args import take_word
from dbat.util.stringutils import delete_doubledollar
lazy from dbat.net.session import CommandQueue, GameSession

__all__ = ["Alias", "do_alias", "find_alias", "perform_alias", "perform_complex_alias"]


@dataclass(slots=True, eq=False)
class Alias:
    """dbat/command.hpp"""

    alias: str = ""
    replacement: str = ""
    type: int = 0


def find_alias(aliases: list[Alias], s: str) -> Alias | None:
    """(command.cpp) The alias named s exactly."""
    return next((a for a in aliases if a.alias == s), None)


def do_alias(ch: Character, argument: str) -> None:
    aliases = ch.aliases() if not ch.is_npc() else None
    if aliases is None:
        return

    arg, repl = take_word(argument)  # the rest of the line, from the space after the alias

    if not arg:  # no argument specified -- list currently defined aliases
        ch.send("Currently defined aliases:\r\n")
        if not aliases:
            ch.send(" None.\r\n")
        else:
            for each in aliases:
                ch.send(f"{each.alias:<15} {each.replacement}\r\n")
        return

    # otherwise, add or remove aliases: is this an alias we've already defined?
    a = find_alias(aliases, arg)
    had = a is not None
    if had:
        aliases[:] = [each for each in aliases if each is not a]
    # if no replacement string is specified, assume we want to delete
    if not repl:
        ch.send("Alias deleted.\r\n" if had else "No such alias.\r\n")
        return
    # otherwise, either add or redefine an alias
    if arg.lower() == "alias":
        ch.send("You can't alias 'alias'.\r\n")
        return
    repl = delete_doubledollar(repl)
    complex_ = chr(ALIAS_SEP_CHAR) in repl or chr(ALIAS_VAR_CHAR) in repl
    aliases.insert(0, Alias(alias=arg, replacement=repl, type=ALIAS_COMPLEX if complex_ else ALIAS_SIMPLE))
    ch.send("Alias added.\r\n")


# Valid numeric replacements are only $1 .. $9 (makes parsing a little easier, and it's not that much of a limitation
# anyway.) Also valid is "$*", which stands for the entire original line after the alias. ";" is used to delimit
# commands.
NUM_TOKENS = 9


def perform_complex_alias(input_q: CommandQueue, orig: str, a: Alias) -> None:
    """The alias's lines, put at the front of the input queue: each at most MAX_RAW_INPUT_LENGTH - 1 long as it is
    built, then queued cut to a command's length."""
    temp_queue = CommandQueue()
    line = ""

    def append(more: str) -> None:
        nonlocal line
        line += more[: max(0, MAX_RAW_INPUT_LENGTH - 1 - len(line))]

    def queue() -> None:
        temp_queue.put(line[: MAX_INPUT_LENGTH - 1], True)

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
    input_q.push_front(temp_queue)


def perform_alias(d: GameSession, line: str) -> tuple[bool, str]:
    """(alias.cpp) The line through the character's aliases: whether a complex one queued its lines, and the line."""
    ch = d.character
    assert ch is not None
    if ch.player_specials is None:  # Mobs don't have aliases.
        return False, line
    aliases = ch.aliases()
    if not aliases:  # bail out immediately if the guy doesn't have any aliases
        return False, line
    # find the alias we're supposed to match
    first_arg, rest = take_word(line)
    # bail out if it's null
    if not first_arg:
        return False, line
    # if the first arg is not an alias, return without doing anything
    a = find_alias(aliases, first_arg)
    if a is None:
        return False, line
    if a.type == ALIAS_SIMPLE:
        return False, a.replacement[: MAX_INPUT_LENGTH - 1]
    perform_complex_alias(d.commands, rest, a)
    return True, line

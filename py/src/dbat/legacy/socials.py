"""The socials, misc/socials.new (or misc/socials, the old form, if use_new_socials is off in the config), as
libs/dbat/src/db/text/socials.cpp:

  ~<command> <sort as> <hide> <min position> <victim's min position> <min level>
  <the message to the actor, with no argument>
  <to the others, with no argument>
  ...                                     13 messages in all, each a line, or "#" for none
                                          a blank line between socials
  $

The old form has "<command> <hide> <victim's min position>" and 8 messages, stopping after 3 if the third is "#".

A social's first word and numbers may have blank lines before them; each message is a whole line, as it is.
"""

from __future__ import annotations

from dbat.consts import MAX_INPUT_LENGTH, Position
from dbat.game_enum import member_or
from dbat.legacy.text import TextReader, scanf, split_lines
from dbat.load_error import load_error
from dbat.structs import GameWorld, social_messg
from dbat.util.log import mud_log

__all__ = ["dumps", "loads"]

# A social's messages in the order the file has them; the old form has the first 8
_MESSAGES = (
    "char_no_arg",
    "others_no_arg",
    "char_found",
    "others_found",
    "vict_found",
    "not_found",
    "char_auto",
    "others_auto",
    "char_body_found",
    "others_body_found",
    "vict_body_found",
    "char_obj_found",
    "others_obj_found",
)
_OLD_FORM_MESSAGES = 8


def _count_socials(text: str, new_form: bool) -> int:
    """The number of socials, counted before reading any: lines starting with "~", or blank lines in the old form."""
    if new_form:
        return sum(line.startswith("~") for line in split_lines(text))
    return sum(line[:1] in ("", "\r") for line in split_lines(text))


class _social_reader:
    """The socials file, read a word or a line at a time."""

    def __init__(self, reader: TextReader) -> None:
        self.reader = reader
        self.text = reader.text
        self.at = 0

    def word(self) -> str | None:
        """The next word, past any whitespace before it; None at the end of the file."""
        s = scanf(self.text[self.at :], "%s")
        if not s.read:
            return None
        self.at = len(self.text) - len(s.rest)
        return s[0]

    def fields(self, with_sort_as: bool, numbers: list[int]) -> tuple[int, str]:
        """sort_as and numbers (changed in place) from the rest of the line, which is then passed over: how many were
        read, and sort_as."""
        end = self.text.find("\n", self.at)
        end = len(self.text) if end == -1 else end + 1
        fmt = (f"%{MAX_INPUT_LENGTH - 1}s " if with_sort_as else "") + "%d " * len(numbers)
        s = scanf(self.text[self.at : end], fmt)
        self.at = end
        if with_sort_as and not s.read:
            return 0, ""
        values = s[1:] if with_sort_as else s[:]
        numbers[:] = [n if v is None else v for v, n in zip(values, numbers, strict=True)]
        return s.read, s[0] if with_sort_as else ""

    def message(self, social: int) -> str | None:
        """A message: the next line, or None for "#"; load_error at the end of the file."""
        if self.at >= len(self.text):
            raise self.fail(f"the file ends in social #{social:d}'s messages")
        end = self.text.find("\n", self.at)
        end = len(self.text) if end == -1 else end + 1
        line = self.text[self.at : end].removesuffix("\n")
        self.at = end
        return None if line.startswith("#") else line

    def fail(self, message: str) -> load_error:
        line = 1 + self.text.count("\n", 0, min(self.at, len(self.text)))
        return load_error(self.reader.name, line, message)


def loads(g: GameWorld, reader: TextReader, new_form: bool) -> None:
    """The socials, into g.soc_mess_list; load_error if the file is damaged."""
    g.top_of_socialt += _count_socials(reader.text, new_form)
    mud_log("Social table contains {:d} socials.", g.top_of_socialt)
    if g.top_of_socialt < 0:  # a game with no socials can still run
        return
    g.soc_mess_list = [social_messg() for _ in range(g.top_of_socialt + 1)]

    r = _social_reader(reader)
    curr_soc = -1
    while True:
        word = r.word()
        if word is None:
            mud_log("SYSERR: {}: the file ends without the '$' that should end it.", reader.name)
            break
        if word.startswith("$"):
            break
        if curr_soc >= g.top_of_socialt:
            raise r.fail(f"more socials than were counted in the file, near '{word}'")
        social = social_messg()
        if new_form:
            numbers = [0, Position.RESTING.id, 0, 0]  # hide, min_char_pos, min_pos, min_lvl
            read, sort_as = r.fields(True, numbers)
            if read != 5:
                raise r.fail(f"format error in the social near '{word}'")
            social.command = word.removeprefix("~")
            social.sort_as = sort_as
            hide, min_char_pos, min_pos, min_lvl = numbers
        else:
            numbers = [0, 0]  # hide, min_pos
            read, _ = r.fields(False, numbers)
            if read != 2:
                raise r.fail(f"format error in the social near '{word}'")
            social.command = word
            social.sort_as = word
            hide, min_pos = numbers
            min_char_pos, min_lvl = Position.RESTING.id, 0
        social.hide = hide
        social.min_char_position = member_or(Position, min_char_pos, Position.RESTING, f"social {social.command}")
        social.min_victim_position = member_or(Position, min_pos, Position.DEAD, f"social {social.command}")
        social.min_level_char = min_lvl

        curr_soc += 1
        g.soc_mess_list[curr_soc] = social
        for i in range(len(_MESSAGES) if new_form else _OLD_FORM_MESSAGES):
            message = r.message(curr_soc)
            setattr(social, _MESSAGES[i], message)
            # the old form: with no message for a victim found, the rest are left out
            if not new_form and _MESSAGES[i] == "char_found" and message is None:
                break
    g.top_of_socialt = curr_soc


def dumps(g: GameWorld) -> str:
    """The socials, in the new form."""
    out: list[str] = []
    for i in range(g.top_of_socialt + 1):
        s = g.soc_mess_list[i]
        out.append(
            f"~{s.command} {s.sort_as} {s.hide:d} {s.min_char_position.id:d} {s.min_victim_position.id:d} "
            f"{s.min_level_char:d}\n"
        )
        for name in _MESSAGES:
            message = getattr(s, name)
            out.append(f"{'#' if message is None else message}\n")
        out.append("\n")
    out.append("$\n")
    return "".join(out)

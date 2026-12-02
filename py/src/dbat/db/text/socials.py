"""The socials, misc/socials.new (or misc/socials, the old form, if use_new_socials is off in the config), as
libs/dbat/src/db/text/socials.cpp:

  ~<command> <sort as> <hide> <min position> <victim's min position> <min level>
  <the message to the actor, with no argument>
  <to the others, with no argument>
  ...                                     13 messages in all, each a line, or "#" for none
                                          a blank line between socials
  $

The old form has "<command> <hide> <victim's min position>" and 8 messages, stopping after 3 if the third is "#".

The file is read as fscanf() and fgets() read it: the words and numbers pass over any whitespace before and after
them, line ends and blank lines included (quirk: the first message loses the spaces it starts with, and if it is
blank, the line after it is the first), and a message is the rest of its line, as fgets() into a MAX_STRING_LENGTH
buffer reads it, losing its last character as though it were the line end.
"""

from __future__ import annotations

from dbat.consts import MAX_INPUT_LENGTH, MAX_STRING_LENGTH, SOCMESS_FILE, SOCMESS_FILE_NEW, Position
from dbat.game_enum import member_or
from dbat.io.load_error import load_error
from dbat.io.reader import chopped_piece, fgets_piece, fields, text_reader
from dbat.io.writer import text_writer
from dbat.structs import GameWorld, social_messg
from dbat.util.ctype import is_space
from dbat.util.log import mud_log

__all__ = ["read_socials", "save_socials"]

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
_FGETS_BUFFER = MAX_STRING_LENGTH  # fgets(buf, MAX_STRING_LENGTH), as the socials were read


def _count_socials(text: str, new_form: bool) -> tuple[int, str]:
    """The number of socials, as the old reader counted them before reading any (quirk: as while (!feof()) counted
    them, the last line counts twice if it ends with a line end): lines starting with "~", or blank lines in the old
    form. Also the last line it read, which is what the first word is if the file holds none."""

    def counts(piece: str) -> bool:
        return piece.startswith("~") if new_form else piece.startswith(("\n", "\r"))

    count = 0
    piece = ""
    rest = text
    while rest:
        piece, rest = fgets_piece(rest, _FGETS_BUFFER)
        count += counts(piece)
    if piece and (piece.endswith("\n") or len(piece) == _FGETS_BUFFER - 1):
        count += counts(piece)
    return count, piece


class _social_reader:
    """The socials file, read a character at a time."""

    def __init__(self, reader: text_reader) -> None:
        self.reader = reader
        self.text = reader.text
        self.at = 0

    def _skip_spaces(self) -> None:
        while self.at < len(self.text) and is_space(self.text[self.at]):
            self.at += 1

    def _take(self, f: fields) -> None:
        self.at = len(self.text) - len(f.rest)

    def word(self, w: str) -> str:
        """fscanf(" %s "): a word and the whitespace either side of it; w, as it was, at the end."""
        f = fields(self.text[self.at :])
        read = f.word("", _FGETS_BUFFER - 1)
        if not f.count:
            return w
        self._take(f)
        self._skip_spaces()
        return read

    def fields(self, with_sort_as: bool, numbers: list[int]) -> tuple[int, str]:
        """fscanf(" %s %d %d ...") into sort_as and numbers (changed in place), then the whitespace after them: how
        many it read, and sort_as."""
        f = fields(self.text[self.at :])
        sort_as = ""
        if with_sort_as:
            sort_as = f.word(sort_as, MAX_INPUT_LENGTH - 1)
            if not f.count:
                return 0, sort_as
        for i in range(len(numbers)):
            before = f.count
            numbers[i] = f.number(numbers[i])
            if f.count == before:
                break
        self._take(f)
        self._skip_spaces()
        return f.count, sort_as

    def message(self, social: int) -> str | None:
        """A message by fread_action()'s rules: the rest of the line, or None for "#"; load_error at the end of the
        file, or on its last line if that has no line end."""
        piece, _ = fgets_piece(self.text[self.at :], _FGETS_BUFFER)
        self.at += len(piece)
        if not piece or (not piece.endswith("\n") and len(piece) < _FGETS_BUFFER - 1):
            raise self.fail(f"the file ends in social #{social:d}'s messages")
        if piece.startswith("#"):
            return None
        return chopped_piece(piece)

    def fail(self, message: str) -> load_error:
        line = 1 + self.text.count("\n", 0, min(self.at, len(self.text)))
        return load_error(self.reader.name, line, message)


def read_socials(g: GameWorld) -> None:
    new_form = g.config_info.operation.use_new_socials
    reader = text_reader.open(SOCMESS_FILE_NEW if new_form else SOCMESS_FILE)
    count, word = _count_socials(reader.text, new_form)
    g.top_of_socialt += count
    mud_log("Social table contains {:d} socials.", g.top_of_socialt)
    if g.top_of_socialt < 0:  # a game with no socials can still run
        return
    g.soc_mess_list = [social_messg() for _ in range(g.top_of_socialt + 1)]

    r = _social_reader(reader)
    curr_soc = -1
    while True:
        word = r.word(word)  # quirk: at the end of the file, the word is the one before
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
            social.command = word[1:]  # quirk: whatever its first character is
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


def save_socials(g: GameWorld) -> bool:
    out = text_writer(SOCMESS_FILE_NEW)
    for i in range(g.top_of_socialt + 1):
        s = g.soc_mess_list[i]
        out.write(
            f"~{s.command} {s.sort_as} {s.hide:d} {s.min_char_position.id:d} {s.min_victim_position.id:d} "
            f"{s.min_level_char:d}\n"
        )
        for name in _MESSAGES:
            message = getattr(s, name)
            out.write(f"{'#' if message is None else message}\n")
        out.write("\n")
    out.write("$\n")
    return out.commit()

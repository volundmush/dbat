"""Account files, user/<bucket>/<name>.user, as libs/dbat/src/db/players/accounts.cpp: a field a line, in the order
each_account_field() gives them. The customs file beside them is read here too (the intros are rp's).

The account files are read as std::getline() read them, with get_line()'s rules for blank lines and comments:
reading goes on while the end of the file hasn't been met (quirk), so a file ending in a line end gives its last line
to the field after it too, and an empty one gives the first field an empty line.
"""

from __future__ import annotations

from dbat.consts import CUSTOME_FILE, INTRO_FILE, READ_SIZE, USER_FILE
from dbat.db.fileop import player_path
from dbat.entities import Character, Object
from dbat.entities.accessors import obj_get_short_description
from dbat.entities.character_utils import char_get_name, char_is_npc, send_to_char
from dbat.io.load_error import load_error
from dbat.io.reader import fields, text_reader
from dbat.io.writer import text_writer
from dbat.net.output import write_to_output
from dbat.structs import GameWorld, account, descriptor_data
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log
from dbat.util.stringutils import str_eq_nocase

__all__ = ["ACCOUNT_FIELDS", "customRead", "lockRead", "rIntro", "readUserIndex", "read_account_file", "write_account"]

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


def read_account_file(path: str, a: account) -> bool:
    """Reads the account file at path over a, field by field; False if it can't be opened."""
    try:
        reader = text_reader.open(path)
    except load_error:
        return False
    r = _getline_reader(reader.text)
    line = ""
    for name, kind in ACCOUNT_FIELDS:
        if not r.good():
            break
        line = r.next_line(line)
        f = fields(line)
        if kind == "str":
            _set(a, name, f.word("", 99))
        elif kind == "int":
            _set(a, name, f.number(_get(a, name)))  # type: ignore[arg-type] - a line that isn't one leaves it
        else:
            _set(a, name, f.number(int(bool(_get(a, name)))) == 1)  # only a 1 ever said yes
    return True


def write_account(name: str, a: account) -> bool:
    """Writes a to name's account file; False, and logged, if it couldn't."""
    path = player_path(USER_FILE, name)
    if path is None:
        return False
    out = text_writer(path, True)
    for field, kind in ACCOUNT_FIELDS:
        value = _get(a, field)
        out.write(f"{int(bool(value)):d}\n" if kind == "bool" else f"{value}\n")
    if not out.commit():
        mud_log("ERROR: could not save user, {}, to filename, {}.", name, path)
        return False
    return True


def readUserIndex(name: str) -> bool:
    """Whether there is a user file by that name."""
    path = player_path(USER_FILE, name)
    if path is None:
        return False
    try:
        text_reader.open(path)
    except load_error:
        return False
    return True


def customWrite(ch: Character, obj: Object) -> None:
    """obj's short description added to the customs file of ch's account, without the lines that repeat the one
    before (which go as it is rewritten)."""
    if char_is_npc(ch):
        return
    path = player_path(CUSTOME_FILE, nn(ch.desc).acct.user)
    if path is None:
        mud_log("ERROR: Custom unable to be saved to user file!")
        return
    out = text_writer(path, True)
    try:
        file = text_reader.open(path)
    except load_error:
        file = None
    if file is not None:
        prev = ""
        while (line := file.line()) is not None:
            if not str_eq_nocase(prev, line):
                out.print("{}\n", line)
            prev = line
    out.print("{}\n\n", obj_get_short_description(obj))
    out.commit()


def customRead(g: GameWorld, d: descriptor_data, type_: int, name: str) -> None:
    """The customs of the account by that name (type 1, for another's eyes) or of d's own."""
    path = player_path(CUSTOME_FILE, name if type_ == 1 else d.acct.user)
    if path is None:
        mud_log("ERROR: Custom unable to be read from user file!")
        return
    try:
        file = text_reader.open(path)
    except load_error:
        mud_log("ERROR: Custom file unable to be read!")
        return

    buf = ""
    prev = ""
    while (line := file.line()) is not None:
        if not str_eq_nocase(prev, line):
            buf += str_format("{}\n", line)
        if type_ != 1:  # quirk: someone else's shows its repeats
            prev = line
    if type_ == 1:
        send_to_char(g, nn(d.character), buf)
    else:
        write_to_output(g, d, buf)


def rIntro(ch: Character, arg: str) -> str:
    """For transfering money or doing things with an offline player: whose name ch knows by arg, or "NOTHING"."""
    name = "NOTHING"
    if char_is_npc(ch):
        return name
    path = player_path(INTRO_FILE, char_get_name(ch))
    if path is None:
        return name
    try:
        reader = text_reader.open(path)
    except load_error:
        return name

    # quirk: as read_account_file(), the last line is read twice; and a line of one word keeps the last line's second
    r = _getline_reader(reader.text)
    line = filler = scrap = ""
    while r.good():
        line = r.next_line(line)
        f = fields(line)
        filler = f.word(filler, 49)
        scrap = f.word(scrap, 99)
        if str_eq_nocase(arg, scrap):
            name = filler
    return name


def lockRead(name: str) -> bool:
    """Whether name is in the lockout file (characters locked out for rule violations)."""
    path = player_path(INTRO_FILE, "lockout")
    if path is None:
        return False
    try:
        reader = text_reader.open(path)
    except load_error:
        return False
    r = _getline_reader(reader.text)
    known = False
    while (line := r.read_line()) is not None:
        f = fields(line)
        word = f.word("", 49)
        if f.count and str_eq_nocase(name, word):
            known = True
    return known

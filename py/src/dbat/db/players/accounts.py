"""Account files, user/<bucket>/<name>.user, as libs/dbat/src/db/players/accounts.cpp: a field a line, in the order
each_account_field() gives them. (The intro and customs files beside them come with the commands that use them.)

The account files are read as std::getline() read them, with get_line()'s rules for blank lines and comments:
reading goes on while the end of the file hasn't been met (quirk), so a file ending in a line end gives its last line
to the field after it too, and an empty one gives the first field an empty line.
"""

from __future__ import annotations

from dbat.consts import READ_SIZE, USER_FILE
from dbat.db.fileop import player_path
from dbat.io.load_error import load_error
from dbat.io.reader import fields, text_reader
from dbat.io.writer import text_writer
from dbat.structs import account
from dbat.util.log import mud_log

__all__ = ["ACCOUNT_FIELDS", "read_account_file", "write_account"]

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
        while True:
            if self.at >= len(self.text):
                self.eof = True
                return line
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

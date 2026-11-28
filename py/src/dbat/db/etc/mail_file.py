"""The mail file, etc/plrmail, as libs/dbat/src/db/etc/mail_file.cpp: every letter waiting to be received, in the
order they were sent.

  # dbat plrmail 2
  #<to> <from> <when> <length>
  <the letter: exactly length bytes, line ends and all>
  ...

A letter's length counts bytes, as the C++ writes it. (The C++ also converts the old binary block file as it loads;
none of today's data is in it, so here it raises.)
"""

from __future__ import annotations

from dbat.consts import MAIL_FILE
from dbat.io.files import encode
from dbat.io.load_error import load_error
from dbat.io.reader import fields, is_skipped_line, line_text, text_reader
from dbat.io.writer import text_writer
from dbat.structs import GameWorld, mail_letter
from dbat.util.log import mud_log

__all__ = [
    "has_mail",
    "save_mail_file",
    "scan_file",
]

plrmail_header = "# dbat plrmail 2"
mail_block_size = 256  # legacy_binary.hpp: the old file's blocks


def _read_mail_text(in_: text_reader) -> list[mail_letter]:
    line = in_.raw_line()
    if line is None or not line.startswith(plrmail_header):
        raise in_.fail(f"expected '{plrmail_header}' to begin the file")
    letters: list[mail_letter] = []
    while (line := in_.raw_line()) is not None:
        if is_skipped_line(line):
            continue
        hashed = line.startswith("#")
        f = fields(line_text(line)[1 if hashed else 0 :])
        to = f.number64(0)
        from_ = f.number64(0)
        when = f.number64(0)
        length = f.number64(0)
        if not hashed or f.count != 4 or length < 0:
            raise in_.fail(f"expected '#<to> <from> <when> <length>' to begin a letter, got '{line_text(line)}'")
        text = in_.bytes(length)
        if text is None:
            raise in_.fail(f"the letter to {to} is cut short: the file ends before its {length} bytes")
        end = in_.raw_line()
        if end is None or line_text(end) != "":
            raise in_.fail(f"the letter to {to} runs past its {length} bytes")
        letters.append(mail_letter(to=to, from_=from_, time=when, text=text))
    return letters


def save_mail_file(g: GameWorld, backup: bool = False) -> bool:
    out = text_writer(MAIL_FILE, backup)
    out.print("{}\n", plrmail_header)
    for m in g.mail:
        out.print("#{:d} {:d} {:d} {:d}\n{}\n", m.to, m.from_, m.time, len(encode(m.text)), m.text)
    return out.commit()


def _is_binary(text: str) -> bool:
    """legacy::is_binary(): not the text file's header, and a whole number of the old file's blocks (an empty file
    is one, of none)."""
    return not text.startswith(plrmail_header) and len(encode(text)) % mail_block_size == 0


def scan_file(g: GameWorld) -> bool:
    """Reads every letter waiting, at boot; False if the file is corrupt (mail is then disabled)."""
    try:
        file = text_reader.open(MAIL_FILE)
    except load_error:
        mud_log("   Mail file non-existant... creating new file.")
        save_mail_file(g)
        return True

    text = file.text
    converted = False
    if _is_binary(text):
        if text:
            raise NotImplementedError("the old binary mail file: convert it with the C++ server first")
        g.mail = []
        converted = True
    else:
        try:
            g.mail = _read_mail_text(file)
        except load_error as e:
            mud_log("SYSERR: {}", e.text())
            mud_log("SYSERR: Error booting mail system -- Mail file corrupt!")
            mud_log("SYSERR: Mail disabled!")
            return False

    mud_log("   {:d} bytes read.", len(encode(text)))
    if converted:
        if not save_mail_file(g, True):
            mud_log("SYSERR: Mail disabled! Unable to write mail file '{}'.", MAIL_FILE)
            return False
        mud_log(
            "Converted {} from the old binary format ({:d} letters); the old file is kept as {}.bak",
            MAIL_FILE,
            len(g.mail),
            MAIL_FILE,
        )
    mud_log("   Mail file read -- {:d} messages.", len(g.mail))
    return True


def has_mail(g: GameWorld, recipient: int) -> bool:
    """(mail.cpp) Whether any letter waits for the player of that idnum."""
    if recipient < 0:
        mud_log("SYSERR: Mail system -- non fatal error #1 (searchee == {:d}).", recipient)
        return False
    return any(m.to == recipient for m in g.mail)

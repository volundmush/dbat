"""The mail file, etc/plrmail, as libs/dbat/src/db/etc/mail_file.cpp: every letter waiting to be received, in the
order they were sent.

  # dbat plrmail 2
  #<to> <from> <when> <length>
  <the letter: exactly length bytes, line ends and all>
  ...

A letter's length counts bytes, as the C++ writes it. (The C++ also converts the old binary block file as it loads;
none of today's data is in it.)
"""

from __future__ import annotations

from dbat.legacy.text import TextReader, is_skipped_line, line_text, scanf
from dbat.structs import mail_letter

__all__ = ["HEADER", "dumps", "is_binary", "loads"]

HEADER = "# dbat plrmail 2"
_BLOCK_SIZE = 256  # legacy_binary.hpp: the old file's blocks


def _bytes(text: str) -> int:
    return len(text.encode("utf-8", "surrogateescape"))


def is_binary(text: str) -> bool:
    """legacy::is_binary(): not the text file's header, and a whole number of the old file's blocks (an empty file is
    one, of none)."""
    return not text.startswith(HEADER) and _bytes(text) % _BLOCK_SIZE == 0


def loads(reader: TextReader) -> list[mail_letter]:
    """The letters; load_error if the file is damaged."""
    line = reader.raw_line()
    if line is None or not line.startswith(HEADER):
        raise reader.fail(f"expected '{HEADER}' to begin the file")
    letters: list[mail_letter] = []
    while (line := reader.raw_line()) is not None:
        if is_skipped_line(line):
            continue
        hashed = line.startswith("#")
        s = scanf(line_text(line)[1 if hashed else 0 :], "%lld %lld %lld %lld")
        to, from_, when, length = (s.get(i, 0) for i in range(4))
        if not hashed or s.read != 4 or length < 0:
            raise reader.fail(f"expected '#<to> <from> <when> <length>' to begin a letter, got '{line_text(line)}'")
        text = reader.bytes(length)
        if text is None:
            raise reader.fail(f"the letter to {to} is cut short: the file ends before its {length} bytes")
        end = reader.raw_line()
        if end is None or line_text(end) != "":
            raise reader.fail(f"the letter to {to} runs past its {length} bytes")
        letters.append(mail_letter(to=to, from_=from_, time=when, text=text))
    return letters


def dumps(letters: list[mail_letter]) -> str:
    out = [f"{HEADER}\n"]
    out += [f"#{m.to:d} {m.from_:d} {m.time:d} {_bytes(m.text):d}\n{m.text}\n" for m in letters]
    return "".join(out)

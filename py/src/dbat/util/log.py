"""The game's log, as libs/dbat/src/util/log.cpp: mud_log() writes a line with the month, day and time before it."""

from __future__ import annotations

import sys
import time
from typing import TextIO

from dbat.util.formatting import Formattable, str_format
lazy from dbat.util.stringutils import asctime_text  # lazy: stringutils needs dbat.io.reader, which logs

__all__ = ["mud_log", "mudlog", "set_logfile"]

_logfile: TextIO = sys.stderr


def set_logfile(f: TextIO) -> None:
    """Where mud_log() writes (stderr until this is called)."""
    global _logfile
    _logfile = f


def mud_log(text: str, *args: Formattable) -> None:
    """The text (formatted as str_format() does, when there are args) on a line of its own, after the time:
    "Nov 27 09:43:00 :: text"."""
    if args:
        text = str_format(text, *args)
    stamp = asctime_text(int(time.time()))[4:]
    _logfile.write(f"{stamp[:15]:<15} :: {text}\n")
    _logfile.flush()


def mudlog(g: object, type_: int, level: int, file: bool, text: str, *args: Formattable) -> None:
    """mud_log() if file, and the text to the immortals online at level or above whose log setting takes type_.
    The online part comes with the descriptors (P6); while the world boots no one is online, so it's only the file
    part so far."""
    if args:
        text = str_format(text, *args)
    if file:
        mud_log(text)

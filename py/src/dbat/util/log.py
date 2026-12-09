"""The game's log, as libs/dbat/src/util/log.cpp: mud_log() writes a line with the month, day and time before it."""

from __future__ import annotations

import os
import sys
import time
from typing import TYPE_CHECKING, TextIO

from dbat.consts import AdminLevel, ConnectionState, LogLevel, PrefFlag

if TYPE_CHECKING:
    from dbat.entities import Character
lazy from dbat.util.stringutils import asctime_text  # lazy: stringutils needs dbat.util.cscan, which logs

__all__ = [
    "log_death_trap",
    "mud_log",
    "mudlog",
    "set_logfile",
    "setup_log",
]

_logfile: TextIO = sys.stderr


def set_logfile(f: TextIO) -> None:
    """Where mud_log() writes (stderr until this is called)."""
    global _logfile
    _logfile = f


def mud_log(text: str) -> None:
    """The text on a line of its own, after the time: "Nov 27 09:43:00 :: text"."""
    stamp = asctime_text(int(time.time()))[4:]
    _logfile.write(f"{stamp[:15]:<15} :: {text}\n")
    _logfile.flush()


def log_level_of(pref: PrefFlag) -> LogLevel:
    """How much of the log someone of those preferences sees."""
    from dbat.consts import LogLevel, PrefFlag

    if PrefFlag.LOG2 in pref:
        return LogLevel.COMPLETE if PrefFlag.LOG1 in pref else LogLevel.NORMAL
    return LogLevel.BRIEF if PrefFlag.LOG1 in pref else LogLevel.OFF


def mudlog(g: object, type_: LogLevel, level: int, file: bool, text: str) -> None:
    """mud_log() if file, and the text to the immortals playing at level or above whose log setting takes type_."""
    from dbat.consts import PlayerFlag
    from dbat.structs import GameWorld

    if file:
        mud_log(text)
    assert isinstance(g, GameWorld)
    level = max(level, AdminLevel.IMMORTAL)
    for _, i in g.descriptors.visit():
        ch = i.character
        if i.state != ConnectionState.PLAYING or ch is None or ch.player_specials is None:  # switch
            continue
        ps = ch.player_specials
        if ch.admlevel < level or PlayerFlag.WRITING in ps.player_flags:
            continue
        if type_ > log_level_of(ps.pref):
            continue
        ch.send(f"@g[ {text} ]\r\n@n")


def log_death_trap(ch: Character) -> None:
    """A death trap hit, logged."""
    g = ch.world
    from dbat.entities.room_utils import room_get_name
    from dbat.vnum import raw_or_none

    mudlog(
        g,
        LogLevel.BRIEF,
        AdminLevel.IMMORTAL,
        True,
        f"{ch.display_name()} hit death trap #{raw_or_none(ch.in_room)} ({room_get_name(g, ch.in_room)})",
    )


def setup_log(filename: str, keep_old_log: bool) -> None:
    """Prefer the file over the descriptor: stderr is pointed at the log file (appended to after a copyover, which
    carries on the same log), so what's printed to stderr goes there too."""
    mode = "a" if keep_old_log else "w"
    if not filename:
        # No filename, set us up with the descriptor we just opened.
        set_logfile(sys.stderr)
        print("Using file descriptor for logging.")
        return
    for name in (filename, "log/syslog", "syslog"):  # the default filename first, then two more tries
        try:
            fd = os.open(name, os.O_WRONLY | os.O_CREAT | (os.O_APPEND if mode == "a" else os.O_TRUNC), 0o644)
        except OSError as e:
            print(f"SYSERR: Error opening file '{name}': {e.strerror}")
            continue
        sys.stderr.flush()
        os.dup2(fd, 2)  # freopen() the descriptor
        os.close(fd)
        set_logfile(sys.stderr)
        print(f"Using log file '{name}' with redirection.")
        return
    # Erp, that didn't work either, just die.
    print("SYSERR: Couldn't open anything to log to, giving up.")
    sys.exit(1)

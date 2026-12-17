"""The game's log, as libs/dbat/src/util/log.cpp: mud_log() writes a line with the month, day and time before it
(PORT_HISTORY.md §8.22).

loguru carries every line: the game's own, and (route_standard_logging()) those the standard library's logging is
given, asyncio's now and a web server's or database's later. Its one game sink writes each the way the game always
has, "Nov 27 09:43:00 :: text", to the stream set_logfile() names; another's line has its logger's name in front, and
an exception's traceback after it. A line's level (from its text: SYSERR, WARNING, or neither) doesn't change it."""

from __future__ import annotations

import logging
import os
import sys
import traceback
from typing import TYPE_CHECKING, TextIO

from loguru import logger

from dbat.consts import AdminLevel, ConnectionState, LogLevel, PrefFlag

if TYPE_CHECKING:
    from loguru import Message

    from dbat.entities import Character
lazy from dbat.util.stringutils import asctime_text  # lazy: stringutils needs dbat.util.cscan, which logs

__all__ = [
    "InterceptHandler",
    "add_json_log",
    "log_death_trap",
    "mud_log",
    "mudlog",
    "route_standard_logging",
    "set_logfile",
    "setup_log",
]

_logfile: TextIO = sys.stderr


def set_logfile(f: TextIO) -> TextIO:
    """Where mud_log() writes (stderr until this is called); returns where it did until now."""
    global _logfile
    before, _logfile = _logfile, f
    return before


def _game_sink(message: Message) -> None:
    """A line the game's way: the time, " :: ", the text (another logger's name before it), and a traceback after."""
    record = message.record
    stamp = asctime_text(int(record["time"].timestamp()))[4:]
    source = record["extra"].get("source")
    text = f"{source}: {record['message']}" if source else record["message"]
    _logfile.write(f"{stamp[:15]:<15} :: {text}\n")
    caught = record["exception"]
    if caught is not None and caught.type is not None:
        _logfile.write("".join(traceback.format_exception(caught.type, caught.value, caught.traceback)))
    _logfile.flush()


logger.remove()  # loguru's own stderr handler: the game sink is the only one
logger.add(_game_sink, level=0, format="{message}", colorize=False, catch=False)


def mud_log(text: str) -> None:
    """The text on a line of its own, after the time: "Nov 27 09:43:00 :: text"."""
    level = "ERROR" if text.startswith("SYSERR") else "WARNING" if text.startswith("WARNING") else "INFO"
    logger.log(level, text)


class InterceptHandler(logging.Handler):
    """The standard library's logging, handed to loguru (loguru's own recipe), its logger's name kept."""

    def emit(self, record: logging.LogRecord) -> None:
        try:
            level: str | int = logger.level(record.levelname).name
        except ValueError:
            level = record.levelno
        logger.bind(source=record.name).opt(exception=record.exc_info).log(level, record.getMessage())


def add_json_log(path: str) -> None:
    """A second log at path (appended to): every line, the game's and others', as one JSON object, its level and time
    with it, for log tools."""
    logger.add(path, serialize=True, level=0)


def route_standard_logging() -> None:
    """Everything the standard library's logging is told, from INFO up, into the game log."""
    logging.basicConfig(handlers=[InterceptHandler()], level=logging.INFO, force=True)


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

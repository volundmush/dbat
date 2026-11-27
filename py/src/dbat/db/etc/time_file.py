"""The time file, etc/time, as libs/dbat/src/db/etc/time_file.cpp: the game's clock and the dates and counters that
last across reboots, a number a line in the order of _FIELDS. The first is the second the game's time began, as the
clock stood when it was saved.

A number that can't be read leaves it, and every one after it, as it was (quirk: as fscanf() stuck there).
"""

from __future__ import annotations

from dbat.consts import TIME_FILE
from dbat.io.load_error import load_error
from dbat.io.reader import fields, text_reader
from dbat.io.writer import text_writer
from dbat.structs import GameWorld, time_info_data
from dbat.systems.time import mud_time_to_secs
from dbat.util.cint import int32
from dbat.util.log import mud_log
from dbat.vnum import raw_or_none, room_vnum, vnum_or_none

__all__ = ["read_time_file", "save_mud_time"]

# Each field, by name, and its kind: "begin" (the beginning of the game's time), "time" (a time_t), "int" or
# "room" (a room vnum or none)
_FIELDS = (
    (None, "begin"),
    ("NEWSUPDATE", "time"),
    ("BOARDNEWMORT", "time"),
    ("BOARDNEWDUO", "time"),
    ("BOARDNEWCOD", "time"),
    ("BOARDNEWBUI", "time"),
    ("BOARDNEWIMM", "time"),
    ("INTERESTTIME", "time"),
    ("LASTINTEREST", "time"),
    ("HIGHPCOUNT", "int"),
    ("PCOUNTDATE", "time"),
    ("WISHTIME", "time"),
    ("PCOUNT", "int"),
    ("LASTPAYOUT", "time"),
    ("LASTPAYTYPE", "int"),
    ("LASTNEWS", "int"),
    ("dballtime", "int"),
    ("SELFISHMETER", "int"),
    ("SHADOW_DRAGON1", "room"),
    ("SHADOW_DRAGON2", "room"),
    ("SHADOW_DRAGON3", "room"),
    ("SHADOW_DRAGON4", "room"),
    ("SHADOW_DRAGON5", "room"),
    ("SHADOW_DRAGON6", "room"),
    ("SHADOW_DRAGON7", "room"),
    ("ERAPLAYERS", "int"),
)


def read_time_file(g: GameWorld, beginning: int) -> int:
    """Reads etc/time into g; returns the beginning of the game's time (beginning, if the file doesn't say)."""
    try:
        reader = text_reader.open(TIME_FILE)
    except load_error:
        mud_log("SYSERR: Can't read from '{}' time file.", TIME_FILE)
        return beginning
    f = fields(reader.text)
    for name, kind in _FIELDS:
        before = f.count
        n = f.number64(0) if kind in ("begin", "time") else int32(f.number(0))
        if f.count == before:
            continue  # unread: as it was (and every read after this fails too)
        match kind:
            case "begin":
                beginning = n
            case "room":
                setattr(g, name, vnum_or_none(room_vnum, n))  # type: ignore[arg-type]
            case _:
                setattr(g, name, n)  # type: ignore[arg-type]
    return beginning


def save_mud_time(g: GameWorld, when: time_info_data) -> None:
    """Writes the time in when, and the counters, to etc/time."""
    out = text_writer(TIME_FILE)
    for name, kind in _FIELDS:
        if kind == "begin":
            out.write(f"{mud_time_to_secs(g, when):d}\n")
        elif kind == "room":
            out.write(f"{raw_or_none(getattr(g, name)):d}\n")  # type: ignore[arg-type]
        else:
            out.write(f"{getattr(g, name):d}\n")  # type: ignore[arg-type]
    out.commit()

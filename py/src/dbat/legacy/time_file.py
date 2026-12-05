"""The time file, etc/time, as libs/dbat/src/db/etc/time_file.cpp: the game's clock and the dates and counters that
last across reboots, a number a line in the order of FIELDS. The first is the second the game's time began, as the
clock stood when it was saved.

A line whose number can't be read, or a line missing at the end, leaves its field as it was, logged.
"""

from __future__ import annotations

from dbat.legacy.text import scanf
from dbat.structs import GameWorld, time_info_data
from dbat.systems.time import mud_time_to_secs
from dbat.util.log import mud_log
from dbat.vnum import raw_or_none, room_vnum, vnum_or_none

__all__ = ["FIELDS", "dumps", "loads"]

# Each field, by name, and its kind: "begin" (the beginning of the game's time), "time" (a time_t), "int" or "room"
# (a room vnum or none)
FIELDS = (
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


def loads(g: GameWorld, text: str, beginning: int) -> int:
    """The file's text read into g; returns the beginning of the game's time (beginning, if the file doesn't say)."""
    lines = text.removesuffix("\n").split("\n") if text else []
    if len(lines) < len(FIELDS):
        mud_log("SYSERR: etc/time: has {:d} of its {:d} lines; leaving the rest as they were.", len(lines), len(FIELDS))
    for i, ((name, kind), line) in enumerate(zip(FIELDS, lines, strict=False)):
        (n,) = scanf(line, "%lld")
        if n is None:
            mud_log("SYSERR: etc/time: line {:d} ({}) isn't a number; leaving it as it was.", i + 1, name or "the time")
            continue
        match kind:
            case "begin":
                beginning = n
            case "room":
                setattr(g, name, vnum_or_none(room_vnum, n))  # type: ignore[arg-type]
            case _:
                setattr(g, name, n)  # type: ignore[arg-type]
    return beginning


def dumps(g: GameWorld, when: time_info_data) -> str:
    """The file: the time in when, and the counters."""
    out: list[str] = []
    for name, kind in FIELDS:
        if kind == "begin":
            out.append(f"{mud_time_to_secs(g, when):d}\n")
        elif kind == "room":
            out.append(f"{raw_or_none(getattr(g, name)):d}\n")  # type: ignore[arg-type]
        else:
            out.append(f"{getattr(g, name):d}\n")  # type: ignore[arg-type]
    return "".join(out)

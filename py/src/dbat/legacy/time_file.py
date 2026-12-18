"""The time file, etc/time, as libs/dbat/src/db/etc/time_file.cpp: the game's clock and the dates and counters that
last across reboots, a number a line in the order of FIELDS. The first is the second the game's time began, as the
clock stood when it was saved.

A line whose number can't be read, or a line missing at the end, leaves its field as it was, logged.
"""

from __future__ import annotations

from dbat.legacy.text import scanf
from dbat.structs import GameWorld, TimeInfo
from dbat.systems.time import mud_time_to_secs
from dbat.util.log import mud_log
from dbat.vnum import room_vnum, vnum_or_none

__all__ = ["FIELDS", "dumps", "loads"]

# Each field, by name, and its kind: "begin" (the beginning of the game's time), "time" (a time_t), "int" or "room"
# (a room vnum or none, or a tile as "#A2:59:399:2")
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
        mud_log(f"SYSERR: etc/time: has {len(lines)} of its {len(FIELDS)} lines; leaving the rest as they were.")
    for i, ((name, kind), line) in enumerate(zip(FIELDS, lines, strict=False)):
        if kind == "room" and line.startswith("#") and (tile := g.place_named(line.strip())) is not None:
            setattr(g, name, tile)  # type: ignore[arg-type]
            continue
        (n,) = scanf(line, "%lld")
        if n is None:
            mud_log(f"SYSERR: etc/time: line {i + 1} ({name or 'the time'}) isn't a number; leaving it as it was.")
            continue
        match kind:
            case "begin":
                beginning = n
            case "room":
                setattr(g, name, g.at(vnum_or_none(room_vnum, n)))  # type: ignore[arg-type]
            case _:
                setattr(g, name, n)  # type: ignore[arg-type]
    return beginning


def dumps(g: GameWorld, when: TimeInfo) -> str:
    """The file: the time in when, and the counters."""
    out: list[str] = []
    for name, kind in FIELDS:
        if kind == "begin":
            out.append(f"{mud_time_to_secs(g, when):d}\n")
        elif kind == "room":
            out.append(f"{getattr(g, name).shown}\n")  # type: ignore[arg-type]  # (a tile as "#A2:59:399:2")
        else:
            out.append(f"{getattr(g, name):d}\n")  # type: ignore[arg-type]
    return "".join(out)

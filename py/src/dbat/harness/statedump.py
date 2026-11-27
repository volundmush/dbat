"""statedump.txt, as tools/statedump.cpp writes it: a canonical text dump of what the boot loaded, compared with the
C++'s (PYTHON_PORT.md §9.1, P2). Ported a section at a time, as the loaders are; SECTIONS lists those done."""

from __future__ import annotations

from collections.abc import Callable
from typing import TextIO

from dbat.dg.program import program
from dbat.flag_set import FLAG_WORDS, flag_set
from dbat.io.files import encode
from dbat.structs import GameWorld, extra_descr_data
from dbat.util.cint import int16
from dbat.util.formatting import str_format
from dbat.vnum import raw_or_none, trig_vnum

__all__ = ["SECTIONS", "section_of", "state_dump"]


def text(s: str) -> str:
    """A text, short, or as its length and FNV-1a hash (of its bytes, as the C++ has them)."""
    data = encode(s)
    if len(data) <= 60 and "\r" not in s and "\n" not in s:
        return f"'{s}'"
    h = 14695981039346656037
    for c in data:
        h = ((h ^ c) * 1099511628211) & 0xFFFFFFFFFFFFFFFF
    return f"<{len(data):d} bytes {h:016x}>"


def bits(flags: flag_set[object]) -> str:  # type: ignore[type-var]
    return ",".join(str(flags.word(i)) for i in range(FLAG_WORDS))


def zones(g: GameWorld, out: TextIO) -> None:
    for z in g.zones.all():
        out.write(
            str_format(
                "zone {:d} {} builders {} life {:d} age {:d} rooms {:d}-{:d} mode {:d} levels {:d}-{:d} flags {}\n",
                z.number,
                text(z.name),
                text(z.builders),
                z.lifespan,
                z.age,
                z.bot,
                z.top,
                z.reset_mode,
                z.min_level,
                z.max_level,
                bits(z.zone_flags),  # pyright: ignore[reportArgumentType]
            )
        )
        for c in z.cmd:  # a command without a global name or value has none: "(null)", as the char * had it
            out.write(
                str_format(
                    "  {:c} if {:d} {:d} {:d} {:d} {:d} {:d} line {:d} {} {}\n",
                    c.command,
                    int(c.if_flag),
                    c.arg1,
                    c.arg2,
                    c.arg3,
                    c.arg4,
                    c.arg5,
                    c.line,
                    "(null)" if not c.sarg1 else text(c.sarg1),
                    "(null)" if not c.sarg2 else text(c.sarg2),
                )
            )


def ex_descs(descs: list[extra_descr_data], out: TextIO) -> None:
    for e in descs:
        out.write(f"  extra {text(e.keyword)} {text(e.description)}\n")


def scripts(protos: list[trig_vnum], out: TextIO) -> None:
    if protos:
        out.write("  triggers" + "".join(f" {t.value:d}" for t in protos) + "\n")


def rooms(g: GameWorld, out: TextIO) -> None:
    for vnum, r in g.rooms.visit():
        out.write(
            str_format(
                "room {:d} zone {:d} sector {:d} flags {} light {:d} timed {:d} dmg {:d} gravity {:d} geffect {:d} "
                "func {:d}\n",
                vnum,
                r.zone.number.value if r.zone is not None else -1,
                r.sector_type,
                bits(r.room_flags),  # pyright: ignore[reportArgumentType]
                r.light,
                r.timed,
                r.dmg,
                r.gravity,
                r.geffect,
                int(r.func is not None),
            )
        )
        out.write(f"  {text(r.name)} {text(r.description)}\n")
        for d, e in enumerate(r.dir_option):
            if e is not None:
                out.write(
                    str_format(
                        "  exit {:d} to {:d} key {:d} info {:d} dc {:d} {:d} {:d} {:d} save {:d} {:d} "
                        "fail {:d} {:d} {} {}\n",
                        d,
                        raw_or_none(e.to_room),
                        raw_or_none(e.key),
                        int16(e.exit_info.word(0)),
                        e.dclock,
                        e.dchide,
                        e.dcskill,
                        e.dcmove,
                        e.failsavetype,
                        e.dcfailsave,
                        raw_or_none(e.failroom),
                        raw_or_none(e.totalfailroom),
                        text(e.keyword),
                        text(e.general_description),
                    )
                )
        ex_descs(r.ex_description, out)
        scripts(r.proto_script, out)
        here = ""  # what the room holds: nothing before the zone resets (P3)
        if r.contents or r.people:
            raise NotImplementedError("a room that holds something: the state dump of objects and characters is P3")
        if here:
            out.write(f"  holds{here}\n")


def triggers(g: GameWorld, out: TextIO) -> None:
    for vnum, ix in g.trig_index.visit():
        t = ix.proto
        assert t is not None
        p = t.program
        assert p is None or isinstance(p, program)
        out.write(
            str_format(
                "trig {:d} {} attach {:d} types {:d} narg {:d} arg {} runs {:d} lines {:d}\n",
                vnum,
                text(t.name),
                t.attach_type,
                t.trigger_type,
                t.narg,
                text(t.arglist),
                int(p is not None and p.runs()),
                len(p.lines) if p is not None else 0,
            )
        )


# The sections in the order the C++ writes them, by the first word of their lines; those ported so far have a
# writer. A section's indented lines belong to the line before them.
SECTIONS: list[tuple[str, tuple[str, ...], Callable[[GameWorld, TextIO], None] | None]] = [
    ("zones", ("zone",), zones),
    ("rooms", ("room",), rooms),
    ("mobiles", ("mob",), None),
    ("objects", ("obj",), None),
    ("triggers", ("trig",), triggers),
    ("help", ("help", "context"), None),
    ("socials", ("social",), None),
    ("tables", ("levels", "ban", "invalid", "disabled", "assembly", "top", "time", "text"), None),
    ("houses", ("house",), None),
    ("mail", ("letter",), None),
    ("boards", ("board",), None),
]


def section_of(dump: str) -> dict[str, list[str]]:
    """A dump's lines by section."""
    by_word = {w: name for name, words, _ in SECTIONS for w in words}
    out: dict[str, list[str]] = {name: [] for name, _, _ in SECTIONS}
    current = None
    for ln in dump.splitlines(keepends=True):
        if not ln.startswith(" "):
            current = by_word.get(ln.split(" ", 1)[0].rstrip("\n"))
        if current is None:
            raise ValueError(f"a line of no section: {ln!r}")
        out[current].append(ln)
    return out


def state_dump(g: GameWorld, path: str) -> list[str]:
    """Writes the ported sections to path; returns their names."""
    done: list[str] = []
    with open(path, "w", encoding="utf-8", errors="surrogateescape", newline="") as out:
        for name, _, write in SECTIONS:
            if write is not None:
                write(g, out)
                done.append(name)
    return done

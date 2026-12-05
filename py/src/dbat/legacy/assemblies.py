"""The assemblies, etc/assemblies, as libs/dbat/src/db/etc/assemblies.cpp: what each assembled object is made of.

Vnum                #<vnum> <type>
Component           #<vnum> <extract> <in room>
...
"""

from __future__ import annotations

from dbat.consts import AssemblyType
from dbat.entities.assemblies import assemblyAddComponent, assemblyCreate
from dbat.legacy.text import TextReader, scanf
from dbat.structs import GameWorld
from dbat.util.args import skip_spaces, take_word
from dbat.util.ctype import lower
from dbat.util.log import mud_log
from dbat.util.stringutils import search_block, str_eq_nocase
from dbat.vnum import obj_vnum, raw_or_none

__all__ = ["dumps", "loads"]


def loads(g: GameWorld, reader: TextReader) -> None:
    """The assemblies, into g.assemblies; what can't be read is logged and passed over."""
    path = reader.name
    current: obj_vnum | None = None  # the assembly being read, or none
    for line in reader.lines():
        tag, rest = take_word(line)
        rest = skip_spaces(rest)
        lineno = reader.line_number
        if not tag:
            continue
        after_hash = rest[1:] if rest.startswith("#") else ""
        if str_eq_nocase(tag, "Component"):
            s = scanf(after_hash, "%d %d %d")
            part = s.get(0, 0)
            if s.read != 3:
                mud_log("SYSERR: bootAssemblies(): Invalid format in file {}, line {:d}: szTag={}, szLine={}.", path,
                        lineno, tag, rest)  # fmt: skip
            elif current is None or not assemblyAddComponent(g, current, obj_vnum(part), s[1] != 0, s[2] != 0):
                mud_log("SYSERR: bootAssemblies(): Could not add component #{:d} to assembly #{:d}.", part,
                        raw_or_none(current))  # fmt: skip
        elif str_eq_nocase(tag, "Vnum"):
            s = scanf(after_hash, "%d %s")
            raw = s.get(0, -1)
            type_ = s.get(1, "")
            current = obj_vnum(raw)
            if s.read != 2:
                mud_log("SYSERR: bootAssemblies(): Invalid format in file {}, line {:d}.", path, lineno)
                current = None
            elif (i_type := search_block(type_, AssemblyType.labels(), True)) < 0:
                mud_log("SYSERR: bootAssemblies(): Invalid type '{}' for assembly vnum #{:d} at line {:d}.",
                        lower(type_), raw, lineno)  # fmt: skip
                current = None
            elif not assemblyCreate(g, current, list(AssemblyType)[i_type]):
                mud_log("SYSERR: bootAssemblies(): Could not create assembly for vnum #{:d}, type {}.", raw,
                        lower(type_))  # fmt: skip
                current = None
        else:
            mud_log("SYSERR: Invalid tag '{}' in file {}, line #{:d}.", tag, path, lineno)


def dumps(g: GameWorld) -> str:
    out: list[str] = []
    for i, a in enumerate(g.assemblies):
        if i > 0:
            out.append("\n")
        out.append(f"Vnum                #{a.lVnum.value:d} {a.uchAssemblyType.label}\n")
        out += [
            f"Component           #{c.lVnum.value:d} {int(c.bExtract):d} {int(c.bInRoom):d}\n" for c in a.components
        ]
    return "".join(out)

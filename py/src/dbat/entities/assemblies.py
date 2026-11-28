"""Assemblies, as libs/dbat/src/entities/assemblies.cpp: so far the table, and loading and saving it.

The assemblies file, etc/assemblies:

  Vnum      #<the assembled object's vnum> <its type, as AssemblyTypes[] names it>
  Component #<a part's vnum> <whether it is used up> <whether it may be in the room>
  ...

with a blank line between assemblies.
"""

from __future__ import annotations

from dbat.consts import ASSEMBLIES_FILE, MAX_ASSM, AssemblyTypes
from dbat.entities.objects import obj_proto_of
from dbat.io.load_error import load_error
from dbat.io.reader import fields, text_reader
from dbat.io.writer import text_writer
from dbat.name_table import type_name
from dbat.structs import GameWorld, assembly_data, char_data, component_data, obj_data
from dbat.util.args import skip_spaces, take_word
from dbat.util.cint import cdiv
from dbat.util.ctype import lower
from dbat.util.formatting import str_format
from dbat.util.log import mud_log
from dbat.util.stringutils import search_block, str_eq_nocase
from dbat.vnum import obj_vnum, raw_or_none

__all__ = [
    "assemblyAddComponent",
    "assemblyBootAssemblies",
    "assemblyCheckComponents",
    "assemblyCreate",
    "assemblyDestroy",
    "assemblyFindAssembly",
    "assemblyGetAssemblyPtr",
    "assemblyGetType",
    "assemblyListToChar",
    "assemblySaveAssemblies",
]


def _get_index(g: GameWorld, v: obj_vnum) -> int:
    """The assembly's place in the table, by binary search, or -1 (C's division, as the C++ searches)."""
    table = g.g_pAssemblyTable
    bottom, top = 0, g.g_lNumAssemblies - 1
    while True:
        middle = cdiv(bottom + top, 2)
        if table[middle].lVnum == v:
            return middle
        if bottom >= top:
            return -1
        if table[middle].lVnum > v:
            top = middle - 1
        else:
            bottom = middle + 1


def assemblyGetAssemblyPtr(g: GameWorld, v: obj_vnum) -> assembly_data | None:
    if not g.g_pAssemblyTable:
        return None
    i = _get_index(g, v)
    return g.g_pAssemblyTable[i] if i >= 0 else None


def assemblyCreate(g: GameWorld, v: obj_vnum, assembled_type: int) -> bool:
    """A new, empty assembly for v, in its place in the table; False if v or the type is out of range, or v has one."""
    if v.value < 0 or not 0 <= assembled_type < MAX_ASSM:
        return False
    table = g.g_pAssemblyTable
    middle = 0
    if not table:
        g.g_lNumAssemblies = 1
        table.append(assembly_data())
    else:
        bottom, top = 0, g.g_lNumAssemblies - 1
        while True:
            middle = cdiv(bottom + top, 2)
            if table[middle].lVnum == v:
                return False
            if bottom >= top:
                break
            if table[middle].lVnum > v:
                top = middle - 1
            else:
                bottom = middle + 1
        if table[middle].lVnum <= v:
            middle += 1
        table.insert(middle, assembly_data())
        g.g_lNumAssemblies += 1
    a = table[middle]
    a.lNumComponents = 0
    a.lVnum = v
    a.pComponents = []
    a.uchAssemblyType = assembled_type
    return True


def assemblyAddComponent(g: GameWorld, v: obj_vnum, component: obj_vnum, extract: bool, in_room: bool) -> bool:
    a = assemblyGetAssemblyPtr(g, v)
    if a is None:
        mud_log("SYSERR: assemblyAddComponent(): Invalid 'lVnum' #{:d}.", v)
        return False
    if g.obj_proto.find(component) is None:
        mud_log("SYSERR: assemblyAddComponent(): Invalid 'lComponentVnum' #{:d}.", component)
        return False
    a.pComponents.append(component_data(bExtract=extract, bInRoom=in_room, lVnum=component))
    a.lNumComponents += 1
    return True


def assemblyBootAssemblies(g: GameWorld) -> None:
    try:
        reader = text_reader.open(ASSEMBLIES_FILE)
    except load_error:
        mud_log("SYSERR: assemblyBootAssemblies(): Couldn't open file '{}' for reading.", ASSEMBLIES_FILE)
        return
    current: obj_vnum | None = None  # the assembly being read, or none
    while (line := reader.line()) is not None:
        tag, rest = take_word(line)
        rest = skip_spaces(rest)
        lineno = reader.line_number
        if not tag:
            continue
        after_hash = rest[1:] if rest.startswith("#") else ""
        if str_eq_nocase(tag, "Component"):
            f = fields(after_hash)
            part = f.number(0)
            extract = f.number(0)
            in_room = f.number(0)
            if f.count != 3:
                mud_log("SYSERR: bootAssemblies(): Invalid format in file {}, line {:d}: szTag={}, szLine={}.",
                        ASSEMBLIES_FILE, lineno, tag, rest)  # fmt: skip
            elif current is None or not assemblyAddComponent(g, current, obj_vnum(part), extract != 0, in_room != 0):
                mud_log("SYSERR: bootAssemblies(): Could not add component #{:d} to assembly #{:d}.", part,
                        raw_or_none(current))  # fmt: skip
        elif str_eq_nocase(tag, "Vnum"):
            f = fields(after_hash)
            raw = f.number(-1)
            read = f.count == 1
            current = obj_vnum(raw)
            type_ = f.word("")
            if not (read and f.count == 2):
                mud_log("SYSERR: bootAssemblies(): Invalid format in file {}, line {:d}.", ASSEMBLIES_FILE, lineno)
                current = None
            elif (i_type := search_block(type_, AssemblyTypes, True)) < 0:
                mud_log("SYSERR: bootAssemblies(): Invalid type '{}' for assembly vnum #{:d} at line {:d}.",
                        lower(type_), raw, lineno)  # fmt: skip
                current = None
            elif not assemblyCreate(g, current, i_type):
                mud_log("SYSERR: bootAssemblies(): Could not create assembly for vnum #{:d}, type {}.", raw,
                        lower(type_))  # fmt: skip
                current = None
        else:
            mud_log("SYSERR: Invalid tag '{}' in file {}, line #{:d}.", tag, ASSEMBLIES_FILE, lineno)


def assemblySaveAssemblies(g: GameWorld) -> None:
    out = text_writer(ASSEMBLIES_FILE)
    for i in range(g.g_lNumAssemblies):
        a = g.g_pAssemblyTable[i]
        out.write(f"Vnum                #{a.lVnum.value:d} {type_name(AssemblyTypes, a.uchAssemblyType)}\n")
        for j in range(a.lNumComponents):
            c = a.pComponents[j]
            out.write(f"Component           #{c.lVnum.value:d} {int(c.bExtract):d} {int(c.bInRoom):d}\n")
        if i < g.g_lNumAssemblies - 1:
            out.write("\n")
    out.commit()


def assemblyCheckComponents(g: GameWorld, lVnum: obj_vnum, pCharacter: char_data | None, extract_yes: bool) -> bool:
    """Whether pCharacter has every part of the assembly (carried, or in the room where it may be); the parts used
    up are extracted if extract_yes and all are there, the rest put back where they were."""
    from dbat.entities.extract import extract_obj
    from dbat.entities.relocate import obj_from_char, obj_from_room, obj_to_char, obj_to_room
    from dbat.entities.room_utils import room_contents_slot
    from dbat.registry import id_list
    from dbat.systems.search import get_obj_in_list_num

    if pCharacter is None:
        mud_log("SYSERR: NULL assemblyCheckComponents(): 'pCharacter'.")
        return False
    assembly = assemblyGetAssemblyPtr(g, lVnum)
    if assembly is None:
        mud_log("SYSERR: NULL assemblyCheckComponents(): Invalid 'lVnum' #{:d}.", raw_or_none(lVnum))
        return False
    if not assembly.pComponents or assembly.lNumComponents <= 0:
        return False

    found: list[obj_data | None] = [None] * assembly.lNumComponents
    ok = True
    for i in range(assembly.lNumComponents):
        if not ok:
            break
        part = assembly.pComponents[i]
        if obj_proto_of(g, part.lVnum) is None:
            ok = False
        elif part.bInRoom:
            found[i] = get_obj_in_list_num(g, part.lVnum, room_contents_slot(g, pCharacter.in_room) or id_list())
            if found[i] is None:
                ok = False
            else:
                obj_from_room(g, found[i])
        else:
            found[i] = get_obj_in_list_num(g, part.lVnum, pCharacter.carrying)
            if found[i] is None:
                ok = False
            else:
                obj_from_char(g, found[i])

    for i, obj in enumerate(found):
        if obj is None:
            continue
        part = assembly.pComponents[i]
        if part.bExtract and ok and extract_yes:
            extract_obj(g, obj)
        elif part.bInRoom:
            obj_to_room(g, obj, pCharacter.in_room)
        else:
            obj_to_char(g, obj, pCharacter)
    return ok


def assemblyGetType(g: GameWorld, lVnum: obj_vnum) -> int:
    assembly = assemblyGetAssemblyPtr(g, lVnum)
    if assembly is None:
        mud_log("SYSERR: assemblyGetType(): Invalid 'lVnum' #{:d}.", raw_or_none(lVnum))
        return -1
    return assembly.uchAssemblyType


def assemblyFindAssembly(g: GameWorld, pszAssemblyName: str) -> obj_vnum | None:
    """The first assembly whose object is named so."""
    from dbat.systems.search import isname

    if not g.g_pAssemblyTable or not pszAssemblyName:
        return None
    for a in g.g_pAssemblyTable[: g.g_lNumAssemblies]:
        proto = obj_proto_of(g, a.lVnum)
        if proto is None:
            mud_log("SYSERR: assemblyFindAssembly(): Invalid vnum #{:d} in assembly table.", raw_or_none(a.lVnum))
        elif isname(pszAssemblyName, proto.name):
            return a.lVnum
    return None


def assemblyListToChar(g: GameWorld, pCharacter: char_data | None) -> None:
    """Every assembly and its components (show assemblies)."""
    from dbat.entities.character_utils import send_to_char
    from dbat.entities.objects import obj_proto_of

    if pCharacter is None:
        mud_log("SYSERR: assemblyListAssembliesToChar(): NULL 'pCharacter'.")
        return
    if not g.g_pAssemblyTable:
        send_to_char(g, pCharacter, "No assemblies exist.\r\n")
        return

    send_to_char(g, pCharacter, "The following assemblies exists:\r\n")
    for i in range(g.g_lNumAssemblies):
        a = g.g_pAssemblyTable[i]
        proto = obj_proto_of(g, a.lVnum)
        if proto is None:
            send_to_char(g, pCharacter, "[-----] ***RESERVED***\r\n")
            mud_log("SYSERR: assemblyListToChar(): Invalid vnum #{:d} in assembly table.", raw_or_none(a.lVnum))
            continue
        send_to_char(
            g,
            pCharacter,
            str_format(
                "[{:>5d}] {} ({})\r\n",
                raw_or_none(a.lVnum),
                proto.short_description,
                type_name(AssemblyTypes, a.uchAssemblyType),
            ),
        )
        for j in range(a.lNumComponents):
            c = a.pComponents[j]
            part = obj_proto_of(g, c.lVnum)
            if part is None:
                send_to_char(g, pCharacter, " -----: ***RESERVED***\r\n")
                mud_log(
                    "SYSERR: assemblyListToChar(): Invalid component vnum #{:d} in assembly for vnum #{:d}.",
                    raw_or_none(c.lVnum),
                    raw_or_none(a.lVnum),
                )
            else:
                send_to_char(
                    g,
                    pCharacter,
                    str_format(
                        " {:>5d}: {:<20.20} Extract={:<3.3} InRoom={:<3.3}\r\n",
                        raw_or_none(c.lVnum),
                        part.short_description,
                        "Yes" if c.bExtract else "No",
                        "Yes" if c.bInRoom else "No",
                    ),
                )


def assemblyDestroy(g: GameWorld, v: obj_vnum) -> bool:
    """Takes v's assembly out of the table; False, and logged, if it has none."""
    i = _get_index(g, v) if g.g_pAssemblyTable else -1
    if i < 0:
        mud_log(str_format("SYSERR: assemblyDestroy(): Invalid 'lVnum' #{:d}.", v))
        return False
    del g.g_pAssemblyTable[i]
    g.g_lNumAssemblies -= 1
    return True

#!/usr/bin/env python3
"""gen_py_accessors.py: writes py/src/dbat/entities/accessors.py, the Python port's simple accessors, from
libs/dbat/src/entities/*_utils.cpp.

An accessor whose body is one of these shapes is written as a Python function of the same name:

  return p->a.b[i];                        a field read
  p->a.b[i] = v;                           a field written
  ps = ps_of(g, ch, "f"); return ps ? ps->a : <default>;     a player-only field read (an NPC's reads the default,
  ps = ps_of(g, ch, "f"); if (ps) return ps->a; return {};    logged)
  ps = ps_of(g, ch, "f"); if (ps) ps->a = v;                  a player-only field written (an NPC's isn't, logged)
  return p->x_uid ? char_by_id(g, p->x_uid) : nullptr;       an entity held by its id (obj_by_id too)
  p->x_uid = v ? char_get_id(v) : 0;                          and set (obj_get_id too)

A value is narrowed to the function's own parameter or return type as C++ converts it (int8, uint8, int16, uint16,
float32, bool): the fields narrow too (dbat.structs), so this only matters where the types differ. A flag_set given to
a setter is copied, as C++ copies the value. Anything else, including a setter of any other struct, isn't written:
it has logic, or C++'s value semantics, and is ported by hand. The ones not written are listed when this runs.

The C++ is frozen, so this only needs running again if it changes; once the port is done it's retired.
"""

from __future__ import annotations

import pathlib
import re
import subprocess
import sys
from dataclasses import dataclass

import clang.cindex as ci

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "libs/dbat/src/entities"
INCLUDE = ROOT / "libs/dbat/include"
OUT = ROOT / "py/src/dbat/entities/accessors.py"
FILES = ["character_utils.cpp", "object_utils.cpp", "room_utils.cpp", "zone_utils.cpp", "shop_utils.cpp",
         "guild_utils.cpp"]  # fmt: skip

sys.path.insert(0, str(ROOT / "tools"))
import gen_py_structs as structs  # noqa: E402

TK = ci.TypeKind
PATH = r"(?:[A-Za-z_]\w*(?: \[ [A-Za-z_]\w* \])?)(?: (?:\.|->) [A-Za-z_]\w*(?: \[ [A-Za-z_]\w* \])?)*"
PS = r"struct player_special_data \* ps = ps_of \( g , (\w+) , \"(\w+)\" \) ;"
SHAPES = [
    ("get", re.compile(rf"\{{ return \(? ?(\w+) \)? ?-> ({PATH}) ; \}}")),
    ("set", re.compile(rf"\{{ (\w+) -> ({PATH}) = (\w+) ; \}}")),
    ("ps_get", re.compile(rf"\{{ {PS} return ps \? ps -> ({PATH}) : (.+?) ; \}}")),
    ("ps_get_empty", re.compile(rf"\{{ {PS} if \( ps \) return ps -> ({PATH}) ; return \{{ \}} ; \}}")),
    ("ps_set", re.compile(rf"\{{ {PS} if \( ps \) ps -> ({PATH}) = (\w+) ; \}}")),
    ("uid_get", re.compile(rf"\{{ return (\w+) -> ({PATH}) \? (char|obj)_by_id \( g , \1 -> \2 \) : nullptr ; \}}")),
    ("uid_set", re.compile(rf"\{{ (\w+) -> ({PATH}) = (\w+) \? (?:char|obj)_get_id \( \3 \) : 0 ; \}}")),
]
DEFAULTS = {"0": "0", "room_vnum { 0 }": "room_vnum(0)", "zone_vnum { 0 }": "zone_vnum(0)", "nullptr": "None"}


@dataclass
class Accessor:
    name: str
    params: list[tuple[str, str]]  # (name, Python type)
    returns: str  # the Python type, or "None"
    body: list[str]
    source: str


def path_py(path: str) -> str:
    """A C++ member path as Python: "a -> b [ i ] . c" is "a.b[i].c"."""
    return path.replace(" -> ", ".").replace(" . ", ".").replace(" [ ", "[").replace(" ]", "]")


def narrowing(t: ci.Type) -> str | None:
    if t.get_canonical().kind == TK.BOOL:
        return "bool"
    return structs.narrowing(t)


def plain(t: ci.Type) -> bool:
    """Whether a value of type t can be shared: no struct but a string, vnum or optional of one."""
    c = t.get_canonical()
    if c.kind != TK.RECORD:
        return True
    name = c.get_declaration().spelling
    return name in ("basic_string", "basic_string_view", "vnum", "optional")


def main() -> None:
    ci.Config.set_library_file(structs.LIBCLANG)
    recs = structs.records(structs.parse())
    mapper = structs.Mapper(recs, {})
    index = ci.Index.create()
    made: list[Accessor] = []
    skipped: list[str] = []
    for name in FILES:
        tu = index.parse(str(SRC / name), args=["-std=c++2c", "-x", "c++", f"-I{INCLUDE}"])
        for c in tu.cursor.get_children():
            if c.kind != ci.CursorKind.FUNCTION_DECL or not c.is_definition():
                continue
            if c.location.file is None or not c.location.file.name.endswith(name):
                continue
            if c.storage_class == ci.StorageClass.STATIC:
                continue
            body = next((x for x in c.get_children() if x.kind == ci.CursorKind.COMPOUND_STMT), None)
            if body is None:
                continue
            text = " ".join(t.spelling for t in body.get_tokens() if t.kind != ci.TokenKind.COMMENT)
            made_one = make(c, text, mapper)
            if made_one is None:
                skipped.append(c.spelling)
            else:
                made.append(made_one)
    # C++ overloads: the same body twice (a const and a non-const version) is one function; different ones can't
    # be, in Python, and are ported by hand
    by_name: dict[str, list[Accessor]] = {}
    for a in made:
        by_name.setdefault(a.name, []).append(a)
    made = []
    for name, group in by_name.items():
        if all(a.body == group[0].body and a.params == group[0].params for a in group):
            made.append(group[0])
        else:
            skipped.append(f"{name} (overloaded)")
    write(made)
    for step in (["format", "-q"], ["check", "--fix", "-q"], ["format", "-q"]):
        subprocess.run(["uv", "run", "ruff", *step, str(OUT)], cwd=ROOT / "py", check=True)
    print(f"py/src/dbat/entities/accessors.py: {len(made)} accessors; {len(skipped)} left to port by hand")
    if "-v" in sys.argv:
        print("\n".join(skipped))


def ptype(t: ci.Type, mapper: structs.Mapper, nullable: bool = False) -> str | None:
    """A parameter's or result's Python type: a pointer to a struct as that struct (a parameter is never null here;
    a result may be, if nullable), a reference as what it refers to."""
    c = t.get_canonical()
    if c.kind in (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE):
        c = c.get_pointee()
    if c.kind == TK.POINTER and c.get_pointee().get_canonical().kind == TK.RECORD:
        found = mapper.py(c, ci.conf.lib.clang_getNullCursor())  # type: ignore[attr-defined]
        if found is None:
            return None
        return found if nullable else found.removesuffix(" | None")
    return mapper.py(c, ci.conf.lib.clang_getNullCursor())  # type: ignore[attr-defined]


def make(c: ci.Cursor, text: str, mapper: structs.Mapper) -> Accessor | None:
    params: list[tuple[str, str]] = []
    arguments = list(c.get_arguments())
    for n, p in enumerate(arguments):
        # a setter's value may be null (nullptr to clear a pointer); the entities it's given never are
        pt = ptype(p.type, mapper, nullable=n == len(arguments) - 1 and c.spelling.startswith(("char_set_", "obj_set_",
                                                                                               "room_set_", "zone_set_",
                                                                                               "shop_set_",
                                                                                               "guild_set_")))
        if pt is None or not p.spelling:
            return None
        params.append((p.spelling, pt))
    result = c.result_type
    returns = "None" if result.kind == TK.VOID else ptype(result, mapper, nullable=True)
    if returns is None:
        return None
    args = [p.spelling for p in c.get_arguments()]
    for kind, shape in SHAPES:
        m = shape.fullmatch(text)
        if m is None:
            continue
        body: list[str]
        if kind == "get":
            if m[1] not in args or returns == "None":
                return None
            wrap = narrowing(result)
            value = f"{m[1]}.{path_py(m[2])}"
            body = [f"return {f'{wrap}({value})' if wrap else value}"]
        elif kind == "set":
            if m[1] not in args or m[3] != args[-1]:
                return None
            last = list(c.get_arguments())[-1].type
            if not plain(last):
                if last.get_canonical().get_declaration().spelling != "flag_set":
                    return None
                value = f"{m[3]}.copy()"
            else:
                wrap = narrowing(last)
                value = f"{wrap}({m[3]})" if wrap else m[3]
            body = [f"{m[1]}.{path_py(m[2])} = {value}"]
        elif kind in ("ps_get", "ps_get_empty"):
            if m[1] not in args or "g" not in args:
                return None
            if kind == "ps_get":
                default = DEFAULTS.get(m[4])
                if default is None:
                    return None
            else:
                default = '""' if returns == "str" else None
                if default is None:
                    return None
            wrap = narrowing(result)
            value = f"ps.{path_py(m[3])}"
            body = [
                f"ps = ps_of(g, {m[1]}, {m[2]!r})",
                f"return {f'{wrap}({value})' if wrap else value} if ps is not None else {default}",
            ]
        elif kind == "uid_get":
            if m[1] not in args or "g" not in args:
                return None
            body = [f"return {m[3]}_by_id(g, {m[1]}.{path_py(m[2])}) if {m[1]}.{path_py(m[2])} else None"]
        elif kind == "uid_set":
            if m[1] not in args or m[3] != args[-1]:
                return None
            body = [f"{m[1]}.{path_py(m[2])} = {m[3]}.id if {m[3]} is not None else 0"]
        else:  # ps_set
            if m[1] not in args or m[4] != args[-1] or "g" not in args:
                return None
            last = list(c.get_arguments())[-1].type
            if not plain(last):
                return None
            wrap = narrowing(last)
            value = f"{wrap}({m[4]})" if wrap else m[4]
            body = [f"ps = ps_of(g, {m[1]}, {m[2]!r})", "if ps is not None:", f"    ps.{path_py(m[3])} = {value}"]
        return Accessor(c.spelling, params, returns, body, text)
    return None


HEAD = '''"""The simple accessors of libs/dbat/src/entities/*_utils.cpp, generated by tools/gen_py_accessors.py:
don't edit.

Each has the C++'s name and does what its C++ body does: reads or writes a field, or a player-only field through
ps_of() (which logs, and gives the default, for an NPC). A value is narrowed to the C++'s parameter or return type.
The accessors with any other logic are ported by hand, in dbat.entities.character_utils and the rest.
"""

from __future__ import annotations

from dbat.flag_set import flag_set
%IMPORTS%
from dbat.util.cfloat import float32
from dbat.util.cint import int8, int16, uint8, uint16
from dbat.util.log import mud_log
from dbat.vnum import guild_vnum, mob_vnum, obj_vnum, raw_or_none, room_vnum, shop_vnum, trig_vnum, zone_vnum


def char_by_id(g: GameWorld, id_: int) -> char_data | None:
    """(dg_lookup.cpp) The character of that id, if there is one."""
    return g.characters.find(id_)


def obj_by_id(g: GameWorld, id_: int) -> obj_data | None:
    """(dg_lookup.cpp) The object of that id, if there is one."""
    return g.objects.find(id_)


def ps_of(g: GameWorld, ch: char_data, field: str) -> player_special_data | None:
    """A PC's player_specials; for an NPC, logs which field was wanted and gives None. (The C++ logs a backtrace
    too.)"""
    if ch.player_specials is not None:
        return ch.player_specials
    mud_log("SYSERR: player-only field '{}' used on NPC {} (#{:d})", field, ch.short_descr, raw_or_none(ch.nr))
    return None
'''


def write(made: list[Accessor]) -> None:
    import dbat.consts
    import dbat.structs

    words: set[str] = set()
    for a in made:
        for _, t in a.params:
            words |= set(re.findall(r"\w+", t))
        words |= set(re.findall(r"\w+", a.returns))
    struct_names = sorted(words & set(dbat.structs.__all__) | {"GameWorld", "char_data", "obj_data", "player_special_data"})
    enum_names = sorted(n for n in words if isinstance(getattr(dbat.consts, n, None), type))
    imports = [f"from dbat.structs import {', '.join(struct_names)}"]
    if "id_list" in words:
        imports.append("from dbat.registry import id_list")
    if enum_names:
        imports.insert(0, f"from dbat.consts import {', '.join(enum_names)}")
    lines = [HEAD.replace("%IMPORTS%", "\n".join(imports))]
    for a in made:
        params = ", ".join(f"{n}: {t}" for n, t in a.params)
        lines += ["", "", f"def {a.name}({params}) -> {a.returns}:", *(f"    {b}" for b in a.body)]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

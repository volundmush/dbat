#!/usr/bin/env python3
"""gen_py_structs.py: writes py/src/dbat/structs.py, the Python port's data structs (PORT_HISTORY.md §9.1, P2b), from
the C++ headers.

Every struct at global scope in libs/dbat/include/dbat becomes a dataclass with the same name, the same fields in
the same order and the same defaults. The fields and their types come from libclang (the `clang` dev dependency,
on the system's libclang). The defaults come from the compiler: this writes libs/dbat/tests/py_structs_dump.cpp,
which default-constructs each struct (`new T()`, as the game makes them) and prints every field as JSON, builds it
(target dbat_py_structs), runs it and writes the module.

The types, C++ to Python:
  integers, bool, float, double     int, bool, float; a store into an 8- or 16-bit integer or a float wraps or
                                    rounds as C's does (the class's __setattr__: int8, uint8, int16, uint16,
                                    float32)
  char                              Char
  std::string, std::string_view     str
  an enum class                     its dbat.consts enum (or a nested one, for an enum inside a struct)
  vnum<Tag>                         room_vnum and the rest
  std::optional<T>, owned<T>, T *   T | None
  flag_set<E>                       flag_set[E]
  std::array, vector, list, deque   list
  std::map                          dict
  id_list, id_table, vnum_table     dbat.registry's
  another struct                    that dataclass, made with its own defaults (and any the C++ changes)
  a namespace's type with a port     its port (PORTED: dg::program)
  a pointer to an array from new[]   a list (ARRAYS: the socials, the assemblies and their components)
  anything else                     object | None, always None: it belongs to code not ported yet (the DG
                                    engine's internals, sockets, std::variant and std::function fields)

A field or enum member named as a Python keyword gets a "_" after it (account.pass_), as in dbat.consts.

The C++ is frozen, so this only needs running again if it changes; once the port is done it's retired.
"""

from __future__ import annotations

import json
import keyword
import pathlib
import re
import subprocess
import sys
from dataclasses import dataclass, field

import clang.cindex as ci

ROOT = pathlib.Path(__file__).resolve().parent.parent
INCLUDE = ROOT / "libs/dbat/include"
DUMPER = ROOT / "libs/dbat/tests/py_structs_dump.cpp"
OUT = ROOT / "py/src/dbat/structs.py"
BUILD = ROOT / "build"
LIBCLANG = "/usr/lib/llvm-21/lib/libclang-21.so.1"

sys.path.insert(0, str(ROOT / "py/src"))
import dbat.consts  # noqa: E402 - for which enums it has

TK = ci.TypeKind
INTEGERS = {
    TK.SCHAR, TK.UCHAR, TK.SHORT, TK.USHORT, TK.INT, TK.UINT, TK.LONG, TK.ULONG, TK.LONGLONG, TK.ULONGLONG,
    TK.INT128, TK.UINT128, TK.CHAR16, TK.CHAR32, TK.WCHAR,
}  # fmt: skip
FLOATS = {TK.FLOAT, TK.DOUBLE, TK.LONGDOUBLE}
FAMILIES = {f"{f}_tag": f"{f}_vnum" for f in ("room", "obj", "mob", "zone", "shop", "trig", "guild")}
LISTS = {"array", "vector", "list", "deque"}
# the Mapper's own, and vnum_range (ported by hand in dbat/vnum.py): not structs here
# Types from the C++'s namespaces that have Python ports: their Python name, and its import
PORTED = {
    "dg::program": ("program", "from dbat.dg.program import program"),
    "dg::var_store": ("var_store", "from dbat.dg.vars import var_store"),
}

# Pointers that hold an array made with new[] (and its length in another field), which are lists here: by
# (struct, field), the Python type. They start empty, as the pointers start null.
ARRAYS = {
    ("GameWorld", "soc_mess_list"): "list[social_messg]",
    ("GameWorld", "g_pAssemblyTable"): "list[assembly_data]",
    ("assembly_data", "pComponents"): "list[component_data]",
    ("GameWorld", "complete_cmd_info"): "list[command_info]",
    ("GameWorld", "player_table"): "list[player_index_element]",
}

# The dumped kinds whose Python values can't be changed, so one may be shared (as a default, or repeated in a list)
IMMUTABLE = {"none", "opaque", "bool", "int", "char", "float", "str", "enum", "vnum"}
ENUM_ATTRS = {"name", "value"}  # Enum's own: a member of that name gets a "_" after it
MAPPED = {"vnum", "flag_set", "owned", "id_list", "id_table", "vnum_table", "vnum_range"}


def plain_data(c: ci.Cursor) -> bool:
    """Whether a record is plain data, as the dataclasses hold: every field public, not abstract, and made with no
    arguments (no constructors, or one whose every parameter has a default). A class with private state (id_list,
    bag_rows) is code to port by hand, with what uses it."""
    if c.is_abstract_record() or c.spelling in MAPPED:
        return False
    constructors: list[ci.Cursor] = []
    for child in c.get_children():
        if child.kind == ci.CursorKind.FIELD_DECL and child.access_specifier != ci.AccessSpecifier.PUBLIC:
            return False
        if child.kind == ci.CursorKind.CONSTRUCTOR and not (child.is_copy_constructor() or child.is_move_constructor()):
            constructors.append(child)

    def defaulted(parm: ci.Cursor) -> bool:
        return any(x.kind.is_expression() for x in parm.get_children())

    return not constructors or any(
        not ctor.is_deleted_method() and all(defaulted(p) for p in ctor.get_arguments()) for ctor in constructors
    )


@dataclass
class Field:
    name: str
    py: str | None  # the Python type, or None for an opaque one
    cxx: str  # the C++ type, for the comment
    narrow: str | None = None  # the function a store goes through (uint8, float32...), for a narrow type


@dataclass
class Struct:
    name: str
    header: str
    fields: list[Field] = field(default_factory=list[Field])
    enums: dict[str, list[tuple[str, int]]] = field(default_factory=dict[str, list[tuple[str, int]]])


def all_headers() -> list[pathlib.Path]:
    dbat = INCLUDE / "dbat"
    return sorted(dbat.glob("*.hpp")) + sorted((dbat / "consts").glob("*.hpp"))


# The narrow types, whose stores the dataclasses make wrap as C's do (the 32- and 64-bit ones are never seen to
# overflow: UBSan runs on the C++ with no recovery), by clang's kind
NARROWING = {
    TK.SCHAR: "int8",
    TK.UCHAR: "uint8",
    TK.SHORT: "int16",
    TK.USHORT: "uint16",
    TK.FLOAT: "float32",
}


def narrowing(t: ci.Type) -> str | None:
    t = t.get_canonical()
    if t.kind == TK.CHAR_S and t.spelling not in ("char", "const char", "volatile char"):
        return "int8"
    return NARROWING.get(t.kind)


def ours(c: ci.Cursor) -> bool:
    return c.location.file is not None and c.location.file.name.startswith(str(INCLUDE))


_ALIASES: set[str] = set()  # found by parse()'s first pass


def aliased_templates(tu: ci.TranslationUnit) -> dict[str, ci.Type]:
    """The aliases at global scope of one of the headers' struct templates (obj_index_data = basic_index<obj_vnum>),
    by name: each is a struct of its own here. Once the templates are instantiated (parse()'s second pass), their
    declarations are the instantiations, so they are known by the names the first pass found."""
    out: dict[str, ci.Type] = {}
    for c in tu.cursor.get_children():
        if c.kind == ci.CursorKind.TYPE_ALIAS_DECL and ours(c):
            t = c.underlying_typedef_type.get_canonical()
            if (
                t.kind == TK.RECORD
                and t.get_num_template_arguments() > 0
                and t.get_declaration().spelling not in MAPPED
                and (c.spelling in _ALIASES or ours(t.get_declaration()))
            ):
                out[c.spelling] = t
    return out


def parse() -> ci.TranslationUnit:
    """The headers, with the aliased templates instantiated so that their fields can be read."""
    ci.Config.set_library_file(LIBCLANG)
    source = "".join(f'#include "{h.relative_to(INCLUDE).as_posix()}"\n' for h in all_headers())
    index = ci.Index.create()
    args = ["-std=c++2c", "-x", "c++", f"-I{INCLUDE}"]
    tu = index.parse("all.cpp", args=args, unsaved_files=[("all.cpp", source)])
    first = aliased_templates(tu)
    _ALIASES.update(first)
    source += "".join(f"template struct {t.spelling};\n" for t in first.values())
    tu = index.parse("all.cpp", args=args, unsaved_files=[("all.cpp", source)])
    errors = [d for d in tu.diagnostics if d.severity >= ci.Diagnostic.Error]
    if errors:
        raise SystemExit("\n".join(str(e) for e in errors[:10]))
    return tu


def records(tu: ci.TranslationUnit) -> dict[str, ci.Cursor]:
    """The structs at global scope in the game's headers, by name (an aliased template by its alias's)."""
    out: dict[str, ci.Cursor] = {}
    for c in tu.cursor.get_children():
        if (
            c.kind in (ci.CursorKind.STRUCT_DECL, ci.CursorKind.CLASS_DECL)
            and c.is_definition()
            and c.location.file is not None
            and c.location.file.name.startswith(str(INCLUDE))
            and not c.type.get_num_template_arguments() > 0
            and plain_data(c)
        ):
            out[c.spelling] = c
    aliases = aliased_templates(tu)
    for c in tu.cursor.get_children():  # an alias by its own declaration, in the header that has it
        if c.kind == ci.CursorKind.TYPE_ALIAS_DECL and c.spelling in aliases:
            out[c.spelling] = c
    return out


class Mapper:
    def __init__(self, structs: dict[str, ci.Cursor], aliases: dict[str, str]) -> None:
        self.structs = structs
        self.aliases = aliases  # an aliased template's spelling (basic_index<vnum<obj_tag>>) -> its alias
        self.enums = {n for n in dir(dbat.consts) if isinstance(getattr(dbat.consts, n), type)}

    def py(self, t: ci.Type, owner: ci.Cursor) -> str | None:
        """t as a Python type, or None if it's opaque."""
        t = t.get_canonical()
        k = t.kind
        if k == TK.BOOL:
            return "bool"
        if k in (TK.CHAR_S, TK.CHAR_U) and t.spelling in ("char", "const char", "volatile char"):
            return "Char"
        if k in INTEGERS:
            return "int"
        if k in FLOATS:
            return "float"
        if k == TK.ENUM:
            decl = t.get_declaration()
            parent = decl.semantic_parent
            if parent.kind == ci.CursorKind.TRANSLATION_UNIT and decl.spelling in self.enums:
                return decl.spelling
            if parent == owner:
                return f"{owner.spelling}.{decl.spelling}"
            if parent.kind == ci.CursorKind.TRANSLATION_UNIT:
                return "int"  # a plain enum, which C++ treats as a number
            return None
        if k == TK.POINTER:
            pointee = t.get_pointee().get_canonical()
            if pointee.kind == TK.RECORD and pointee.spelling in self.aliases:
                return f"{self.aliases[pointee.spelling]} | None"
            if pointee.kind == TK.RECORD and pointee.get_declaration().spelling in self.structs:
                return f"{pointee.get_declaration().spelling} | None"
            return "object | None"
        if k != TK.RECORD:
            return None
        decl = t.get_declaration()
        name = decl.spelling
        args = [t.get_template_argument_type(i) for i in range(t.get_num_template_arguments())]
        parent = decl.semantic_parent
        in_std = parent.kind == ci.CursorKind.NAMESPACE and parent.spelling in ("std", "__cxx11", "__1")
        if in_std or (parent.kind == ci.CursorKind.NAMESPACE and parent.semantic_parent.spelling == "std"):
            if name in ("basic_string", "basic_string_view"):
                return "str"
            if name == "optional":
                inner = self.py(args[0], owner)
                return None if inner is None else f"{inner} | None"
            if name in LISTS:
                inner = self.py(args[0], owner)
                return None if inner is None else f"list[{inner}]"
            if name == "map":
                key, value = self.py(args[0], owner), self.py(args[1], owner)
                return None if key is None or value is None else f"dict[{key}, {value}]"
            if name == "shared_ptr":
                inner = self.ported(args[0])
                return None if inner is None else f"{inner} | None"
            if name == "unique_ptr":
                inner = self.py(args[0], owner)
                return None if inner is None else f"{inner} | None"
            return None
        if parent.kind != ci.CursorKind.TRANSLATION_UNIT:
            return self.ported(t)
        if name == "vnum":
            return FAMILIES[args[0].get_declaration().spelling]
        if name == "flag_set":
            return f"flag_set[{args[0].get_declaration().spelling}]"
        if name == "owned":
            inner = self.py(args[0], owner)
            return None if inner is None else f"{inner} | None"
        if name == "id_list":
            return "id_list"
        if name == "id_table":
            inner = self.py(args[0], owner)
            return None if inner is None else f"id_table[{inner}]"
        if name == "vnum_table":
            item, key = self.py(args[0], owner), self.py(args[1], owner)
            return None if item is None or key is None else f"vnum_table[{key}, {item}]"
        if t.spelling in self.aliases:
            return self.aliases[t.spelling]
        if name in self.structs:
            return name
        return None


    def ported(self, t: ci.Type) -> str | None:
        """A type from a namespace that has a Python port (PORTED), or None."""
        decl = t.get_canonical().get_declaration()
        parts: list[str] = []
        c = decl
        while c is not None and c.kind != ci.CursorKind.TRANSLATION_UNIT:
            parts.append(c.spelling)
            c = c.semantic_parent
        found = PORTED.get("::".join(reversed(parts)))
        return found[0] if found else None


def scan() -> dict[str, Struct]:
    tu = parse()
    recs = records(tu)
    templates = aliased_templates(tu)
    mapper = Mapper(recs, {t.spelling: alias for alias, t in templates.items()})
    out: dict[str, Struct] = {}
    for name, cur in recs.items():
        s = Struct(name, pathlib.Path(cur.location.file.name).relative_to(INCLUDE).as_posix())
        if name in templates:  # the instantiation's fields, with the template's parameters filled in
            for f in templates[name].get_fields():
                s.fields.append(Field(f.spelling, mapper.py(f.type, cur), f.type.spelling, narrowing(f.type)))
        else:
            for child in cur.get_children():
                if child.kind == ci.CursorKind.FIELD_DECL:
                    s.fields.append(
                        Field(child.spelling, mapper.py(child.type, cur), child.type.spelling, narrowing(child.type))
                    )
                elif child.kind == ci.CursorKind.ENUM_DECL and child.is_definition():
                    s.enums[child.spelling] = [(e.spelling, e.enum_value) for e in child.get_children()]
        out[name] = s
    return out


DUMP_HEAD = r"""/* Written by tools/gen_py_structs.py: don't edit. Default-constructs each struct the Python port's
   dbat.structs holds and prints its fields, as JSON Lines on stdout, for that script to turn into the
   dataclasses' defaults. */
#include <array>
#include <cstdio>
#include <cstdlib>
#include <deque>
#include <format>
#include <list>
#include <map>
#include <memory>
#include <optional>
#include <string>
#include <string_view>
#include <type_traits>
#include <utility>
#include <vector>

%INCLUDES%

namespace {

std::string js(std::string_view s)
{
  std::string out = "\"";
  for (char ch : s) {
    const auto c = static_cast<unsigned char>(ch);
    if (c == '"')
      out += "\\\"";
    else if (c == '\\')
      out += "\\\\";
    else if (c < 0x20 || c >= 0x7f)
      out += std::format("\\u{:04x}", c);
    else
      out += static_cast<char>(c);
  }
  return out + "\"";
}

[[noreturn]] void refuse(const char *what)
{
  std::fprintf(stderr, "dbat_py_structs: a default %s isn't empty\n", what);
  std::exit(1);
}

template <class T> struct is_vnum : std::false_type {};
template <class Tag> struct is_vnum<vnum<Tag>> : std::true_type {};
template <class T> struct is_flags : std::false_type {};
template <class E> struct is_flags<flag_set<E>> : std::true_type {};
template <class T> struct is_owned : std::false_type {};
template <class T> struct is_owned<owned<T>> : std::true_type {};
template <class T> struct is_smart : std::false_type {};
template <class T> struct is_smart<std::unique_ptr<T>> : std::true_type {};
template <class T> struct is_smart<std::shared_ptr<T>> : std::true_type {};
template <class T> struct is_array : std::false_type {};
template <class T, std::size_t N> struct is_array<std::array<T, N>> : std::true_type {};
template <class T> struct is_optional : std::false_type {};
template <class T> struct is_optional<std::optional<T>> : std::true_type {};
template <class T> struct is_table : std::false_type {};
template <class T> struct is_table<id_table<T>> : std::true_type {};
template <class T, class V> struct is_table<vnum_table<T, V>> : std::true_type {};

%DECLS%

template <class T> std::string dump(const T &x)
{
  if constexpr (std::is_same_v<T, bool>)
    return std::format(R"({{"t":"bool","v":{}}})", x);
  else if constexpr (std::is_same_v<T, char>)
    return std::format(R"({{"t":"char","v":{}}})", static_cast<int>(static_cast<unsigned char>(x)));
  else if constexpr (std::is_integral_v<T>)
    return std::format(R"({{"t":"int","v":{}}})", x);
  else if constexpr (std::is_floating_point_v<T>)
    return std::format(R"({{"t":"float","v":"{}"}})", static_cast<double>(x));
  else if constexpr (std::is_enum_v<T>)
    return std::format(R"({{"t":"enum","v":{}}})", static_cast<long long>(std::to_underlying(x)));
  else if constexpr (std::is_pointer_v<T> || std::is_member_pointer_v<T>) {
    if (x)
      refuse("pointer");
    return R"({"t":"none"})";
  } else if constexpr (std::is_same_v<T, std::string> || std::is_same_v<T, std::string_view>)
    return std::format(R"({{"t":"str","v":{}}})", js(x));
  else if constexpr (is_vnum<T>::value)
    return std::format(R"({{"t":"vnum","v":{}}})", x.value);
  else if constexpr (is_flags<T>::value) {
    auto w = x.words();
    return std::format(R"({{"t":"flags","v":[{},{},{},{}]}})", w[0], w[1], w[2], w[3]);
  } else if constexpr (is_owned<T>::value || is_smart<T>::value) {
    if (x)
      refuse("owned pointer");
    return R"({"t":"none"})";
  } else if constexpr (is_optional<T>::value)
    return x ? dump(*x) : std::string(R"({"t":"none"})");
  else if constexpr (std::is_same_v<T, id_list> || is_table<T>::value) {
    if (!x.empty())
      refuse("table");
    return R"({"t":"empty"})";
  } else if constexpr (requires { dump_struct(x); })
    return dump_struct(x);
  else if constexpr (is_array<T>::value) {
    std::string out = R"({"t":"list","v":[)";
    std::size_t i   = 0;
    for (const auto &e : x)
      out += (i++ ? "," : "") + dump(e);
    return out + "]}";
  } else if constexpr (requires { x.empty(); x.begin(); }) { /* vector, list, deque, map */
    if (!x.empty())
      refuse("container");
    return R"({"t":"empty"})";
  } else
    static_assert(sizeof(T) == 0, "a field gen_py_structs.py can't dump");
}

%DEFS%

} // namespace

int main()
{
%MAIN%
  return 0;
}
"""


def write_dumper(structs: dict[str, Struct]) -> None:
    decls = [f"std::string dump_struct(const {s.name} &x);" for s in structs.values()]
    defs: list[str] = []
    for s in structs.values():
        parts = []
        for f in s.fields:
            value = f"dump(x.{f.name})" if f.py is not None else 'std::string(R"({"t":"opaque"})")'
            parts.append(f'  out += std::string(out.size() > 1 ? "," : "") + "\\"{f.name}\\":" + {value};')
        defs.append(
            f'std::string dump_struct(const {s.name} &x)\n{{\n  (void)x;\n  std::string out = "{{";\n'
            + "\n".join(parts)
            + f'\n  return R"({{"t":"struct","s":"{s.name}","v":)" + out + "}}}}";\n}}\n'
        )
    main = [
        f'  std::printf("%s\\n", (dump(*new {s.name}()).substr(0, dump(*new {s.name}()).size() - 1) + ",\\"size\\":" + '
        f"std::to_string(sizeof({s.name})) + \"}}\").c_str());"
        for s in structs.values()
    ]
    includes = "\n".join(f'#include "{h.relative_to(INCLUDE).as_posix()}"' for h in all_headers())
    text = (
        DUMP_HEAD.replace("%INCLUDES%", includes)
        .replace("%DECLS%", "\n".join(decls))
        .replace("%DEFS%", "\n".join(defs))
        .replace("%MAIN%", "\n".join(main))
    )
    DUMPER.write_text(text, encoding="utf-8")


def run_dumper() -> dict[str, dict[str, object]]:
    subprocess.run(["cmake", "-S", str(ROOT), "-B", str(BUILD)], check=True, stdout=subprocess.DEVNULL)
    subprocess.run(
        ["cmake", "--build", str(BUILD), "--target", "dbat_py_structs", "-j", "8"],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    out = subprocess.run([str(BUILD / "bin/dbat_py_structs")], check=True, capture_output=True, text=True)
    dumped: dict[str, dict[str, object]] = {}
    for line in out.stdout.splitlines():
        d = json.loads(line)
        dumped[d["s"]] = d
    return dumped


def py_name(name: str) -> str:
    """A field's name in Python: a keyword gets a "_" after it, as dbat.consts does (pass_)."""
    return name + "_" if keyword.iskeyword(name) else name


def text(s: str) -> str:
    return s.encode("latin-1").decode("utf-8", "surrogateescape")


class Writer:
    def __init__(self, structs: dict[str, Struct], dumped: dict[str, dict[str, object]]) -> None:
        self.structs = structs
        self.dumped = dumped

    def value(self, py: str, v: dict[str, object], owner: str = "") -> str:
        """Python source for a dumped value of Python type py, in the body of class owner."""
        t = v["t"]
        if t in ("none", "opaque"):
            return "None"
        if t == "bool":
            return "True" if v["v"] else "False"
        if t == "int":
            return str(v["v"])
        if t == "char":
            return f"Char({v['v']})"
        if t == "float":
            return repr(float(str(v["v"])))
        if t == "str":
            return repr(text(str(v["v"])))
        base = py.removesuffix(" | None")
        if t == "enum":
            if base.startswith(f"{owner}."):  # a nested enum, named bare inside its own class
                base = base.removeprefix(f"{owner}.")
            return f"{base}({v['v']})"
        if t == "vnum":
            return f"{base}({v['v']})"
        if t == "flags":
            family = base.removeprefix("flag_set[").removesuffix("]")
            words = v["v"]
            assert isinstance(words, list)
            if not any(words):  # pyright: ignore[reportUnknownArgumentType]
                return f"flag_set({family})"
            return f"flag_set.from_words({family}, {words})"
        if t == "empty":
            if base.startswith("list["):
                return "[]"
            if base.startswith("dict["):
                return "{}"
            if base == "id_list":
                return "id_list()"
            if base.startswith("id_table["):
                return f"{base}()"
            if base in {py for py, _ in PORTED.values()}:  # a ported type, made empty
                return f"{base}()"
            if base.startswith("vnum_table["):
                item = base.removeprefix("vnum_table[").removesuffix("]").split(", ", 1)[1]
                return f"{base}({item})"
            raise AssertionError(base)
        if t == "list":
            inner = base.removeprefix("list[").removesuffix("]")
            elements: list[dict[str, object]] = v["v"]  # type: ignore[assignment]
            items = [self.value(inner, e, owner) for e in elements]
            if items and all(i == items[0] for i in items):
                if elements[0]["t"] in IMMUTABLE:  # safe to share: [0] * 16
                    return f"[{items[0]}] * {len(items)}"
                return f"[{items[0]} for _ in range({len(items)})]"  # each its own: a struct, a list, a flag_set
            return "[" + ", ".join(items) + "]"
        if t == "struct":
            name = str(v["s"])
            overrides = self.overrides(name, v)
            return f"{name}({', '.join(f'{k}={x}' for k, x in overrides)})"
        raise AssertionError(t)

    def overrides(self, name: str, v: dict[str, object]) -> list[tuple[str, str]]:
        """The fields of a struct value that differ from the struct's own defaults."""
        own = self.dumped[name]["v"]
        got = v["v"]
        assert isinstance(own, dict) and isinstance(got, dict)
        s = self.structs[name]
        return [
            (f.name, self.value(f.py, got[f.name]))  # pyright: ignore[reportUnknownArgumentType]
            for f in s.fields
            if f.py is not None and got[f.name] != own[f.name]
        ]

    def default(self, f: Field, v: dict[str, object], owner: str) -> str:
        """The dataclass field's default: a value, or a factory for anything mutable."""
        if (owner, f.name) in ARRAYS:
            assert v["t"] == "none", f"{owner}.{f.name} doesn't start null"
            return "field(default_factory=lambda: [])"
        if f.py is None:
            return "None"
        source = self.value(f.py, v, owner)
        immutable = v["t"] in IMMUTABLE
        return source if immutable else f"field(default_factory=lambda: {source})"

    def enums_used(self) -> set[str]:
        """The dbat.consts enums the fields' types name."""
        names = {n for n in dir(dbat.consts) if isinstance(getattr(dbat.consts, n), type)}
        used: set[str] = set()
        for s in self.structs.values():
            for f in s.fields:
                used |= set(re.findall(r"\w+", f.py or "")) & names
        return used

    def module(self) -> str:
        lines = [
            '"""The game\'s data structs, generated from the C++ headers by tools/gen_py_structs.py:',
            "don't edit.",
            "",
            "Each is the C++ struct of the same name, its fields in the same order with the same defaults.",
            "A field of a type not ported yet (the DG engine's internals, sockets and the like) is",
            "`object | None`, always None. Unlike the C++'s, these are references: copying one, as a mob is",
            "copied from its prototype, needs code that copies it as the C++ does (PORT_HISTORY.md §0, \"Value",
            'semantics")."""',
            "",
            "from __future__ import annotations",
            "",
            "from collections.abc import Callable",
            "from dataclasses import dataclass, field",
            "from typing import TYPE_CHECKING, Any, ClassVar",
            "",
            "from dbat.c_enum import c_enum",
            "from dbat.consts import " + ", ".join(sorted(self.enums_used())),
            "from dbat.flag_set import flag_set",
            *sorted({imp for _, imp in PORTED.values()}),
            "from dbat.registry import id_list, id_table, vnum_table",
            "from dbat.util.cfloat import float32",
            "from dbat.util.cint import int8, int16, uint8, uint16",
            "from dbat.util.formatting import Char",
            "from dbat.vnum import guild_vnum, mob_vnum, obj_vnum, room_vnum, shop_vnum, trig_vnum, zone_vnum",
            "",
            "__all__ = [" + ", ".join(f'"{n}"' for n in sorted([*self.structs, "SIZEOF"])) + "]",
            "",
            "# Each struct's sizeof() in the C++ (64-bit Linux), for the boot's logs of how much memory records take",
            "SIZEOF: dict[str, int] = {" + ", ".join(f'"{n}": {self.dumped[n]["size"]}' for n in self.structs) + "}",
            "",
        ]
        for s in self.structs.values():
            dumped = self.dumped[s.name]["v"]
            assert isinstance(dumped, dict)
            lines += ["", "", "@dataclass(slots=True, eq=False)", f"class {s.name}:", f'    """{s.header}"""', ""]
            for enum, members in s.enums.items():
                lines.append(f"    class {enum}(c_enum):")
                lines += [
                    f"        {m + '_' if keyword.iskeyword(m) or m in ENUM_ATTRS else m} = {v}" for m, v in members
                ]
                lines.append("")
            narrow = [f for f in s.fields if f.narrow and f.py in ("int", "float")]
            if narrow:
                lines.append(
                    "    _narrow: ClassVar[dict[str, Callable[[Any], Any]]] = {"
                    + ", ".join(f'"{py_name(f.name)}": {f.narrow}' for f in narrow)
                    + "}"
                )
                lines.append("")
            for f in s.fields:
                py = ARRAYS.get((s.name, f.name)) or f.py or "object | None"
                note = "" if f.py else f"  # {f.cxx}"
                if f.narrow and f.py in ("int", "float"):
                    note = f"  # {f.cxx}: a store {'rounds' if f.narrow == 'float32' else 'wraps'}, as C's does"
                name = py_name(f.name)
                lines.append(f"    {name}: {py} = {self.default(f, dumped[f.name], s.name)}{note}")  # pyright: ignore[reportUnknownArgumentType]
            if not s.fields:
                lines.append("    pass")
            if narrow:
                lines += [
                    "",
                    "    if not TYPE_CHECKING:  # so that the checker still checks the names of the fields assigned",
                    "",
                    "        def __setattr__(self, name: str, value: Any) -> None:",
                    "            wrap = self._narrow.get(name)",
                    "            object.__setattr__(self, name, value if wrap is None else wrap(value))",
                ]
        return "\n".join(lines) + "\n"


def main() -> None:
    structs = scan()
    write_dumper(structs)
    dumped = run_dumper()
    OUT.write_text(Writer(structs, dumped).module(), encoding="utf-8")
    ruff = ["uv", "run", "ruff"]
    for step in (["format", "-q"], ["check", "--fix", "-q"], ["format", "-q"]):
        subprocess.run([*ruff, *step, str(OUT)], cwd=ROOT / "py", check=True)
    opaque = sum(1 for s in structs.values() for f in s.fields if f.py is None)
    total = sum(len(s.fields) for s in structs.values())
    print(f"py/src/dbat/structs.py: {len(structs)} structs, {total} fields ({opaque} opaque)")


if __name__ == "__main__":
    main()

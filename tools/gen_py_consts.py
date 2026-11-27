#!/usr/bin/env python3
"""gen_py_consts.py: writes py/src/dbat/consts/, the Python port's constant tables (PYTHON_PORT.md §0, "Constant
tables"), from the C++ headers.

The names are found here, with the patterns tools/gen_scene_constants.py uses: each integer, bool, string or vnum
`constexpr`, `#define`d number and `#define`d string (literals and string macros joined), plain enum member (outside consts/, only those at the start of a line), each `enum class` at the
start of a line and its members, each flag family's names (flag_traits), and each `extern const` table of a plain
type (name tables, ints, bools, strings, vnums, and arrays of them). The values come from the compiler: this writes
libs/dbat/tests/py_consts_dump.cpp, which prints every one as JSON, builds it (target dbat_py_consts), runs it and
writes the modules:

  consts/<name>.hpp       -> dbat/consts/<name>.py
  dbat/<name>.hpp         -> dbat/consts/other/<name>.py (a "." or "-" in the name becomes "_")
  everything              -> dbat/consts/__init__.py re-exports it all

The C++ names are kept, so ported code reads as the C++ does, except that a Python keyword gets a "_" after it
(mob_trig.global_). Tables of structs (cmd_info, attack_hit_text, the
transformations' bonuses, pclean_criteria) aren't here: they come with the code that has their types. The C++ is
frozen, so this only needs running again if it changes; once the port is done it's retired.
"""

from __future__ import annotations

import json
import keyword
import pathlib
import re
import subprocess
import sys
from dataclasses import dataclass, field

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from gen_scene_constants import CONSTEXPR, DEFINE, ENUM, strip_comments

ROOT = pathlib.Path(__file__).resolve().parent.parent
INCLUDE = ROOT / "libs/dbat/include"
CONSTS = INCLUDE / "dbat/consts"
OTHERS = INCLUDE / "dbat"
DUMPER = ROOT / "libs/dbat/tests/py_consts_dump.cpp"
OUT = ROOT / "py/src/dbat/consts"
BUILD = ROOT / "build"

# The constexpr types taken (gen_scene_constants.py's INTEGRAL, and size_t, string_view and vnums)
TAKEN = re.compile(
    r"^(?:std::)?(?:int|long|unsigned|short|int\d+_t|uint\d+_t|size_t|bitvector_t|long long|char|bool|"
    r"std::string_view|\w*vnum\w*|std::optional<\w+_vnum>)$"
)
EXTERN = re.compile(r"^extern\s+const\s+(.+?)\s+([A-Za-z_]\w*(?:\s*,\s*[A-Za-z_]\w*)*)\s*;", re.M)
# The extern types taken: those the dumper knows how to print
EXTERN_TYPES = re.compile(
    r"^(?:name_table|int|bool|uint16_t|std::string_view|\w+_vnum|std::optional<\w+_vnum>|"
    r"std::array<(?:std::string_view|int|std::array<int,\s*\w+>),\s*[\w +]+>|std::span<const int>)$"
)
# a string: literals and the names of other string macros, joined ("world/" "zon" SLASH), with one literal at least
DEFINE_STRING = re.compile(r'^#define\s+([A-Z][A-Z0-9_]*)[ \t]+((?:[A-Z][A-Z0-9_]*|"(?:[^"\\\n]|\\.)*")(?:[ \t]+|$))+', re.M)
PLAIN_ENUM = re.compile(r"^enum\s+(\w+)\s*(?::\s*[\w:]+)?\s*\{(.*?)\};", re.M | re.S)  # unscoped: its members are names
TRAITS = re.compile(r"struct\s+flag_traits<(\w+)>\s*\{[^}]*?names\s*=\s*(\w+)\s*;", re.S)


@dataclass
class Header:
    path: pathlib.Path
    items: list[tuple[int, str, str]] = field(default_factory=list[tuple[int, str, str]])  # (position, kind, name)
    enums: dict[str, list[str]] = field(default_factory=dict[str, list[str]])
    traits: dict[str, str] = field(default_factory=dict[str, str])  # enum -> its names table

    @property
    def include(self) -> str:
        return self.path.relative_to(INCLUDE).as_posix()

    @property
    def module(self) -> str:
        stem = re.sub(r"\W", "_", self.path.stem)
        return stem if self.path.parent == CONSTS else f"other.{stem}"


def members_of(body: str) -> list[str]:
    """An enum's members, in order: each comma-separated entry's name (gen_scene_constants.py's MEMBER pattern finds
    only one per line)."""
    return [m.group(1) for part in body.split(",") if (m := re.match(r"\s*([A-Za-z_]\w*)", part))]


def scan() -> list[Header]:
    headers: list[Header] = []
    seen: set[str] = set()
    for path in sorted(CONSTS.glob("*.hpp")) + sorted(OTHERS.glob("*.hpp")):
        h = Header(path)
        text = strip_comments(path.read_text(encoding="utf-8"))
        in_consts = path.parent == CONSTS

        def add(pos: int, kind: str, name: str) -> None:
            if name not in seen:
                seen.add(name)
                h.items.append((pos, kind, name))  # noqa: B023 - used at once

        for m in CONSTEXPR.finditer(text):
            if not in_consts and m.group(0)[0].isspace():
                continue
            if TAKEN.match(m.group(1).strip()):
                add(m.start(), "value", m.group(2))
        for m in DEFINE.finditer(text):
            add(m.start(), "value", m.group(1))
        for m in DEFINE_STRING.finditer(text):
            if '"' in m.group(0):
                add(m.start(), "value", m.group(1))
        for m in PLAIN_ENUM.finditer(text):
            for member in members_of(m.group(2)):
                add(m.start(), "value", member)
        for m in EXTERN.finditer(text):
            if EXTERN_TYPES.match(re.sub(r"\s+", " ", m.group(1)).replace("< ", "<")):
                for name in re.split(r"\s*,\s*", m.group(2)):
                    add(m.start(), "value", name)
        for m in ENUM.finditer(text):
            line_start = text.rfind("\n", 0, m.start()) + 1
            if m.start() != line_start:
                continue  # inside a class
            h.enums[m.group(1)] = members_of(m.group(2))
            h.items.append((m.start(), "enum", m.group(1)))
        for m in TRAITS.finditer(text):
            h.traits[m.group(1)] = m.group(2)
        h.items.sort()
        if h.items:
            headers.append(h)
    return headers


DUMP_HEAD = r"""/* Written by tools/gen_py_consts.py: don't edit. Prints every constant the Python port's dbat.consts
   holds, as JSON Lines on stdout, for that script to turn into Python. */
#include <array>
#include <cstdio>
#include <format>
#include <optional>
#include <span>
#include <string>
#include <string_view>
#include <type_traits>
#include <utility>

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

template <class Tag> constexpr std::string_view family = "";
template <> constexpr std::string_view family<room_tag> = "room_vnum";
template <> constexpr std::string_view family<obj_tag> = "obj_vnum";
template <> constexpr std::string_view family<mob_tag> = "mob_vnum";
template <> constexpr std::string_view family<zone_tag> = "zone_vnum";
template <> constexpr std::string_view family<shop_tag> = "shop_vnum";
template <> constexpr std::string_view family<trig_tag> = "trig_vnum";
template <> constexpr std::string_view family<guild_tag> = "guild_vnum";

template <class T> struct vnum_tag {};
template <class Tag> struct vnum_tag<vnum<Tag>> {
  using type = Tag;
};

/* A value as {"t": its kind, "v": the value}, the kinds Python is written for */
template <class T> std::string dump(const T &x)
{
  if constexpr (std::is_same_v<T, bool>)
    return std::format(R"({{"t":"bool","v":{}}})", x);
  else if constexpr (std::is_same_v<T, char>)
    return std::format(R"({{"t":"char","v":{}}})", static_cast<int>(x));
  else if constexpr (std::is_integral_v<T>)
    return std::format(R"({{"t":"int","v":{}}})", x);
  else if constexpr (std::is_enum_v<T>) /* a plain enum's member */
    return std::format(R"({{"t":"int","v":{}}})", static_cast<long long>(x));
  else if constexpr (std::is_floating_point_v<T>)
    return std::format(R"({{"t":"float","v":{}}})", x);
  else if constexpr (std::is_convertible_v<T, std::string_view> && !std::is_same_v<T, name_table>)
    return std::format(R"({{"t":"str","v":{}}})", js(std::string_view(x)));
  else if constexpr (std::is_same_v<T, name_table>) {
    std::string out = R"({"t":"names","v":[)";
    for (std::size_t i = 0; i < x.size(); i++)
      out += (i ? "," : "") + js(x[i]);
    return out + "]}";
  } else if constexpr (requires { typename vnum_tag<T>::type; })
    return std::format(R"({{"t":"vnum","f":"{}","v":{}}})", family<typename vnum_tag<T>::type>, x.value);
  else if constexpr (requires { x.has_value(); *x; }) /* optional */
    return x ? dump(*x) : std::string(R"({"t":"none"})");
  else {
    std::string out = R"({"t":"list","v":[)";
    std::size_t i = 0;
    for (const auto &e : x)
      out += (i++ ? "," : "") + dump(e);
    return out + "]}";
  }
}

void value(const char *header, const char *name, const std::string &v)
{
  std::printf("{\"h\":\"%s\",\"n\":\"%s\",\"v\":%s}\n", header, name, v.c_str());
}

template <class E> void member(const char *header, const char *e, const char *m, E v)
{
  std::printf("{\"h\":\"%s\",\"e\":\"%s\",\"n\":\"%s\",\"v\":%lld}\n", header, e, m,
              static_cast<long long>(std::to_underlying(v)));
}

} // namespace

int main()
{
"""


def write_dumper(headers: list[Header]) -> None:
    lines: list[str] = []
    for h in headers:
        for _, kind, name in h.items:
            if kind == "value":
                lines.append(f'  value("{h.include}", "{name}", dump({name}));')
            else:
                lines += [f'  member("{h.include}", "{name}", "{m}", {name}::{m});' for m in h.enums[name]]
    includes = "\n".join(f'#include "{h.include}"' for h in headers)
    DUMPER.write_text(DUMP_HEAD.replace("%INCLUDES%", includes) + "\n".join(lines) + "\n  return 0;\n}\n", "utf-8")


def run_dumper() -> list[dict[str, object]]:
    subprocess.run(["cmake", "-S", str(ROOT), "-B", str(BUILD)], check=True, stdout=subprocess.DEVNULL)
    subprocess.run(
        ["cmake", "--build", str(BUILD), "--target", "dbat_py_consts", "-j", "8"], check=True, stdout=subprocess.DEVNULL
    )
    out = subprocess.run([str(BUILD / "bin/dbat_py_consts")], check=True, capture_output=True, text=True)
    return [json.loads(line) for line in out.stdout.splitlines()]


def py_name(name: str) -> str:
    """A C++ name as Python can have it: a Python keyword gets a "_" after it, as the C++ did for its own
    (private_)."""
    return name + "_" if keyword.iskeyword(name) else name


def text(s: str) -> str:
    """A dumped string (each byte as the code point of its number) as the str the port holds."""
    return s.encode("latin-1").decode("utf-8", "surrogateescape")


def string(s: str) -> str:
    """s as a Python literal: a long one in pieces, each ending a line, joined in parentheses."""
    if len(s) <= 100:
        return repr(s)
    pieces = [p for p in re.split(r"(?<=\n)", s) if p]
    return "(\n" + "".join(f"    {p!r}\n" for p in pieces) + ")"


def py(v: dict[str, object], imports: set[str]) -> str:
    """A dumped value as Python source."""
    t = v["t"]
    if t == "bool":
        return "True" if v["v"] else "False"
    if t in ("int", "char"):
        return str(v["v"])
    if t == "float":
        return repr(float(v["v"]))  # type: ignore[arg-type]
    if t == "str":
        return string(text(v["v"]))  # type: ignore[arg-type]
    if t == "none":
        return "None"
    if t == "vnum":
        imports.add(f"from dbat.vnum import {v['f']}")
        return f"{v['f']}({v['v']})"
    items = v["v"]
    assert isinstance(items, list)
    if t == "names":
        imports.add("from dbat.name_table import name_table")
        body = "".join(f"\n        {text(s)!r}," for s in items)  # pyright: ignore[reportUnknownArgumentType]
        return f"name_table(\n    ({body}\n    )\n)"
    parts = [py(e, imports) for e in items]  # pyright: ignore[reportUnknownArgumentType]
    one = "(" + ", ".join(parts) + ("," if len(parts) == 1 else "") + ")"
    if len(one) <= 100:
        return one
    return "(\n" + "".join(f"    {p},\n" for p in parts) + ")"


def write_modules(headers: list[Header], dumped: list[dict[str, object]]) -> None:
    values: dict[tuple[str, str], dict[str, object]] = {}
    members: dict[tuple[str, str], list[tuple[str, int]]] = {}
    for d in dumped:
        if "e" in d:
            members.setdefault((str(d["h"]), str(d["e"])), []).append((str(d["n"]), int(d["v"])))  # type: ignore[arg-type]
        else:
            values[(str(d["h"]), str(d["n"]))] = d["v"]  # type: ignore[assignment]

    (OUT / "other").mkdir(parents=True, exist_ok=True)
    for old in list(OUT.glob("*.py")) + list((OUT / "other").glob("*.py")):
        old.unlink()
    exported: dict[str, str] = {}  # name -> module
    families = {e for h in headers for e in h.traits}
    for h in headers:
        imports: set[str] = set()
        body: list[str] = []
        names: list[str] = []
        for _, kind, name in h.items:
            if kind == "value":
                imports.add("from typing import Final")
                body.append(f"{name}: Final = {py(values[(h.include, name)], imports)}")
            else:
                base = "flag_family" if name in families else "c_enum"
                imports.add(
                    "from dbat.flag_set import flag_family" if base == "flag_family" else "from dbat.c_enum import c_enum"
                )
                body.append(f"\n\nclass {name}({base}):")
                body += [f"    {py_name(m)} = {v}" for m, v in members[(h.include, name)]]
                body.append("\n")
            names.append(name)
        for enum, table in h.traits.items():
            imports.add("from dbat.flag_set import flag_traits")
            body.append(f"flag_traits({enum}, {table})")
        for n in names:
            if n in exported:
                raise SystemExit(f"{n} is in both {exported[n]} and {h.module}")
            exported[n] = h.module
        own = {i for i in imports if not i.startswith("from typing")}
        source = [
            f'"""Generated from {h.include} by tools/gen_py_consts.py: don\'t edit."""',
            "",
            "from __future__ import annotations",
            "",
            *sorted(i for i in imports if i not in own),
            "",
            *sorted(own),
            "",
            "__all__ = [" + ", ".join(f'"{n}"' for n in sorted(names)) + "]",
            "",
            *body,
            "",
        ]
        path = OUT / (h.module.replace(".", "/") + ".py")
        path.write_text("\n".join(source), encoding="utf-8")

    (OUT / "other/__init__.py").write_text(
        '"""Constants of the headers outside consts/ (dbat/<name>.hpp), generated by tools/gen_py_consts.py."""\n',
        encoding="utf-8",
    )
    init = [
        '"""The game\'s constants, generated from the C++ headers by tools/gen_py_consts.py: don\'t edit.',
        "",
        "dbat.consts.<name> holds consts/<name>.hpp's, dbat.consts.other.<name> those of dbat/<name>.hpp, and this",
        'module all of them."""',
        "",
        "from __future__ import annotations",
        "",
    ]
    for h in headers:
        mod_names = sorted(n for n, m in exported.items() if m == h.module)
        init.append(f"from dbat.consts.{h.module} import (")
        init += [f"    {n} as {n}," for n in mod_names]
        init.append(")")
    (OUT / "__init__.py").write_text("\n".join(init) + "\n", encoding="utf-8")
    print(
        f"py/src/dbat/consts: {len(headers)} modules, {sum(1 for h in headers for i in h.items if i[1] == 'value')}"
        f" values, {sum(len(h.enums) for h in headers)} enums, {sum(len(h.traits) for h in headers)} flag families"
    )


def main() -> None:
    headers = scan()
    write_dumper(headers)
    write_modules(headers, run_dumper())
    ruff = ["uv", "run", "ruff"]
    for step in (["format", "-q"], ["check", "--fix", "-q"], ["format", "-q"]):  # check what format wrapped
        subprocess.run([*ruff, *step, str(OUT)], cwd=ROOT / "py", check=True)


if __name__ == "__main__":
    main()

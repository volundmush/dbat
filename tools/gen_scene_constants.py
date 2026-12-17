#!/usr/bin/env python3
"""gen_scene_constants.py: writes libs/dbat/tests/scene_constants.cpp, which gives the scene files (PORT_HISTORY.md
§8.1) every constant in libs/dbat/include/dbat/consts/ and the other game headers: each `constexpr` integer and
`#define`d number by its name (outside consts/, only those at the start of a line, so not class members), and each
member of an `enum class` as `type::member`. The values come from the compiler, so only the names are read
here. Run it again if a constants header changes (the C++ is frozen, so it shouldn't).
"""

import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONSTS = ROOT / "libs/dbat/include/dbat/consts"
OTHERS = ROOT / "libs/dbat/include/dbat"
OUT = ROOT / "libs/dbat/tests/scene_constants.cpp"

CONSTEXPR = re.compile(r"^[ \t]*(?:inline\s+)?constexpr\s+(?:const\s+)?([\w:]+(?:\s*<[^>]*>)?)\s+([A-Z][A-Z0-9_]*)\s*[={]", re.M)
DEFINE = re.compile(r"^#define\s+([A-Z][A-Z0-9_]*)\s+\(?-?(?:\d|0x)", re.M)
ENUM = re.compile(r"enum\s+class\s+(\w+)\s*(?::\s*[\w:]+)?\s*\{(.*?)\};", re.S)
MEMBER = re.compile(r"^\s*([a-z_][a-z0-9_]*)\s*(?:=[^,]*)?,?", re.M)
INTEGRAL = re.compile(r"^(?:int|long|unsigned|short|int\d+_t|uint\d+_t|size_t|bitvector_t|long long|char|bool|[\w:]*vnum\w*)$")


def strip_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def main() -> None:
    headers = sorted(CONSTS.glob("*.hpp")) + sorted(OTHERS.glob("*.hpp"))
    names: dict[str, str] = {}
    enums: dict[str, list[str]] = {}
    for h in headers:
        text = strip_comments(h.read_text(encoding="utf-8", errors="replace"))
        for m in CONSTEXPR.finditer(text):
            if h.parent != CONSTS and m.group(0)[0].isspace():
                continue
            type_, name = m.group(1).strip(), m.group(2)
            if INTEGRAL.match(type_) or "vnum" in type_:
                names.setdefault(name, h.name)
        for m in DEFINE.finditer(text):
            names.setdefault(m.group(1), h.name)
        for m in ENUM.finditer(text):
            line_start = text.rfind("\n", 0, m.start()) + 1
            if h.parent != CONSTS and m.start() != line_start:
                continue
            members = [mm.group(1) for mm in MEMBER.finditer(m.group(2))]
            enums[m.group(1)] = [x for x in members if x]

    lines = [
        "/* Written by tools/gen_scene_constants.py: don't edit. Every constant in dbat/consts/, for the scene files. */",
        '#include "scene_lang.hpp"',
        "",
    ]
    lines += [f'#include "{h.relative_to(OTHERS.parent).as_posix()}"' for h in headers]
    lines += ["", "namespace scene_lang {", "", "void register_constants(registry &r)", "{"]
    for name in sorted(names):
        lines.append(f'  r.constant("{name}", to_value({name}));')
    for enum in sorted(enums):
        for member in enums[enum]:
            lines.append(f'  r.enum_constant("{enum}::{member}", {enum}::{member});')
    lines += ["}", "", "} // namespace scene_lang", ""]
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"{OUT.relative_to(ROOT)}: {len(names)} constants, {sum(map(len, enums.values()))} enum members in {len(enums)} enums")


if __name__ == "__main__":
    main()

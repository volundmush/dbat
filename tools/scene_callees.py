#!/usr/bin/env python3
"""scene_callees.py PART: the functions libs/dbat/tests/scenes/PART.scenes calls that nothing binds yet, each with
where it is defined (the part's own scenes_PART.cpp, scene_kit.hpp, or the game) and a binding line to start from.
Fields set with '.' are listed too. A helper for converting the scene files (PORT_HISTORY.md §8.1).
"""

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
TESTS = ROOT / "libs/dbat/tests"
INCLUDE = ROOT / "libs/dbat/include"

CALL = re.compile(r"\b([A-Za-z_]\w*)\s*\(")
FIELD = re.compile(r"\.\s*(\w+)\s*=")
BOUND = re.compile(r'(?:>|bind_fn)\(\s*"(\w+)"')


def bound(part: str) -> set[str]:
    """What PART's scenes can call already: the shared bindings, and PART's own (another file's are scoped to it)."""
    names = set()
    for f in [TESTS / "scene_bindings.cpp", TESTS / f"scenes_{part}.cpp"]:
        if f.exists():
            names |= set(BOUND.findall(f.read_text()))
    return names


def defined_in(name: str, text: str) -> bool:
    return re.search(rf"^\s*(?:inline\s+|static\s+|template\s*<[^>]*>\s*)*[\w:<>*&\s]+?\b{name}\s*\([^;]*\)\s*(?:\{{|$)", text, re.M) is not None


def declarations(name: str, text: str) -> list[str]:
    """The parameter lists of every declaration or definition of name in text."""
    out = []
    for m in re.finditer(rf"^[ \t]*(?:inline\s+|static\s+|constexpr\s+|template\s*<[^>]*>\s*)*(?:[\w:<>,*&]+\s+)+\**\s*{name}\s*\(", text, re.M):
        i, depth = m.end(), 1
        while depth:
            depth += text[i] == "("
            depth -= text[i] == ")"
            i += 1
        out.append(text[m.end() : i - 1])
    return out


def split_params(params: str) -> list[str]:
    parts, depth, last = [], 0, 0
    for i, c in enumerate(params):
        if c in "(<{[":
            depth += 1
        elif c in ")>}]":
            depth -= 1
        elif c == "," and depth == 0:
            parts.append(params[last:i].strip())
            last = i + 1
    if params.strip():
        parts.append(params[last:].strip())
    return parts


def binding(name: str, params: str) -> str:
    defaults = []
    for p in split_params(params):
        if "=" in p:
            d = p.split("=", 1)[1].strip()
            defaults.append("value{}" if d in ("{}", "std::nullopt", "nullptr") else d)
    args = "".join(f", {d}" for d in defaults)
    return f'r.bind<{name}>("{name}"{args});'


def main() -> None:
    part = sys.argv[1]
    path = TESTS / "scenes" / (part if part.endswith(".grid") else f"{part}.scenes")
    part = part.removesuffix(".grid")
    scenes = path.read_text()
    code = "\n".join(ln for ln in scenes.splitlines() if ln.startswith((" ", "\t")))
    code = re.sub(r'"(?:[^"\\]|\\.)*"', '""', code)
    callees = sorted(set(CALL.findall(code)) - bound(part))
    own = TESTS / f"scenes_{part}.cpp"
    sources = {f"scenes_{part}.cpp": own.read_text() if own.exists() else "", "scene_kit.hpp": (TESTS / "scene_kit.hpp").read_text()}
    sources |= {str(p.relative_to(INCLUDE)): p.read_text(errors="replace") for p in INCLUDE.rglob("*.hpp")}
    for name in callees:
        found = [(where, d) for where, text in sources.items() for d in declarations(name, text)]
        if not found:
            print(f"{'?':30s} {name}")
            continue
        where = found[0][0]
        note = "" if len({d for _, d in found}) == 1 else f"   // OVERLOADED: {len(found)} declarations"
        print(f"{where:30s} {binding(name, found[0][1])}{note}")
    for f in sorted(set(FIELD.findall(code))):
        print(f"field: {f}")


if __name__ == "__main__":
    main()

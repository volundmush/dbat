#!/usr/bin/env python3
"""scenes_to_data.py PART [REF]: converts the scene list of libs/dbat/tests/scenes_PART.cpp, as it is at git REF
(default HEAD), to libs/dbat/tests/scenes/PART.scenes (PYTHON_PORT.md §8.1; the format is in tests/scene_lang.hpp).

It translates what is mechanical: the GameWorld argument dropped, cast.helper as helper, vnum{N} as N, a member
pointer as its name in quotes, a field set through -> as one set with '.'. A setup it can't translate (a loop, a
lambda, an if, a local variable, a cast) is listed, with its line, and nothing is written until each of those has a
named helper in the scene file and a translation here.
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
TESTS = ROOT / "libs/dbat/tests"


def source(part: str, ref: str) -> str:
    path = f"libs/dbat/tests/scenes_{part}.cpp"
    return subprocess.run(["git", "show", f"{ref}:{path}"], cwd=ROOT, check=True, capture_output=True, text=True).stdout


def list_body(text: str) -> tuple[str, int]:
    """The inside of `std::to_array<scene>({ ... })`, and the line it starts on."""
    m = re.search(r"std::to_array<scene>\(\{", text)
    if not m:
        sys.exit("no scene list found")
    start = m.end()
    depth, i = 1, start
    while depth:
        c = text[i]
        if c == '"':
            i = skip_string(text, i)
            continue
        if text.startswith("/*", i):
            i = text.index("*/", i) + 2
            continue
        depth += c == "{"
        depth -= c == "}"
        i += 1
    return text[start : i - 1], text.count("\n", 0, start) + 1


def skip_string(text: str, i: int) -> int:
    j = i + 1
    while text[j] != '"':
        j += 2 if text[j] == "\\" else 1
    return j + 1


def split_top(text: str, sep: str) -> list[str]:
    """text split at sep where it isn't inside brackets, braces, parentheses, strings or comments."""
    parts, depth, i, last = [], 0, 0, 0
    while i < len(text):
        c = text[i]
        if c == '"':
            i = skip_string(text, i)
            continue
        if text.startswith("/*", i):
            i = text.index("*/", i) + 2
            continue
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif c == sep and depth == 0:
            parts.append(text[last:i])
            last = i + 1
        i += 1
    parts.append(text[last:])
    return parts


def entries(body: str, first_line: int):
    """(kind, payload, line): ("comment", text) between scenes, ("scene", the text inside its braces)."""
    i = 0
    while i < len(body):
        if body[i].isspace() or body[i] == ",":
            i += 1
            continue
        line = first_line + body.count("\n", 0, i)
        if body.startswith("/*", i):
            j = body.index("*/", i)
            yield "comment", body[i + 2 : j].strip(), line
            i = j + 2
            continue
        if body.startswith("//", i):
            j = body.find("\n", i)
            yield "comment", body[i + 2 : j].strip(), line
            i = j
            continue
        if body[i] != "{":
            sys.exit(f"line {line}: unexpected {body[i:i + 40]!r}")
        depth, j = 0, i
        while True:
            c = body[j]
            if c == '"':
                j = skip_string(body, j)
                continue
            if body.startswith("/*", j):
                j = body.index("*/", j) + 2
                continue
            depth += c == "{"
            depth -= c == "}"
            j += 1
            if depth == 0:
                break
        yield "scene", body[i + 1 : j - 1], line
        i = j


def c_string(text: str) -> str:
    """A C string literal, adjacent ones joined, kept with its escapes (the scene format reads the same ones)."""
    parts = re.findall(r'"((?:[^"\\]|\\.)*)"', text)
    if not parts:
        raise ValueError(f"not a string: {text!r}")
    return '"' + "".join(parts) + '"'


LAMBDA = re.compile(
    r"\[\]\s*\(\s*GameWorld\s*\*\s*(\w*)\s*,\s*(?:struct\s+)?char_data\s*\*\s*(\w*)\s*,"
    r"\s*(?:struct\s+)?char_data\s*\*\s*(\w*)\s*\)\s*\{(.*)\}",
    re.S,
)


def setup_body(setup: str) -> str | None:
    """The statements of a setup: SETUP(...), or a lambda written out, its parameters renamed g, att and victim."""
    m = re.fullmatch(r"SETUP\((.*)\)", setup, flags=re.S)
    if m:
        return m.group(1)
    m = LAMBDA.fullmatch(setup)
    if not m:
        return None
    body = m.group(4)
    for given, wanted in zip(m.group(1, 2, 3), ("g", "att", "victim"), strict=True):
        if given and given != wanted:
            body = re.sub(rf"\b{given}\b", wanted, body)
    return body


HARD = re.compile(r"\bfor\s*\(|\bwhile\s*\(|\bif\s*\(|\[[^\]]*\]\s*\(|\bauto\b|static_cast|reinterpret_cast|\(\s*(?:int|int8_t|long|char|bool)\s*\)|\?|\+\+|--|\+=|-=|\bnew\b|&&|\|\||==|!=|<=|>=")


def statement(stmt: str) -> list[str]:
    """One C++ statement of a setup as scene lines (comments first). Raises ValueError if it isn't mechanical."""
    comments = [c.strip() for c in re.findall(r"/\*(.*?)\*/", stmt, flags=re.S)]
    code = re.sub(r"/\*.*?\*/", " ", stmt, flags=re.S).strip()
    if not code:
        return [f"# {c}" for c in comments]
    if HARD.search(re.sub(r'"(?:[^"\\]|\\.)*"', '""', code)):
        raise ValueError(code)
    code = re.sub(r"\(\s*g\s*,\s*", "(", code)
    code = re.sub(r"\(\s*g\s*\)", "()", code)
    code = re.sub(r"\bcast\.(helper|android|chest)\b", r"\1", code)
    code = re.sub(r"\b\w+_vnum\s*\{\s*(-?\d+)\s*\}", r"\1", code)
    code = re.sub(r"&\s*\w+::(\w+)", r'"\1"', code)
    code = re.sub(r"\b(\d+)(?:LL|UL|L|U|ULL)\b", r"\1", code)
    code = re.sub(r"->(\w+)\s*=", r".\1 =", code)
    if "->" in code or re.search(r"\bg\b", code):
        raise ValueError(code)
    code = re.sub(r"\s+", " ", code)
    return [f"# {c}" for c in comments] + [code]


def convert(part: str, ref: str) -> None:
    text = source(part, ref)
    body, first_line = list_body(text)
    out = [f"# The scenes of scenes_{part}.cpp, converted by tools/scenes_to_data.py. The format: tests/scene_lang.hpp.", ""]
    hard = []
    for kind, payload, line in entries(body, first_line):
        if kind == "comment":
            out += ["", *(f"# {ln.strip()}" for ln in payload.splitlines())]
            continue
        fields = [f.strip() for f in split_top(payload, ",")]
        if not 4 <= len(fields) <= 6:
            hard.append((line, payload.strip()))
            continue
        fields += ["false", "0"][len(fields) - 4 :]  # the defaults of by_mob and seeds
        name, line_typed, fighting, setup, by_mob, seeds = fields
        body = setup_body(setup)
        if body is None:
            hard.append((line, setup))
            continue
        header = f"scene {c_string(name)} {c_string(line_typed)}"
        if fighting == "true":
            header += " fighting"
        if by_mob == "true":
            header += " by_mob"
        if seeds != "0":
            header += f" seeds={int(seeds)}"
        lines = [header]
        try:
            for stmt in split_top(body, ";"):
                lines += ["    " + s for s in statement(stmt)]
        except ValueError as e:
            hard.append((line, str(e)))
            continue
        out += lines
    if hard:
        print(f"scenes_{part}.cpp: {len(hard)} setups need a helper first:")
        for line, what in hard:
            print(f"  line {line}: {what[:150]}")
        sys.exit(1)
    dest = TESTS / "scenes" / f"{part}.scenes"
    dest.parent.mkdir(exist_ok=True)
    dest.write_text("\n".join(out).replace("\n\n\n", "\n\n") + "\n", encoding="utf-8")
    print(f"{dest.relative_to(ROOT)}: {sum(1 for ln in out if ln.startswith('scene '))} scenes")


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    convert(sys.argv[1], sys.argv[2] if len(sys.argv) == 3 else "HEAD")

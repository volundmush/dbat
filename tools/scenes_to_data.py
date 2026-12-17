#!/usr/bin/env python3
"""scenes_to_data.py PART [REF]: converts the scene list of libs/dbat/tests/scenes_PART.cpp, as it is at git REF
(default 6b543189, the last commit before the conversion began, so the lists still exist there), to libs/dbat/tests/scenes/PART.scenes (PORT_HISTORY.md §8.1; the format is in tests/scene_lang.hpp).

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
BEFORE = "6b543189"  # the last commit with every scene list in C++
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


HARD = re.compile(r"\bfor\s*\(|\bwhile\s*\(|\bif\s*\(|\[[^\]]*\]\s*\(|\bauto\b|static_cast|reinterpret_cast|\(\s*(?:int|int8_t|long|char|bool)\s*\)|\?|\+\+|--|\+=|-=|\bnew\b")


def statement(stmt: str) -> list[str]:
    """One C++ statement of a setup as scene lines (comments first). Raises ValueError if it isn't mechanical."""
    comments = [c.strip() for c in re.findall(r"/\*(.*?)\*/", stmt, flags=re.S)]
    code = re.sub(r"/\*.*?\*/", " ", stmt, flags=re.S).strip()
    if not code:
        return [f"# {c}" for c in comments]
    decl = re.fullmatch(r"(?:const\s+)?(?:struct\s+)?(?:auto|[\w:]+(?:<[^>]*>)?)\s*[*&]*\s*\b(\w+)\s*=\s*(.+)", code, flags=re.S)
    if decl and not re.match(r"\w+\s*=", code):
        code = f"let {decl.group(1)} = {decl.group(2)}"
    if HARD.search(re.sub(r'"(?:[^"\\]|\\.)*"', '""', code.removeprefix("let "))):
        raise ValueError(code)
    code = re.sub(r"\(\s*g\s*,\s*", "(", code)
    code = re.sub(r"\(\s*g\s*\)", "()", code)
    code = re.sub(r"\bcast\.(helper|android|chest)\b", r"\1", code)
    code = re.sub(r"\b\w+_vnum\s*\{\s*(-?\d+)\s*\}", r"\1", code)
    code = re.sub(r"&\s*\w+::(\w+)", r'"\1"', code)
    code = re.sub(r"\b(\d+)(?:LL|UL|L|U|ULL)\b", r"\1", code)
    code = re.sub(r"(?<![\w.])\.(\d)", r"0.\1", code)  # .505 as 0.505
    code = re.sub(r"->(\w+)\s*=", r".\1 =", code)
    if "->" in code or re.search(r"\bg\b", code):
        raise ValueError(code)
    code = re.sub(r"\s+", " ", code)
    return [f"# {c}" for c in comments] + [code]


# ---- statements with structure: blocks, for, if, and the scene kit's callbacks ----

WORLD = re.compile(r"^\s*g\s*(?:->|\.)\s*([\w.]+(?:\s*(?:\.|->)\s*\w+)*)\s*=\s*(.+)$", re.S)
FIND_FIRST = re.compile(
    r"find_first\(\s*(.+?)\s*,\s*\[&\]\s*\(\s*(?:struct\s+)?obj_data\s*\*\s*(\w+)\s*\)\s*\{\s*return\s+(.+?)\s*;\s*\}\s*\)", re.S
)


def expression(code: str) -> str:
    """An expression's C++ spellings as the scene format's."""
    def find_first(m: re.Match[str]) -> str:
        rng, o, pred = m.groups()
        if mm := re.fullmatch(rf'isname\(\s*("(?:[^"\\]|\\.)*")\s*,\s*obj_get_name\(\s*{o}\s*\)\s*\)', pred):
            return f"first_named({rng}, {mm.group(1)})"
        if mm := re.fullmatch(rf"obj_get_vnum\(\s*g\s*,\s*{o}\s*\)\s*==\s*obj_vnum\s*\{{\s*(\d+)\s*\}}", pred):
            return f"first_vnum({rng}, {mm.group(1)})"
        raise ValueError(m.group(0))

    code = FIND_FIRST.sub(find_first, code)
    code = re.sub(r'std::string_view\s*\(\s*("(?:[^"\\]|\\.)*")\s*\)', r"\1", code)
    code = re.sub(r"\brooms_of\(\s*(\{[^}]*\})\s*\)", r"\1", code)
    return code


def find_close(text: str, i: int) -> int:
    """The index just past the bracket that closes the one at text[i]."""
    depth = 0
    while True:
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
            if depth == 0:
                return i + 1
        i += 1


class Translator:
    def __init__(self, text: str) -> None:
        self.s = text
        self.i = 0

    def ws(self) -> list[str]:
        comments = []
        while self.i < len(self.s):
            if self.s[self.i].isspace() or self.s[self.i] == ";":
                self.i += 1
            elif self.s.startswith("/*", self.i):
                j = self.s.index("*/", self.i)
                comments.append(f"# {self.s[self.i + 2 : j].strip()}")
                self.i = j + 2
            else:
                break
        return comments

    def keyword(self, w: str) -> bool:
        return re.match(rf"{w}\b", self.s[self.i :]) is not None

    def block(self) -> list[str]:
        out = []
        while True:
            out += self.ws()
            if self.i >= len(self.s):
                return out
            out += self.statement()

    def nested(self) -> list[str]:
        return ["    " + ln for ln in self.statement()]

    def statement(self) -> list[str]:
        out = self.ws()
        s = self.s
        if s[self.i] == "{":
            j = find_close(s, self.i)
            inner = Translator(s[self.i + 1 : j - 1]).block()
            self.i = j
            return out + inner
        if self.keyword("for") and s[self.i + 3 :].lstrip().startswith("("):
            k = s.index("(", self.i)
            j = find_close(s, k)
            header = s[k + 1 : j - 1].strip()
            self.i = j
            body_start = self.i
            body = self.nested()
            if m := re.fullmatch(r"int\s+(\w+)\s*=\s*(.+?);\s*\1\s*<\s*(.+?);\s*(?:\1\+\+|\+\+\1)", header, re.S):
                return out + [f"for {m.group(1)} in range({translate_expr(m.group(2))}, {translate_expr(m.group(3))})"] + body
            if m := re.fullmatch(r"auto\s+(\w+)\s*:\s*\{([^}]*)\}", header, re.S):
                # a loop over functions, each called the same way: unrolled
                fns = [f.strip() for f in m.group(2).split(",")]
                call = Translator(s[body_start:self.i]).block()
                if len(call) == 1 and call[0].lstrip().startswith(m.group(1) + "("):
                    return out + [call[0].replace(m.group(1) + "(", fn + "(", 1).strip() for fn in fns]
                return out + [f"for {m.group(1)} in {{{', '.join(fns)}}}"] + body
            if m := re.fullmatch(r"(?:const\s+)?(?:struct\s+)?(?:auto|[\w:]+)\s*[*&]*\s*(\w+)\s*:\s*(.+)", header, re.S):
                return out + [f"for {m.group(1)} in {translate_expr(m.group(2))}"] + body
            raise ValueError("for (" + header + ")")
        if self.keyword("if") and s[self.i + 2 :].lstrip().startswith("("):
            k = s.index("(", self.i)
            j = find_close(s, k)
            cond = s[k + 1 : j - 1].strip()
            self.i = j
            pre = []
            if m := re.fullmatch(r"(?:const\s+)?(?:struct\s+)?(?:auto|[\w:]+)\s*[*&]*\s*(\w+)\s*=\s*([^;]+?)(?:;\s*(.+))?", cond, re.S):
                pre = [f"let {m.group(1)} = {translate_expr(m.group(2))}"]
                cond = m.group(3) or m.group(1)
            lines = out + pre + [f"if {translate_expr(cond)}"] + self.nested()
            save = self.i
            self.ws()
            if self.keyword("else"):
                self.i += 4
                self.ws()
                if self.keyword("if"):
                    rest = self.statement()  # if ... as elif
                    rest[0] = "el" + rest[0] if rest[0].startswith("if ") else rest[0]
                    return lines + rest
                return lines + ["else"] + self.nested()
            self.i = save
            return lines
        if self.keyword("return") and re.match(r"return\s*;", s[self.i :]):
            self.i = s.index(";", self.i) + 1
            return out + ["continue"]
        if self.keyword("break") and re.match(r"break\s*;", s[self.i :]):
            self.i = s.index(";", self.i) + 1
            return out + ["break"]
        # an expression statement, to its ';' (or the end)
        j = self.i
        while j < len(s) and s[j] != ";":
            if s[j] == '"':
                j = skip_string(s, j)
            elif s[j] in "([{":
                j = find_close(s, j)
            else:
                j += 1
        code = s[self.i : j].strip()
        self.i = j + 1
        return out + callback(code)


def callback(code: str) -> list[str]:
    """The scene kit's helpers that take a lambda, as loops; anything else as a simple statement."""
    m = re.fullmatch(
        r"(others|snooped)\(\s*g\s*,\s*(\w+)\s*,\s*\[[^\]]*\]\s*\(\s*(?:struct\s+)?char_data\s*\*\s*(\w*)\s*\)\s*(\{.*\})\s*\)", code, re.S
    )
    if m:
        helper, who, var, body = m.groups()
        inner = ["    " + ln for ln in Translator(body).statement()]
        if not inner:
            if helper == "snooped":
                return [f"snoop_first({who})"]
            inner = ["    continue"]
        var = var or "unused"
        if helper == "others":
            return [f"for {var} in others_of({who})"] + inner
        return [f"let {var} = snoop_first({who})", f"if {var}"] + inner
    w = WORLD.match(code)
    if w:
        path = re.sub(r"\s*(?:->|\.)\s*", ".", w.group(1))
        return [f"world.{path} = {translate_expr(w.group(2))}"]
    return statement(code)


def translate_expr(code: str) -> str:
    lines = statement(expression(code))
    if len(lines) != 1 or lines[0].startswith("#"):
        raise ValueError(code)
    return lines[0]


# C++ the translation can't express, and what the scenes say instead (each a helper in scene_bindings.cpp)
REPLACE = {
    "!char_get_desc(b)->snoop_by": "!is_snooped(b)",
    "d->character != att": "desc_character(d) != att",
    "g->help_table.clear()": "clear_help_table()",
    'described(&g->rooms.find(ARENA)->ex_description, "sign")': 'room_described(ARENA, "sign")',
    "g->player_table[0]": "player_index(0)",
    "(int)getMaxCarryWeight(": "getMaxCarryWeight(",
    "obj_get_affected(r)[0]": "affect_of(r, 0)",
    "first_obj(g, room_get_contents(g, ARENA))": "first_obj_in(g, ARENA)",
    "first_obj(g, char_get_inventory(att))": "first_carried(g, att)",
    "affected_type af{};": "affected_type *af = fresh_affect();",
    "&af)": "af)",  # a whole argument, to an int parameter: the same truncation
}


# config.hpp's macros for the game's configuration (CONFIG_TUNNEL_SIZE is g->config_info.room_nums.tunnel_size)
CONFIG = dict(
    re.findall(r"^#define\s+(CONFIG_\w+)\s+(g->\S+)\s*$", (ROOT / "libs/dbat/include/dbat/config.hpp").read_text(), re.M)
)


def translate(body: str) -> list[str]:
    for cpp, scene in REPLACE.items():
        body = body.replace(cpp, scene)
    body = re.sub(r"\b(CONFIG_\w+)\b(?=\s*=[^=])", lambda m: CONFIG.get(m.group(1), m.group(1)), body)
    t = Translator(expression(body))
    return t.block()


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
            lines += ["    " + s for s in translate(body)]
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
    convert(sys.argv[1], sys.argv[2] if len(sys.argv) == 3 else BEFORE)

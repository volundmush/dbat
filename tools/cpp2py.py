#!/usr/bin/env python3
"""cpp2py.py FILE FIRST LAST: a first draft of the Python port of lines FIRST to LAST of a C++ file (PORT_HISTORY.md
P5), printed.

It is a draft. It parses the game's common shapes (functions; declarations; blocks; if/else; while, do-while and for
loops, counted or over a range; switch, with labels that fall through to the next; return, break, continue) and
rewrites the expressions (operators, ternaries, `->`, the string methods, vnum literals, casts). What a person must look
at is marked `# CHECK:` (C's integer division and remainder, a case that falls into the next) or `# ??` (what it
couldn't read). What it gives is reviewed and typed by hand, and the drivers' transcripts decide whether it is right.
"""

from __future__ import annotations

import re
import sys

STRING = re.compile(r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)\'')

TYPES = {
    "int": "int", "long": "int", "long long": "int", "int64_t": "int", "int8_t": "int", "int16_t": "int",
    "int32_t": "int", "unsigned": "int", "unsigned int": "int", "size_t": "int", "time_t": "int", "bool": "bool",
    "double": "float", "float": "float", "long double": "float", "std::string": "str", "std::string_view": "str",
    "const char *": "str", "char *": "str", "char": "str",
}  # fmt: skip
KEYWORDS = {"return", "else", "if", "for", "while", "switch", "case", "delete", "goto", "do", "default", "break",
            "continue", "new"}  # fmt: skip


def py_type(t: str) -> str:
    t = re.sub(r"\b(const|static|inline|constexpr)\b", "", t).replace("struct ", "").strip()
    t = re.sub(r"\s*&$", "", t).strip()
    if t in TYPES:
        return TYPES[t]
    m = re.match(r"std::optional<(\w+)>$", t)
    if m:
        return f"{m[1]} | None"
    m = re.match(r"(\w+)\s*\*$", t)
    if m:
        return "GameWorld" if m[1] == "GameWorld" else TYPES.get(m[1] + " *", f"{m[1]} | None")
    m = re.match(r"flag_set<(\w+)>$", t)
    if m:
        return f"flag_set[{m[1]}]"
    return t.replace("::", ".") or "None"


# ---- the text, as tokens of statements ---------------------------------------------------------------------------


def strip_comments(text: str) -> str:
    out, i = [], 0
    while i < len(text):
        m = STRING.match(text, i)
        if m:
            out.append(m[0])
            i = m.end()
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = len(text) if j < 0 else j + 2
            out.append(" ")
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = len(text) if j < 0 else j
        elif text[i] == "#" and (i == 0 or text[i - 1] == "\n"):  # a preprocessor line
            j = text.find("\n", i)
            out.append("@@PP " + text[i : len(text) if j < 0 else j] + ";")
            i = len(text) if j < 0 else j
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


class Parser:
    def __init__(self, text: str) -> None:
        self.s = text
        self.i = 0

    def ws(self) -> None:
        while self.i < len(self.s) and self.s[self.i].isspace():
            self.i += 1

    def at(self, word: str) -> bool:
        self.ws()
        if not self.s.startswith(word, self.i):
            return False
        end = self.i + len(word)
        return not (word[-1].isalnum() or word[-1] == "_") or end >= len(self.s) or not (
            self.s[end].isalnum() or self.s[end] == "_"
        )

    def take(self, word: str) -> bool:
        if self.at(word):
            self.i += len(word)
            return True
        return False

    def until(self, stops: str) -> str:
        """The text up to (not including) the first of stops outside brackets and strings."""
        self.ws()
        start, depth = self.i, 0
        while self.i < len(self.s):
            m = STRING.match(self.s, self.i)
            if m:
                self.i = m.end()
                continue
            c = self.s[self.i]
            if depth == 0 and c in stops:
                break
            if c in "([{":
                depth += 1
            elif c in ")]}":
                if depth == 0:
                    break
                depth -= 1
            self.i += 1
        return self.s[start : self.i].strip()

    def parens(self) -> str:
        self.ws()
        assert self.s[self.i] == "(", self.s[self.i : self.i + 40]
        self.i += 1
        inner = self.until(")")
        self.i += 1
        return inner

    # statements: ("expr", text) ("block", [..]) ("if", cond, then, else) ("while", cond, body) ("do", body, cond)
    # ("for", init, cond, step, body) ("range", var, expr, body) ("switch", e, [(labels, [stmts])]) ("return", e)
    # ("break",) ("continue",) ("label", text)
    def statement(self) -> tuple:
        self.ws()
        if self.s.startswith("{", self.i):
            self.i += 1
            body = []
            while not self.at("}"):
                if self.i >= len(self.s):
                    break
                body.append(self.statement())
            self.take("}")
            return ("block", body)
        if self.at("namespace"):
            self.take("namespace")
            self.until("{")
            self.take("{")
            body = []
            while not self.at("}") and self.i < len(self.s):
                body.append(self.statement())
            self.take("}")
            return ("namespace", body)
        if re.match(r"(?:struct|class|enum(?:\s+class)?)\s+\w+\s*(?::[^{;]*)?\{", self.s[self.i :]):
            start = self.i
            self.until("{")
            self.take("{")
            self.until("}")
            self.take("}")
            self.take(";")
            return ("struct", self.s[start : self.i])
        if self.take("if"):
            self.take("constexpr")
            cond = self.parens()
            then = self.statement()
            other = self.statement() if self.take("else") else None
            return ("if", cond, then, other)
        if self.take("while"):
            cond = self.parens()
            return ("while", cond, self.statement())
        if self.take("do"):
            body = self.statement()
            self.take("while")
            cond = self.parens()
            self.take(";")
            return ("do", body, cond)
        if self.take("for"):
            inner = self.parens()
            body = self.statement()
            m = re.match(r"^(?:const\s+)?(?:auto|[\w:<>]+)\s*[*&]*\s*(\[[\w, ]+\]|\w+)\s*:\s*(.*)$", inner, re.S)
            if m and inner.count(";") == 0:
                return ("range", m[1].strip("[]"), m[2], body)
            parts = split_top(inner, ";")
            return ("for", *[p.strip() for p in parts], body) if len(parts) == 3 else ("expr", f"for ({inner})")
        if self.take("switch"):
            e = self.parens()
            self.ws()
            self.take("{")
            cases: list[tuple[list[str], list[tuple]]] = []
            while not self.at("}") and self.i < len(self.s):
                if self.take("case"):
                    label = self.until(":")
                    while self.s.startswith("::", self.i):  # a scoped name, not the label's colon
                        self.i += 2
                        label += "::" + self.until(":")
                    self.take(":")
                    if cases and not cases[-1][1]:
                        cases[-1][0].append(label)
                    else:
                        cases.append(([label], []))
                elif self.take("default"):
                    self.take(":")
                    if cases and not cases[-1][1]:
                        cases[-1][0].append("default")
                    else:
                        cases.append((["default"], []))
                else:
                    st = self.statement()
                    if not cases:
                        cases.append(([], []))
                    cases[-1][1].append(st)
            self.take("}")
            return ("switch", e, cases)
        if self.take("return"):
            e = self.until(";")
            self.take(";")
            return ("return", e)
        if self.take("break"):
            self.take(";")
            return ("break",)
        if self.take("continue"):
            self.take(";")
            return ("continue",)
        if self.s.startswith("@@PP", self.i):
            e = self.until(";")
            self.take(";")
            return ("pp", e[5:])
        e = self.until(";{")
        self.ws()
        if self.i < len(self.s) and self.s[self.i] == "{":
            # a function, a lambda or an initializer: a function if what precedes looks like a signature
            if re.search(r"\)\s*(?:const\s*)?$", e) and "=" not in e.split("(")[0]:
                body = self.statement()
                return ("function", e, body)
            self.i += 1
            init = self.until("}")
            self.take("}")
            rest = self.until(";")
            self.take(";")
            return ("expr", e + "{" + init + "}" + rest)
        self.take(";")
        return ("expr", e)


def split_top(s: str, sep: str) -> list[str]:
    """s split at sep where it isn't inside brackets or strings."""
    out, depth, cur, i = [], 0, "", 0
    while i < len(s):
        m = STRING.match(s, i)
        if m:
            cur += m[0]
            i = m.end()
            continue
        c = s[i]
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        if depth == 0 and s.startswith(sep, i):
            out.append(cur)
            cur = ""
            i += len(sep)
            continue
        cur += c
        i += 1
    out.append(cur)
    return out


# ---- expressions ---------------------------------------------------------------------------------------------------


def ternary(e: str) -> str:
    """cond ? a : b, at the top level, as (a if cond else b); nested ones too."""
    depth, i, q = 0, 0, -1
    while i < len(e):
        m = STRING.match(e, i)
        if m:
            i = m.end()
            continue
        c = e[i]
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif c == "?" and depth == 0:
            q = i
            break
        i += 1
    if q < 0:
        return e
    depth, i, nest = 0, q + 1, 0
    while i < len(e):
        m = STRING.match(e, i)
        if m:
            i = m.end()
            continue
        c = e[i]
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif depth == 0 and c == "?":
            nest += 1
        elif depth == 0 and c == ":" and e[i + 1 : i + 2] != ":" and e[i - 1 : i] != ":":
            if nest == 0:
                cond, a, b = e[:q].strip(), e[q + 1 : i].strip(), e[i + 1 :].strip()
                return f"({ternary(a)} if {ternary(cond)} else {ternary(b)})"
            nest -= 1
        i += 1
    return e


def ternaries_in_brackets(e: str) -> str:
    """Ternaries inside each bracketed part too: f(a ? b : c)."""
    out, i = [], 0
    while i < len(e):
        m = STRING.match(e, i)
        if m:
            out.append(m[0])
            i = m.end()
            continue
        c = e[i]
        if c in "([":
            close = ")" if c == "(" else "]"
            depth, j = 0, i
            while j < len(e):
                m2 = STRING.match(e, j)
                if m2:
                    j = m2.end()
                    continue
                if e[j] in "([":
                    depth += 1
                elif e[j] in ")]":
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            inner = e[i + 1 : j]
            parts = split_top(inner, ",")
            out.append(c + ", ".join(ternary(ternaries_in_brackets(p.strip())) for p in parts) + close)
            i = j + 1
            continue
        out.append(c)
        i += 1
    return "".join(out)


def _config_macros() -> dict[str, str]:
    """config.hpp's CONFIG_X macros: the paths on g->config_info they stand for."""
    import pathlib

    path = pathlib.Path(__file__).resolve().parent.parent / "libs/dbat/include/dbat/config.hpp"
    found = {}
    for m in re.finditer(r"^#define (CONFIG_\w+)\s+(g->config_info[\w.\->]+)", path.read_text(), re.M):
        found[m[1]] = m[2].replace("->", ".")
    return found


CONFIG = _config_macros()


def code(e: str) -> str:
    """The parts outside strings."""
    e = re.sub(r"\bCONFIG_\w+\b", lambda m: CONFIG.get(m[0], m[0]), e)
    e = e.replace("->", ".")
    e = re.sub(r"\.c_str\(\)|\.data\(\)", "", e)
    e = re.sub(r"\bstd::string(?:_view)?\b(?!::)", "str", e)
    e = re.sub(r"\.starts_with\(", ".startswith(", e)
    e = re.sub(r"\.ends_with\(", ".endswith(", e)
    e = e.replace("&&", " and ").replace("||", " or ")
    e = re.sub(r"!(?!=)", " not ", e)
    e = re.sub(r"\bnullptr\b|\bNULL\b|\bstd::nullopt\b", "None", e)
    e = re.sub(r"\btrue\b", "True", e)
    e = re.sub(r"\bfalse\b", "False", e)
    e = re.sub(r"\bact_to::(\w+)\s*\|\s*act_option::even_asleep", r"act_target(act_to.\1, even_asleep=True)", e)
    e = re.sub(r"\bact_to::(\w+)", r"act_target(act_to.\1)", e)
    e = re.sub(r"\bstatic_cast<[^>]*>", "", e)
    e = re.sub(r"\((?:int|long|double|float|int64_t|long long|unsigned char|unsigned|char|size_t|bool|int8_t)\)\s*", "", e)
    e = re.sub(r"(\w+)::(\w+)", r"\1.\2", e)
    e = re.sub(r"(?<![\w)\]])&(?=\w)", "", e)  # address-of: the object itself
    e = re.sub(r"(?<![\w)\]])\*(?=\w)", "", e)  # a dereference
    return e


def method_calls(e: str) -> str:
    """x.empty(), x.size(), x.contains(y), x.front() on what precedes."""
    for _ in range(5):
        e2 = re.sub(r"(\b[\w.]+(?:\([^()]*\))?(?:\[[^\[\]]*\])?)\.empty\(\)", r"(not \1)", e)
        e2 = re.sub(r"(\b[\w.]+(?:\([^()]*\))?(?:\[[^\[\]]*\])?)\.size\(\)", r"len(\1)", e2)
        e2 = re.sub(r"(\b[\w.]+(?:\([^()]*\))?(?:\[[^\[\]]*\])?)\.contains\(([^()]*(?:\([^()]*\))?[^()]*)\)",
                    r"(\2 in \1)", e2)  # fmt: skip
        e2 = re.sub(r"(\b[\w.]+(?:\([^()]*\))?)\.front\(\)", r"\1[0]", e2)
        e2 = re.sub(r"(\b[\w.]+(?:\([^()]*\))?)\.back\(\)", r"\1[-1]", e2)
        if e2 == e:
            break
        e = e2
    return e


VNUM_BRACE = re.compile(r"\b(obj_vnum|room_vnum|mob_vnum|zone_vnum|trig_vnum|shop_vnum|guild_vnum)\{")


def vnum_literals(e: str) -> str:
    """obj_vnum{70} as obj_vnum(70), its brace matched."""
    while (m := VNUM_BRACE.search(e)) is not None:
        depth, j = 0, m.end() - 1
        while j < len(e):
            if e[j] == "{":
                depth += 1
            elif e[j] == "}":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        e = e[: m.end() - 1] + "(" + e[m.end() : j] + ")" + e[j + 1 :]
    return e


def array_literals(e: str) -> str:
    """std::to_array<T>({a, b}) and {{a, b}} as tuples; inner {x, y} records too."""
    e = re.sub(r"\bstd::to_array<[^>]*>\(\s*\{", "((", e)
    e = re.sub(r"\}\s*\)\s*$", "))", e) if e.startswith("((") or "((" in e else e
    e = re.sub(r"^\{\{(.*)\}\}$", r"(\1)", e.strip(), flags=re.S)
    out, i = [], 0
    while i < len(e):
        m = STRING.match(e, i)
        if m:
            out.append(m[0])
            i = m.end()
            continue
        out.append("(" if e[i] == "{" else ")" if e[i] == "}" else e[i])
        i += 1
    return "".join(out)


def expr(e: str) -> str:
    e = vnum_literals(e)
    if "{" in STRING.sub("", e):
        e = array_literals(e)
    e = "".join(p if p[:1] in "\"'" else code(p) for p in re.split(f"({STRING.pattern})", e.strip()))
    e = method_calls(e)
    e = ternary(ternaries_in_brackets(e))
    e = "".join(p if p[:1] in "\"'" else re.sub(r"\s+", " ", p) for p in re.split(f"({STRING.pattern})", e))
    e = re.sub(r"\(\s+", "(", e)
    e = re.sub(r"\s*!=\s*None\b", " is not None", e)
    e = re.sub(r"\s*==\s*None\b", " is None", e)
    return e.strip()


DECL = re.compile(
    r"^(?:(?:static|const|constexpr|struct|unsigned|signed|auto)\s+)*"
    r"(?P<type>std::[\w:<>, ]+?|[A-Za-z_]\w*(?:<[^=]*?>)?)"
    r"(?:\s+|\s*[*&]+\s*)(?P<rest>[A-Za-z_]\w*\s*(?:=.*|\{.*\}|\(.*\))?(?:\s*,\s*[*&]?\s*[A-Za-z_]\w*\s*(?:=[^,]*)?)*)$",
    re.S,
)


def declaration(s: str) -> list[str] | None:
    """`T a = x, b;` as its assignments (an uninitialized one dropped), or None if s isn't a declaration."""
    words = s.split()
    if not words or words[0] in KEYWORDS or words[0].startswith(("return", "delete")):
        return None
    m = DECL.match(s)
    if not m or m["type"] in KEYWORDS:
        return None
    out = []
    for part in split_top(m["rest"], ","):
        part = part.strip().lstrip("*&").strip()
        if "=" in part:
            name, value = part.split("=", 1)
            out.append(f"{name.strip()} = {expr(value)}")
        elif "{" in part:
            name, value = part.split("{", 1)
            value = value.rsplit("}", 1)[0]
            out.append(f"{name.strip()} = {expr(value) if value.strip() else 'None'}  # CHECK: {m['type']}{{}}")
        elif "(" in part:
            name, value = part.split("(", 1)
            out.append(f"{name.strip()} = {expr(value.rsplit(')', 1)[0])}")
        else:
            out.append(f"{part} = {zero_of(m['type'], s)}")
    return out


def zero_of(t: str, s: str) -> str:
    """What an uninitialized declaration of type t holds here: its zero, or None."""
    pointer = "*" in s.split("=")[0]
    if pointer:
        return "None"
    if t.startswith("std::string") or t == "string":
        return '""'
    if TYPES.get(t) == "int" or t in ("int", "long", "short"):
        return "0"
    if t == "bool":
        return "False"
    if t in ("double", "float"):
        return "0.0"
    return "None  # CHECK: " + t


def statement_text(s: str) -> str:
    s = s.strip()
    m = re.match(r"^(\w+(?:\.\w+)*)\s*(\+\+|--)$|^(\+\+|--)\s*(\w+(?:\.\w+)*)$", s)
    if m:
        name = m[1] or m[4]
        return f"{name} {'+' if '+' in (m[2] or m[3]) else '-'}= 1"
    d = declaration(s)
    if d is not None:
        return "\n".join(d) if d else ""
    e = expr(s)
    return e


def check_division(s: str) -> str:
    bare = STRING.sub('""', s)
    return "  # CHECK: C division" if re.search(r"(?<![/*])/(?![/*=])|%", bare) else ""


# ---- emitting Python -----------------------------------------------------------------------------------------------


class Emitter:
    def top(self, st: tuple, depth: int) -> None:
        """A statement at the top level (or in a namespace): a command, a function, a prototype or the rest."""
        if st[0] == "function" and re.search(r"\bvoid\s+do_\w+\(GameWorld \*g, struct char_data \*ch, std::string_view argument", st[1]):
            name = re.search(r"\b(do_\w+)\(", st[1])
            assert name is not None
            self.line(depth, f'@ported("{name[1]}")')
            self.line(depth, f"def {name[1]}(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:")
            self.body(st[2], depth + 1, False)
            self.line(depth, "")
        elif st[0] == "expr" and re.match(r"^(?:static\s+|inline\s+)*[\w:<>*&\s,]+?\b\w+\s*\((?:[^()]*\b(?:struct|GameWorld|int|bool|char|const|std)\b[^()]*|void|)\)$", st[1].strip()):
            return  # a prototype
        else:
            self.emit(st, depth, False)

    def __init__(self) -> None:
        self.out: list[str] = []
        self.n = 0

    def line(self, depth: int, text: str) -> None:
        for part in text.split("\n"):
            self.out.append("    " * depth + part)

    def body(self, st: tuple, depth: int, in_loop: bool) -> None:
        start = len(self.out)
        if st[0] == "block":
            for x in st[1]:
                self.emit(x, depth, in_loop)
        else:
            self.emit(st, depth, in_loop)
        if len(self.out) == start:
            self.line(depth, "pass")

    def emit(self, st: tuple, depth: int, in_loop: bool) -> None:  # noqa: C901, PLR0912
        k = st[0]
        if k == "block":
            for x in st[1]:
                self.emit(x, depth, in_loop)
        elif k == "expr":
            text = statement_text(st[1])
            if text:
                self.line(depth, text + check_division(st[1]))
        elif k == "return":
            self.line(depth, ("return " + expr(st[1])).rstrip() + check_division(st[1]))
        elif k == "break":
            if in_loop:
                self.line(depth, "break")
        elif k == "continue":
            self.line(depth, "continue")
        elif k == "pp":
            self.line(depth, "# ?? " + st[1])
        elif k == "if":
            self.line(depth, f"if {expr(st[1])}:")
            self.body(st[2], depth + 1, in_loop)
            other = st[3]
            while other is not None and other[0] == "if":
                self.line(depth, f"elif {expr(other[1])}:")
                self.body(other[2], depth + 1, in_loop)
                other = other[3]
            if other is not None:
                self.line(depth, "else:")
                self.body(other, depth + 1, in_loop)
        elif k == "while":
            self.line(depth, f"while {expr(st[1])}:")
            self.body(st[2], depth + 1, True)
        elif k == "do":
            self.line(depth, "while True:")
            self.body(st[1], depth + 1, True)
            self.line(depth + 1, f"if not ({expr(st[2])}):")
            self.line(depth + 2, "break")
        elif k == "range":
            self.line(depth, f"for {st[1]} in {expr(st[2])}:")
            self.body(st[3], depth + 1, True)
        elif k == "for":
            init, cond, step, body = st[1], st[2], st[3], st[4]
            m = re.match(r"^(?:int|size_t|long|auto)?\s*(\w+)\s*=\s*(.+)$", init)
            mc = re.match(r"^(\w+)\s*(<=?|>=?)\s*(.+)$", cond)
            ms = re.match(r"^(?:(\w+)\s*(\+\+|--)|(\+\+|--)\s*(\w+))$", step)
            simple = "&&" not in cond and "||" not in cond and "?" not in cond
            if m and mc and ms and simple and m[1] == mc[1] and m[1] in (ms[1], ms[4]) and len(split_top(init, ",")) == 1:
                var, lo, op, hi = m[1], expr(m[2]), mc[2], expr(mc[3])
                up = "+" in (ms[2] or ms[3])
                if up and op in ("<", "<="):
                    self.line(depth, f"for {var} in range({lo}, {hi}{' + 1' if op == '<=' else ''}):")
                    self.body(body, depth + 1, True)
                    return
                if not up and op in (">", ">="):
                    self.line(depth, f"for {var} in range({lo}, {hi}{' - 1' if op == '>=' else ''}, -1):")
                    self.body(body, depth + 1, True)
                    return
            # the general for, as a while
            if init:
                self.line(depth, statement_text(init) + "  # CHECK: for")
            self.line(depth, f"while {expr(cond) if cond else 'True'}:")
            self.body(body, depth + 1, True)
            if step:
                self.line(depth + 1, statement_text(step) + "  # CHECK: a continue skips this")
        elif k == "switch":
            self.n += 1
            var = f"_sw{self.n}"
            self.line(depth, f"{var} = {expr(st[1])}")
            first = True
            for labels, stmts in st[2]:
                plain = [expr(lb) for lb in labels if lb != "default"]
                if "default" in labels:
                    self.line(depth, "else:" if not first else "if True:")
                else:
                    cond = f"{var} == {plain[0]}" if len(plain) == 1 else f"{var} in ({', '.join(plain)})"
                    self.line(depth, f"{'if' if first else 'elif'} {cond}:")
                first = False
                start = len(self.out)
                for x in stmts:
                    self.emit(x, depth + 1, in_loop)
                if len(self.out) == start:
                    self.line(depth + 1, "pass")
                ends = stmts and stmts[-1][0] in ("break", "return", "continue")
                if stmts and not ends:
                    self.line(depth + 1, "# CHECK: falls into the next case")
        elif k == "namespace":
            for x in st[1]:
                self.top(x, depth)
        elif k == "struct":
            self.line(depth, "# ?? " + " ".join(st[1].split()))
        elif k == "function":
            sig = st[1]
            self.line(depth, header(sig))
            self.body(st[2], depth + 1, False)
            self.line(depth, "")
        else:
            self.line(depth, f"# ?? {st}")


def header(s: str) -> str:
    """A function's signature, as a def."""
    m = re.match(r"^(?:static\s+|inline\s+)*([\w:<>*&\s,]+?)\s*\b(\w+)\s*\((.*)\)\s*(?:const)?$", s, re.S)
    if not m:
        return f"# ?? {s}"
    if m[1].startswith("ACMD") or s.startswith("ACMD"):
        return f"def {m[2]}(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:"
    params = []
    for p in split_top(m[3], ","):
        p = " ".join(p.split())
        if not p or p == "void":
            continue
        pm = re.match(r"^(.*?)([A-Za-z_]\w*)(\s*=\s*.*)?$", p)
        if not pm:
            params.append(f"{p}  # ??")
            continue
        default = f" = {expr(pm[3].split('=', 1)[1])}" if pm[3] else ""
        ann = py_type(pm[1])
        if ann.endswith(" | None") and "*" in pm[1] and not pm[3]:  # a pointer parameter: the thing itself
            ann = ann[: -len(" | None")]
        params.append(f"{pm[2]}: {ann}{default}")
    ret = py_type(m[1])
    ret = "None" if ret in ("void", "None") else ret
    name = "_" + m[2] if s.lstrip().startswith("static") else m[2]
    return f"def {name}({', '.join(params)}) -> {ret}:"


def convert(text: str) -> str:
    text = strip_comments(text)
    text = re.sub(r"^ACMD\((\w+)\)", r"void \1(GameWorld *g, struct char_data *ch, std::string_view argument, int cmd, int subcmd) /*ACMD*/", text, flags=re.M)
    text = text.replace("/*ACMD*/", "")
    statics = set(re.findall(r"^static\s+[\w:<>*&\s]+?\b(\w+)\s*\(", text, re.M))
    p = Parser(text)
    em = Emitter()
    while True:
        p.ws()
        if p.i >= len(p.s):
            break
        em.top(p.statement(), 0)
    out = "\n".join(em.out)
    for name in statics:
        out = re.sub(rf"(?<![\w.]){name}\(", f"_{name}(", out)
    return out.replace("def __", "def _")


def find_function(name: str) -> tuple[str, str] | None:
    """The C++ source of the game's function called name, and the file it's in."""
    import pathlib

    root = pathlib.Path(__file__).resolve().parent.parent / "libs/dbat"
    pattern = re.compile(rf"^[ \t]*(?:static\s+|inline\s+)?[a-zA-Z][^;\n(]*?[\s*&]{name}\([^;{{]*?\)\s*(?:const\s*)?\{{", re.M | re.S)
    acmd = re.compile(rf"^ACMD\({name}\)\s*\{{", re.M)
    for f in sorted([*root.glob("src/**/*.cpp"), *root.glob("include/**/*.hpp")]):
        text = f.read_text(encoding="latin-1")
        m = pattern.search(text) or acmd.search(text)
        if not m:
            continue
        depth, j = 0, text.index("{", m.start())
        while j < len(text):
            if text[j] == "{":
                depth += 1
            elif text[j] == "}":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        return text[m.start() : j + 1], str(f.relative_to(root.parent.parent))
    return None


def main() -> None:
    if sys.argv[1] == "--fn":
        for name in sys.argv[2:]:
            found = find_function(name)
            if found is None:
                print(f"# ?? no function {name}")
                continue
            print(f"# {name}: {found[1]}")
            print(convert(found[0]))
        return
    path, first, last = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    lines = open(path, encoding="latin-1").read().splitlines()[first - 1 : last]
    print(convert("\n".join(lines)))


if __name__ == "__main__":
    main()

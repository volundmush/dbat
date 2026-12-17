#!/usr/bin/env python3
"""Moves the code from flag_set to the dbat.flags.GameFlag families (PORT_HISTORY.md §8.5), in passes:

    py/.venv/bin/python tools/flags_codemod.py rename FILE...    # room_flag.dark -> RoomFlag.DARK, imports, types
    py/.venv/bin/python tools/flags_codemod.py calls FILE...     # flag_set(...), flag_names(...) and the like
    py/.venv/bin/python tools/flags_codemod.py methods           # x.test(f) -> f in x ..., where pyright says x is
                                                                 # a GameFlag (reads `pyright --outputjson` on stdin)

Each pass edits only the nodes it is sure of and lists what it leaves for a hand: a mutation whose receiver can't be
assigned to (a getter's result), or is a bare name (a parameter or a local alias, which must be assigned back).
"""

from __future__ import annotations

import ast
import json
import re
import sys
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "py" / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from cdiv_to_floordiv import prec  # noqa: E402
from unwrap_calls import needs_parens  # noqa: E402


def _families() -> tuple[dict[str, str], dict[str, dict[str, str]]]:
    import dbat.consts  # noqa: F401

    try:
        from dbat import flag_set as fs  # type: ignore[attr-defined]  # gone once Stage 2 is done
    except ImportError:
        return {}, {}

    classes: dict[str, str] = {}
    members: dict[str, dict[str, str]] = {}
    for fam in fs._NAMES:  # noqa: SLF001
        new = "".join(p.capitalize() for p in fam.__name__.split("_"))
        classes[fam.__name__] = new
        members[new] = {m.name: m.name.rstrip("_").upper() for m in fam if m.name and m.name != "count_"}
    return classes, members


CLASSES, MEMBERS = _families()
NEW_CLASSES = set(CLASSES.values())


class Edits:
    def __init__(self, source: str) -> None:
        self.source = source
        self.lines = source.splitlines(keepends=True)
        self.offsets = [0]
        for line in self.lines:
            self.offsets.append(self.offsets[-1] + len(line))
        self.edits: list[tuple[int, int, str]] = []

    def pos(self, lineno: int, col: int) -> int:
        return self.offsets[lineno - 1] + len(self.lines[lineno - 1].encode()[:col].decode())

    def span(self, node: ast.AST) -> tuple[int, int]:
        assert node.end_lineno is not None and node.end_col_offset is not None  # type: ignore[attr-defined]
        return self.pos(node.lineno, node.col_offset), self.pos(node.end_lineno, node.end_col_offset)  # type: ignore[attr-defined]

    def text(self, node: ast.AST) -> str:
        a, b = self.span(node)
        return self.source[a:b]

    def replace(self, node: ast.AST, text: str) -> None:
        a, b = self.span(node)
        self.edits.append((a, b, text))

    def apply(self) -> str:
        out = self.source
        for a, b, text in sorted(self.edits, reverse=True):
            out = out[:a] + text + out[b:]
        return out


def _parents(tree: ast.AST) -> dict[ast.AST, ast.AST]:
    parents: dict[ast.AST, ast.AST] = {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            parents[child] = node
    return parents


# ---- rename ----
def rename(source: str) -> str:
    tree = ast.parse(source)
    e = Edits(source)
    done: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in CLASSES:
            new = CLASSES[node.value.id]
            member = MEMBERS[new].get(node.attr)
            if member is not None:
                e.replace(node, f"{new}.{member}")
                done.add(id(node.value))
        elif isinstance(node, ast.ImportFrom) and any(alias.name in CLASSES for alias in node.names):
            seg = e.text(node)
            for alias in node.names:
                if alias.name in CLASSES:
                    seg = re.sub(rf"\b{alias.name}\b", CLASSES[alias.name], seg)
            e.replace(node, seg)
    parents = _parents(tree)
    for node in ast.walk(tree):  # through a module: c.aff_flag.blind -> c.AffFlag.BLIND, c.aff_flag -> c.AffFlag
        if isinstance(node, ast.Attribute) and node.attr in CLASSES and isinstance(node.value, ast.Name | ast.Attribute):
            new = CLASSES[node.attr]
            parent = parents.get(node)
            base = e.text(node.value)
            if isinstance(parent, ast.Attribute) and parent.value is node and parent.attr in MEMBERS[new]:
                e.replace(parent, f"{base}.{new}.{MEMBERS[new][parent.attr]}")
            else:
                e.replace(node, f"{base}.{new}")
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id in CLASSES and id(node) not in done:
            e.replace(node, CLASSES[node.id])
        elif isinstance(node, ast.Name) and node.id == "flag_family":
            e.replace(node, "GameFlag")
    return e.apply()


# ---- calls ----
def _or_of(e: Edits, elts: list[ast.expr], cls_text: str) -> str:
    if not elts:
        return f"{cls_text}(0)"
    return " | ".join(f"({e.text(x)})" if prec(x) < 8 else e.text(x) for x in elts)  # | is precedence 5


def _call_rewrite(e: Edits, node: ast.Call) -> str | None:
    f = node.func
    a = node.args
    if isinstance(f, ast.Name) and f.id == "flag_set":
        if len(a) == 1:
            return f"{e.text(a[0])}(0)"
        if len(a) == 2 and isinstance(a[1], (ast.List, ast.Tuple)):
            return _or_of(e, a[1].elts, e.text(a[0]))
        if len(a) == 2:
            return f"{e.text(a[0])}.combine({e.text(a[1])})"
    if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == "flag_set":
        if f.attr == "of":
            return _or_of(e, list(a), "")
        if f.attr == "from_words" and len(a) == 2:
            return f"{e.text(a[0])}.from_words({e.text(a[1])})"
    if isinstance(f, ast.Name):
        simple: dict[str, Callable[[], str]] = {
            "flag_count": lambda: f"{e.text(a[0])}.count()",
            "flag_from_index": lambda: f"{e.text(a[0])}.from_bit({e.text(a[1])})",
            "flag_by_name": lambda: f"{e.text(a[0])}.by_label({e.text(a[1])})",
            "flag_names": lambda: f'({e.text(a[0])}.label_list() or "None ")',
            "flag_mask_names": lambda: f'({e.text(a[0])}.mask_label_list() or "None ")',
        }
        if f.id in simple:
            return simple[f.id]()
        if f.id in NEW_CLASSES and len(a) == 1 and not (isinstance(a[0], ast.Constant) and a[0].value == 0):
            return f"{f.id}.from_bit({e.text(a[0])})"  # the old enum's call: a bit number
    return None


def calls(source: str) -> str:
    while True:
        tree = ast.parse(source)
        parents = _parents(tree)
        e = Edits(source)
        targets = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and _call_rewrite(e, n) is not None]
        outer = []
        for t in targets:
            p = parents.get(t)
            while p is not None and p not in targets:
                p = parents.get(p)
            if p is None:
                outer.append(t)
        for node in ast.walk(tree):  # flag_set[F] in annotations
            if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name) and node.value.id == "flag_set":
                if not any(_inside(node, o, parents) for o in outer):
                    outer.append(node)  # type: ignore[arg-type]
        if not outer:
            return source
        for t in outer:
            if isinstance(t, ast.Subscript):
                e.replace(t, e.text(t.slice))
            else:
                text = _call_rewrite(e, t)
                assert text is not None
                e.replace(t, text)
        source = e.apply()


def _inside(node: ast.AST, other: ast.AST, parents: dict[ast.AST, ast.AST]) -> bool:
    p = parents.get(node)
    while p is not None:
        if p is other:
            return True
        p = parents.get(p)
    return False


# ---- methods (type-guided) ----
FLAG_METHODS = {"test", "set", "reset", "toggle", "any", "none", "copy", "intersects", "flags", "set_word",
                "test_bit", "set_bit", "toggle_bit", "family"}  # fmt: skip
MESSAGE = re.compile(r'Cannot access attribute "(\w+)" for class "(\w+)"')


def _assignable(node: ast.expr) -> bool:
    return isinstance(node, (ast.Name, ast.Attribute, ast.Subscript))


def methods(report: dict[str, object]) -> int:
    by_file: dict[str, list[tuple[int, int, str]]] = {}
    for d in report.get("generalDiagnostics", []):  # type: ignore[union-attr]
        m = MESSAGE.search(d["message"])  # type: ignore[index]
        if not m or m.group(1) not in FLAG_METHODS or m.group(2) not in NEW_CLASSES | {"GameFlag"}:
            continue
        r = d["range"]["start"]  # type: ignore[index]
        by_file.setdefault(d["file"], []).append((r["line"] + 1, r["character"], m.group(1)))  # type: ignore[index]
    total = 0
    for path, spots in sorted(by_file.items()):
        source = Path(path).read_text(encoding="utf-8")
        tree = ast.parse(source)
        parents = _parents(tree)
        e = Edits(source)
        wanted = {(ln, col) for ln, col, _ in spots}
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Attribute) and (node.end_lineno, node.end_col_offset - len(node.attr)) in wanted):
                continue
            call = parents.get(node)
            recv = node.value
            r = e.text(recv)
            attr = node.attr
            if attr == "family":
                e.replace(node, f"type({r})")
                total += 1
                continue
            if not (isinstance(call, ast.Call) and call.func is node):
                print(f"{path}:{node.lineno}: {attr} not called; by hand")
                continue
            args = [e.text(x) for x in call.args]
            stmt = parents.get(call)
            mutators = {
                "set": lambda: f"{r} |= {args[0]}" if len(args) == 1 else f"{r} = {r}.with_flag({args[0]}, {args[1]})",
                "reset": lambda: f"{r} &= ~{args[0]}",
                "toggle": lambda: f"{r} ^= {args[0]}",
                "set_word": lambda: f"{r} = {r}.with_word({args[0]}, {args[1]})",
                "set_bit": lambda: f"{r} = {r}.with_bit({', '.join(args)})",
                "toggle_bit": lambda: f"{r} = {r}.toggled_bit({args[0]})",
            }
            if attr in mutators:
                if not isinstance(stmt, ast.Expr):
                    print(f"{path}:{node.lineno}: {attr} used as a value; by hand")
                    continue
                if not _assignable(recv):
                    print(f"{path}:{node.lineno}: {attr} on {r!r}, which can't be assigned; by hand")
                    continue
                if isinstance(recv, ast.Name):
                    print(f"{path}:{node.lineno}: {attr} on the name {r!r}: check it's assigned back")
                e.replace(stmt, mutators[attr]())
                total += 1
                continue
            compare = ast.Compare(left=ast.Constant(0), ops=[ast.In()], comparators=[ast.Constant(0)])
            called = ast.Call(func=ast.Name("f"), args=[], keywords=[])
            negated = ast.UnaryOp(op=ast.Not(), operand=ast.Constant(0))
            values: dict[str, tuple[str, ast.expr]] = {
                "test": (f"{args[0] if args else ''} in {r}", compare),
                "test_bit": (f"{r}.has_bit({', '.join(args)})", called),
                "any": (f"bool({r})", called),
                "none": (f"not {r}", negated),
                "copy": (r, recv),
                "intersects": (f"bool({r} & {args[0] if args else ''})", called),
                "flags": (f"iter({r})", called),
            }
            text, shape = values[attr]
            if attr == "test" and prec(call.args[0]) <= 4:
                text = f"({args[0]}) in {r}"
            if needs_parens(shape, call, parents.get(call)):
                text = f"({text})"
            e.replace(call, text)
            total += 1
        Path(path).write_text(e.apply(), encoding="utf-8")
    print(f"{total} rewritten")
    return 0


# ---- helpers: the per-family functions to the generic trio (dbat.entities.flags) ----
# name -> (trio function, how many leading arguments to drop: the world the old one took and didn't need)
HELPERS: dict[str, tuple[str, int]] = {
    "char_aff_flagged": ("has_flag", 0), "char_aff_set": ("set_flag", 0), "char_aff_toggle": ("toggle_flag", 0),
    "char_adm_flagged": ("has_flag", 0), "char_adm_set": ("set_flag", 0),
    "char_plr_flagged": ("has_flag", 0), "char_plr_set": ("set_flag", 0), "char_plr_toggle": ("toggle_flag", 0),
    "char_prf_flagged": ("has_flag", 1), "char_prf_set": ("set_flag", 1), "char_prf_toggle": ("toggle_flag", 1),
    "char_mob_flagged": ("has_flag", 0), "char_mob_set": ("set_flag", 0),
    "obj_aff_flagged": ("has_flag", 0), "obj_aff_set": ("set_flag", 0),
    "obj_extra_flagged": ("has_flag", 0), "obj_extra_set": ("set_flag", 0), "obj_extra_toggle": ("toggle_flag", 0),
    "obj_wear_flagged": ("has_flag", 0), "obj_wear_set": ("set_flag", 0), "obj_wear_toggle": ("toggle_flag", 0),
    "obj_val_flagged": ("has_flag", 0),
    "room_exit_flagged": ("has_flag", 0),
    "zone_flagged": ("has_flag", 1),
}  # fmt: skip


def helpers(source: str) -> str:
    tree = ast.parse(source)
    e = Edits(source)
    used: set[str] = set()
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)):
            continue
        name = node.func.id
        args = [e.text(a) for a in node.args]
        if name in HELPERS and not node.keywords:
            fn, drop = HELPERS[name]
            e.replace(node, f"{fn}({', '.join(args[drop:])})")
            used.add(fn)
        elif name == "room_flagged" and len(args) == 3 and not node.keywords:
            e.replace(node, f"has_flag(room_of({args[0]}, {args[1]}), {args[2]})")
            used |= {"has_flag", "room_of"}
    if not used:
        return source
    out = e.apply()
    lines = [f"from dbat.entities.flags import {', '.join(sorted(used - {'room_of'}))}"]
    if "room_of" in used and not re.search(r"^\s*(from dbat\.entities\.room_utils import .*\broom_of\b|def room_of)", out, re.M):
        lines.append("from dbat.entities.room_utils import room_of")
    # after the module's own imports: the first line that isn't a docstring, a comment or an import
    m = re.search(r"^from __future__ import annotations\n", out, re.M)
    at = m.end() if m else 0
    return out[:at] + "\n" + "\n".join(lines) + "\n" + out[at:]


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__, file=sys.stderr)
        return 2
    if argv[0] == "methods":
        return methods(json.load(sys.stdin))
    fn = {"rename": rename, "calls": calls, "helpers": helpers}[argv[0]]
    changed = 0
    for name in argv[1:]:
        p = Path(name)
        old = p.read_text(encoding="utf-8")
        new = fn(old)
        if new != old:
            ast.parse(new)
            p.write_text(new, encoding="utf-8")
            changed += 1
    print(f"{changed} files changed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

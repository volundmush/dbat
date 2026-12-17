"""G1 of the DgScripts plan (PORT_HISTORY.md §8.9): dbat.dg's modules moved to their new names (two pairs merged),
its classes renamed, and the functions that stay module-level renamed, by tools/g_renames.py.

    py/.venv/bin/python tools/g1_rename.py

Classes and functions are renamed through the AST, only where the name is the dg one: imported from a dg module,
or a module-level name in its own module, and not bound in the function using it (a local `line` stays a local).
"""

from __future__ import annotations

import ast
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import g_renames as R  # noqa: E402
from races_codemod import Edits  # noqa: E402

PY = Path(os.environ.get("DBAT_PY", Path(__file__).resolve().parent.parent / "py"))
DG = PY / "src" / "dbat" / "dg"

# old module -> new (dotted, under dbat.dg); the commands go to commands/ by kind until G4 groups them by theme,
# fields.py stays until G6 splits it
MOVES = {
    "dg_comm": "messages", "dg_db_scripts": "triggers", "dg_eval": "expressions", "expr": "expressions",
    "dg_event": "scheduler", "dg_find": "uids", "dg_handler": "scripts", "dg_lookup": "registry",
    "dg_misc": "effects", "dg_mobcmd": "commands.mob", "dg_objcmd": "commands.object", "dg_wldcmd": "commands.room",
    "dg_olc": "olc", "dg_scripts": "language", "dg_triggers": "events", "dg_variables": "variables",
    "vars": "variables", "dg_wizcmd": "wizard", "run": "interpreter", "errors": "diagnostics",
}  # fmt: skip
MERGES = {"expressions": ("expr", "dg_eval"), "variables": ("vars", "dg_variables")}
DOCS = {
    "expressions": '"""Expressions and templates (PORT_HISTORY.md §8.9): compiled once from a script\'s text, as\n'
    "libs/dbat/src/dg/expr.cpp, and evaluated, as dg_eval.cpp.\n\n",
    "variables": '"""Script variables (PORT_HISTORY.md §8.9): the store of named values, each with its context (as\n'
    "libs/dbat/src/dg/vars.cpp), and %variable% substitution (as dg_variables.cpp).\n\n",
}


def files() -> list[Path]:
    return sorted([*(PY / "src").rglob("*.py"), *(PY / "tests").rglob("*.py")])


def _split(src: str) -> tuple[str, list[str], str, list[str]]:
    """A module's docstring, its top imports (as lines), the rest, and its __all__ names."""
    tree = ast.parse(src)
    lines = src.splitlines(keepends=True)
    body = tree.body
    doc = ""
    i = 0
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
        doc = ast.get_source_segment(src, body[0]) or ""
        i = 1
    imports: list[str] = []
    while i < len(body) and isinstance(body[i], ast.Import | ast.ImportFrom):
        n = body[i]
        if not (isinstance(n, ast.ImportFrom) and n.module == "__future__"):
            imports.append("".join(lines[n.lineno - 1 : n.end_lineno]))
        i += 1
    rest_start = body[i].lineno - 1 if i < len(body) else len(lines)
    # a comment just before the first statement belongs to it
    while rest_start > 0 and lines[rest_start - 1].lstrip().startswith("#"):
        rest_start -= 1
    rest_lines = lines[rest_start:]
    all_names: list[str] = []
    out: list[str] = []
    skip_until = -1
    for n in body[i:]:
        if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "__all__" for t in n.targets):
            assert isinstance(n.value, ast.List)
            all_names = [e.value for e in n.value.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
            skip_until = (n.lineno - 1 - rest_start, (n.end_lineno or n.lineno) - rest_start)
    if skip_until != -1:
        a, b = skip_until  # type: ignore[misc]
        rest_lines = rest_lines[:a] + rest_lines[b:]
    out = rest_lines
    return doc, imports, "".join(out), all_names


def merge(new: str, parts: tuple[str, str]) -> None:
    a, b = (DG / f"{p}.py" for p in parts)
    da, ia, ra, aa = _split(a.read_text())
    db, ib, rb, ab = _split(b.read_text())
    imports = [x for x in [*ia, *ib] if not re.search(rf"dbat\.dg\.({parts[0]}|{parts[1]})\b", x)]
    text = (
        DOCS[new] + "The two parts follow in that order.\"\"\"\n\nfrom __future__ import annotations\n\n"
        + "".join(dict.fromkeys(imports))
        + "\n__all__ = [" + ", ".join(f'"{n}"' for n in sorted(set(aa) | set(ab))) + "]\n\n\n"
        + ra.strip("\n") + "\n\n\n" + rb.strip("\n") + "\n"
    )  # fmt: skip
    (DG / f"{new}.py").write_text(text)
    a.unlink()
    b.unlink()


def move_files() -> None:
    (DG / "commands").mkdir(exist_ok=True)
    (DG / "commands" / "__init__.py").write_text(
        '"""The script commands of mobs, objects and rooms (msend, osend, wsend ...): one module per kind until G4\n'
        'groups them by what they do (PORT_HISTORY.md §8.9)."""\n'
    )
    for new, parts in MERGES.items():
        merge(new, parts)
    for old, new in MOVES.items():
        if new in MERGES:
            continue
        src = DG / f"{old}.py"
        dst = DG / (new.replace(".", "/") + ".py")
        subprocess.run(["git", "mv", str(src), str(dst)], check=True, cwd=PY)


def rewrite_imports() -> None:
    """dbat.dg.<old> -> dbat.dg.<new>, in import statements, dotted references and docstrings."""
    pattern = re.compile(r"\bdbat\.dg\.(" + "|".join(sorted(MOVES, key=len, reverse=True)) + r")\b")
    for p in files():
        s = p.read_text()
        t = pattern.sub(lambda m: "dbat.dg." + MOVES[m.group(1)], s)

        # from dbat.dg import <old> [as x]
        def from_dg(m: re.Match[str]) -> str:
            names = []
            for part in m.group(1).split(","):
                part = part.strip()
                if not part:
                    continue
                name, _, alias = part.partition(" as ")
                name, alias = name.strip(), alias.strip()
                new = MOVES.get(name)
                if new is None:
                    names.append(part)
                elif "." in new:  # commands.mob: imported as a module
                    return f"import dbat.dg.{new} as {alias or name}"
                else:
                    names.append(f"{new} as {alias}" if alias else (f"{new} as {name}" if new != name else new))
            return "from dbat.dg import " + ", ".join(names)

        t = re.sub(r"from dbat\.dg import ([a-z_, ]+(?: as [a-z_]+)?)(?=\s*(?:#|$))", from_dg, t, flags=re.M)
        if t != s:
            p.write_text(t)


def _module_of(p: Path) -> str:
    base = PY / "src" if p.is_relative_to(PY / "src") else PY
    rel = p.relative_to(base).with_suffix("")
    return ".".join(rel.parts).removesuffix(".__init__")


def rename_names(table: dict[str, str], defined_in: set[str]) -> None:
    """Each name of table (old -> new) renamed where it is the dg one: imported from a dbat.dg module, or a
    module-level definition of a module of defined_in; not where a function binds it as its own."""
    for p in files():
        src = p.read_text()
        tree = ast.parse(src)
        mod = _module_of(p)
        here = {n.name for n in tree.body if isinstance(n, ast.FunctionDef | ast.ClassDef)} if mod in defined_in else set()
        imported = {a.asname or a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)
                    and (n.module or "").startswith("dbat.dg") for a in n.names if not a.asname}  # fmt: skip
        imported |= {a.asname or a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)
                     and n.module == "dbat.structs" for a in n.names if not a.asname}  # fmt: skip
        names = {k for k in table if k in here or k in imported}
        if not names:
            continue
        e = Edits(src)
        # names bound locally in each function (parameters, assignments, loops, comprehensions)
        local: dict[int, set[str]] = {}

        def visit(node: ast.AST, bound: frozenset[str]) -> None:
            if isinstance(node, ast.FunctionDef | ast.Lambda):
                args = node.args
                own = {a.arg for a in [*args.posonlyargs, *args.args, *args.kwonlyargs]}
                own |= {a.arg for a in (args.vararg, args.kwarg) if a is not None}
                for n in ast.walk(node):
                    if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                        own.add(n.id)
                bound = bound | own
                if isinstance(node, ast.FunctionDef):
                    for d in node.decorator_list:
                        visit(d, bound - own)
                    for a in [*node.args.args, *node.args.kwonlyargs]:
                        if a.annotation is not None:
                            visit(a.annotation, bound - own)
                    if node.returns is not None:
                        visit(node.returns, bound - own)
                    for st in node.body:
                        visit(st, bound)
                    return
            if isinstance(node, ast.Name) and node.id in names and node.id not in bound and isinstance(node.ctx, ast.Load):
                local[id(node)] = set()
                e.replace(node, table[node.id])
                return
            if isinstance(node, ast.alias):
                return
            for c in ast.iter_child_nodes(node):
                visit(c, bound)

        for n in tree.body:
            if isinstance(n, ast.ClassDef) and n.name in names and mod in defined_in:
                # the class line itself
                line = src.splitlines()[n.lineno - 1]
                col = line.index("class " + n.name) + len("class ")
                start = sum(len(x) for x in src.splitlines(keepends=True)[: n.lineno - 1]) + col
                e.edits.append((start, start + len(n.name), table[n.name]))
            if isinstance(n, ast.FunctionDef) and n.name in names and mod in defined_in:
                line = src.splitlines()[n.lineno - 1]
                col = line.index("def " + n.name) + len("def ")
                start = sum(len(x) for x in src.splitlines(keepends=True)[: n.lineno - 1]) + col
                e.edits.append((start, start + len(n.name), table[n.name]))
            visit(n, frozenset())
        # the names in import lists (from a dg module or structs), wherever they are and however indented
        for n in ast.walk(tree):
            if isinstance(n, ast.ImportFrom) and ((n.module or "").startswith("dbat.dg") or n.module == "dbat.structs"):
                for a in n.names:
                    if a.name in names:
                        e.replace(a, table[a.name] + (f" as {a.asname}" if a.asname else ""))
        out = e.apply()
        # the import lists and __all__ entries
        if mod in defined_in:  # __all__ only (a quoted name elsewhere may be log text, which stays)
            t2 = ast.parse(out)
            for n in t2.body:
                if isinstance(n, ast.Assign) and any(isinstance(x, ast.Name) and x.id == "__all__" for x in n.targets):
                    assert isinstance(n.value, ast.List)
                    names_all = [table.get(x.value, x.value) for x in n.value.elts if isinstance(x, ast.Constant)]
                    e2 = Edits(out)
                    e2.replace(n.value, "[" + ", ".join(f'"{x}"' for x in sorted(names_all)) + "]")
                    out = e2.apply()
                    break
        if out != src:
            p.write_text(out)


def rename_through_aliases(table: dict[str, str]) -> None:
    """`from dbat.dg import <old> as X` (any alias), and X.<old name> through a dg module's alias."""
    for p in files():
        s = p.read_text()
        s2 = re.sub(
            r"from dbat\.dg import (\w+) as (\w+)",
            lambda m: m.group(0) if m.group(1) not in MOVES
            else f"import dbat.dg.{MOVES[m.group(1)]} as {m.group(2)}" if "." in MOVES[m.group(1)]
            else f"from dbat.dg import {MOVES[m.group(1)]} as {m.group(2)}",
            s,
        )
        tree = ast.parse(s2)
        aliases = {a.asname or a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module == "dbat.dg"
                   for a in n.names}  # fmt: skip
        aliases |= {a.asname for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names
                    if a.name.startswith("dbat.dg.") and a.asname}  # fmt: skip
        e = Edits(s2)
        for n in ast.walk(tree):
            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in aliases and n.attr in table:
                e.replace(n, f"{n.value.id}.{table[n.attr]}")
        out = e.apply()
        if out != s:
            p.write_text(out)


def main() -> None:
    if (DG / "dg_comm.py").exists():  # not moved yet (a rerun after a failure goes on from the renames)
        move_files()
        rewrite_imports()
    dg_modules = {_module_of(p) for p in DG.rglob("*.py")}
    classes = {k: v for k, v in R.CLASSES.items() if v not in ("None",) and k != v}
    # the structs-defined ones come in G2/G3/G6 with their redesign
    for k in ("script_data", "script_memory", "trig_index_data", "Trigger", "event", "queue", "q_element",
              "dg_run_ctx"):  # fmt: skip
        classes.pop(k, None)
    rename_names(classes, dg_modules)
    functions = {}
    for old, new in R.FUNCTIONS.items():
        mod, _, name = new.partition(".")
        if not name or "(" in new or " " in new or mod[0].isupper() or mod in ("owner", "world"):
            continue  # a method or a component's: its stage's
        if name != old:
            functions[old] = name
    rename_names(functions, dg_modules)
    rename_through_aliases({**classes, **functions})
    subprocess.run([sys.executable, "-m", "ruff", "check", "--fix", "-q", "--select", "I,F401", "src", "tests"], cwd=PY)
    subprocess.run([sys.executable, "-m", "ruff", "format", "-q", "src", "tests"], cwd=PY)


if __name__ == "__main__":
    main()

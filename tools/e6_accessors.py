"""E6 (PORT_HISTORY.md §8.8): the last uses of entities/accessors.py rewritten, so the module can go.

    py/.venv/bin/python tools/e6_accessors.py

A plain accessor (one field read or written) called becomes the field; passed as a value, field_paths.getter() or
setter() of its path; written inside an expression (a lambda), set_path(). The ones with logic become what EXPLICIT
says. Whatever can't be done so is listed.
"""

from __future__ import annotations

import ast
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from races_codemod import Edits  # noqa: E402

PY = Path(os.environ.get("DBAT_PY", Path(__file__).resolve().parent.parent / "py"))
SRC = PY / "src" / "dbat"
ACCESSORS = SRC / "entities/accessors.py"
MODULE = "dbat.entities.accessors"

# name -> (call template over the arguments, is it a statement (an assignment))
EXPLICIT = {
    "char_by_id": ("{0}.characters.find({1})", False),
    "obj_by_id": ("{0}.objects.find({1})", False),
    "ps_of": ("{1}.player_data({2})", False),
    "ps_or_log": ("{0}.player_data({1})", False),
    "char_get_conditions": ("{1}.condition({2})", False),
    "char_set_conditions": ("{1}.set_condition({2}, {3})", False),
    "char_set_racial_pref": ("{1}.set_racial_preference({2})", False),
    "char_get_overf": ("{0}.overf", False),
    "char_set_overf": ("{0}.overf = bool({1})", True),
    "zone_get_min_level": ("{1}.min_level", False),
    "zone_get_max_level": ("{1}.max_level", False),
}


def _plain(e: ast.AST) -> bool:
    return all(isinstance(n, ast.Name | ast.Attribute | ast.Subscript | ast.Constant | ast.Load | ast.Store) for n in ast.walk(e))


def plain_accessors() -> dict[str, tuple[str, list[str], str]]:
    """name -> (get or set, parameters, the field expression over them, as `{param}`)."""
    out: dict[str, tuple[str, list[str], str]] = {}
    for f in ast.parse(ACCESSORS.read_text()).body:
        if not isinstance(f, ast.FunctionDef) or f.name in EXPLICIT:
            continue
        params = [a.arg for a in f.args.args]
        body = [s for s in f.body if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))]
        if len(body) != 1:
            continue
        s = body[0]
        if isinstance(s, ast.Return) and isinstance(s.value, ast.Attribute | ast.Subscript) and _plain(s.value):
            expr, kind = s.value, "get"
        elif (isinstance(s, ast.Assign) and isinstance(s.targets[0], ast.Attribute | ast.Subscript) and _plain(s.targets[0])
              and isinstance(s.value, ast.Name) and s.value.id == params[-1]):  # fmt: skip
            expr, kind = s.targets[0], "set"
        else:
            continue
        tmpl = ast.parse(ast.unparse(expr), mode="eval").body
        for n in ast.walk(tmpl):
            if isinstance(n, ast.Name):
                n.id = "{" + n.id + "}"
        out[f.name] = (kind, params, ast.unparse(tmpl))
    return out


def main() -> None:
    plain = plain_accessors()
    names = set(plain) | set(EXPLICIT)
    left: list[str] = []
    for p in sorted([*SRC.rglob("*.py"), *(PY / "tests").rglob("*.py")]):
        if p in (ACCESSORS, SRC / "harness/legacy_api.py"):
            continue
        source = p.read_text()
        tree = ast.parse(source)
        imported = {a.asname or a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module == MODULE
                    for a in n.names}  # fmt: skip
        aliases = {a.asname or a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module == "dbat.entities"
                   for a in n.names if a.name == "accessors"}  # fmt: skip
        known = imported & names
        if not known and not aliases:
            continue
        parents: dict[ast.AST, ast.AST] = {}
        for n in ast.walk(tree):
            for c in ast.iter_child_nodes(n):
                parents[c] = n
        e = Edits(source)
        need_paths: set[str] = set()
        for n in ast.walk(tree):
            if isinstance(n, ast.Name) and n.id in known:
                name = n.id
            elif isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in aliases and n.attr in names:
                name = n.attr
            else:
                continue
            par = parents.get(n)
            if isinstance(par, ast.alias | ast.ImportFrom):
                continue
            where = f"{p.relative_to(PY)}:{n.lineno} {name}"
            call = par if isinstance(par, ast.Call) and par.func is n else None
            if call is not None and (call.keywords or any(isinstance(a, ast.Starred) for a in call.args)):
                left.append(f"{where}: unusual arguments")
                continue
            if name in EXPLICIT:
                tmpl, stmt = EXPLICIT[name]
                if call is None:
                    left.append(f"{where}: used as a value")
                    continue
                if stmt and not isinstance(parents.get(call), ast.Expr):
                    left.append(f"{where}: a setter in an expression")
                    continue
                out = tmpl
                for i, a in enumerate(call.args):
                    t = e.text(a)
                    out = out.replace(f"{{{i}}}", t if isinstance(a, ast.Name | ast.Attribute | ast.Call | ast.Subscript | ast.Constant) or not out.startswith(f"{{{i}}}.") else f"({t})")
                e.replace(call, out)
                continue
            kind, params, tmpl = plain[name]
            receiver = params[0] if params[0] != "g" else params[1]
            index_params = [q for q in params if q not in ("g", receiver) and (kind == "get" or q != params[-1])]
            if call is None:  # passed as a value: a getter or setter of its path
                if index_params:
                    left.append(f"{where}: an indexed accessor used as a value")
                    continue
                path = tmpl.replace("{" + receiver + "}.", "", 1)
                e.replace(n, f'{"getter" if kind == "get" else "setter"}("{path}")')
                need_paths.add("getter" if kind == "get" else "setter")
                continue
            args = dict(zip(params, call.args, strict=False))
            if "g" in args and not _plain(args["g"]):
                left.append(f"{where}: the world argument does something")
                continue
            expr = tmpl
            for q, a in args.items():
                t = e.text(a)
                if q == receiver and not isinstance(a, ast.Name | ast.Attribute | ast.Call | ast.Subscript):
                    t = f"({t})"
                expr = expr.replace("{" + q + "}", t)
            if kind == "get":
                e.replace(call, expr)
            elif isinstance(parents.get(call), ast.Expr):
                e.replace(call, f"{expr} = {e.text(args[params[-1]])}")
            else:  # a write inside an expression: set_path
                if index_params and not all(isinstance(args[q], ast.Constant) for q in index_params):
                    left.append(f"{where}: an indexed write in an expression")
                    continue
                path = tmpl.replace("{" + receiver + "}.", "", 1)
                for q in index_params:
                    path = path.replace("{" + q + "}", e.text(args[q]))
                e.replace(call, f'set_path({e.text(args[receiver])}, "{path}", {e.text(args[params[-1]])})')
                need_paths.add("set_path")
        out = e.apply()
        if need_paths:
            out = out.replace(
                "from __future__ import annotations\n",
                f"from __future__ import annotations\n\nfrom dbat.entities.field_paths import {', '.join(sorted(need_paths))}\n",
                1,
            )
        if out != source:
            p.write_text(out)
    print("left for a hand:", *sorted(set(left)), sep="\n  ")
    subprocess.run([sys.executable, "-m", "ruff", "check", "--fix", "-q", "--select", "I,F401", "src", "tests"], cwd=PY)
    subprocess.run([sys.executable, "-m", "ruff", "format", "-q", "src", "tests"], cwd=PY)


if __name__ == "__main__":
    main()

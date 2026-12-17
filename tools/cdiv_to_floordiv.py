#!/usr/bin/env python3
"""Rewrites cdiv(a, b) as a // b and cmod(a, b) as a % b in Python files (the C-math removal, PORT_HISTORY.md):

    tools/cdiv_to_floordiv.py [--ops NAME=OP,...] FILE...

--ops maps other two-argument helpers to an operator (* / // %): long_double_times=* turns long_double_times(a, m)
into a * m.

Parentheses go where precedence needs them, and nowhere else: around an operand that binds looser than // (or as
loosely, on the right), and around the result where its parent binds tighter (x * cdiv(a, b) is x * (a // b)). Each
file is checked before it is written: it must parse to exactly the tree the old one gives with each call turned into
the operator, so a misplaced parenthesis can't slip through. The imports left unused are for ruff --fix to take out.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

OPS: dict[str, type[ast.operator]] = {"cdiv": ast.FloorDiv, "cmod": ast.Mod}
MUL = 11  # the precedence of *, /, //, % and @

_BINOP = {
    ast.BitOr: 5, ast.BitXor: 6, ast.BitAnd: 7, ast.LShift: 8, ast.RShift: 8, ast.Add: 9, ast.Sub: 9,
    ast.Mult: MUL, ast.Div: MUL, ast.FloorDiv: MUL, ast.Mod: MUL, ast.MatMult: MUL, ast.Pow: 13,
}  # fmt: skip


def prec(node: ast.AST) -> int:
    """How tightly an expression binds (higher is tighter), for deciding parentheses."""
    if isinstance(node, (ast.NamedExpr, ast.Lambda)):
        return 0
    if isinstance(node, ast.IfExp):
        return 1
    if isinstance(node, ast.BoolOp):
        return 2 if isinstance(node.op, ast.Or) else 3
    if isinstance(node, ast.UnaryOp):
        return 4 if isinstance(node.op, ast.Not) else 12
    if isinstance(node, ast.Compare):
        return 4
    if isinstance(node, ast.BinOp):
        return _BINOP[type(node.op)]
    if isinstance(node, ast.Await):
        return 14
    return 15


def target(node: ast.AST) -> str | None:
    """The helper a call is (cdiv or cmod, two positional arguments), or None."""
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in OPS
        and len(node.args) == 2
        and not node.keywords
        and not any(isinstance(a, ast.Starred) for a in node.args)
    ):
        return node.func.id
    return None


def needs_parens(node: ast.Call, parent: ast.AST | None) -> bool:
    """Whether `a // b`, put where node is, needs parentheses to stay one operand of parent."""
    if isinstance(parent, ast.BinOp):
        p = _BINOP[type(parent.op)]
        return p > MUL or (p == MUL and parent.right is node)
    if isinstance(parent, ast.UnaryOp):
        return not isinstance(parent.op, ast.Not)
    if isinstance(parent, (ast.Attribute, ast.Await)):
        return True
    if isinstance(parent, ast.Subscript) and parent.value is node:
        return True
    return isinstance(parent, ast.Call) and parent.func is node


class _ToOperator(ast.NodeTransformer):
    """The old tree with each call turned into the operator: what the new file must parse to."""

    def visit_Call(self, node: ast.Call) -> ast.AST:
        self.generic_visit(node)
        name = target(node)
        if name is None:
            return node
        return ast.BinOp(left=node.args[0], op=OPS[name](), right=node.args[1])


def rewrite_once(source: str) -> tuple[str, int]:
    """One pass: every call not inside another one rewritten. The new source, and how many were."""
    tree = ast.parse(source)
    parents: dict[ast.AST, ast.AST] = {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            parents[child] = node
    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and target(n)]
    outer = []
    for c in calls:
        p = parents.get(c)
        while p is not None and not (isinstance(p, ast.Call) and target(p)):
            p = parents.get(p)
        if p is None:
            outer.append(c)
    lines = source.splitlines(keepends=True)
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line))

    def pos(lineno: int, col: int) -> int:
        return offsets[lineno - 1] + len(lines[lineno - 1].encode()[:col].decode())

    edits: list[tuple[int, int, str]] = []
    for c in outer:
        name = target(c)
        assert name is not None
        a, b = c.args
        left = ast.get_source_segment(source, a) or ""
        right = ast.get_source_segment(source, b) or ""
        if prec(a) < MUL:
            left = f"({left})"
        if prec(b) <= MUL:
            right = f"({right})"
        op = {v: k for k, v in _OPERATORS.items()}[OPS[name]]
        text = f"{left} {op} {right}"
        if needs_parens(c, parents.get(c)) or "\n" in text:
            text = f"({text})"
        assert c.end_lineno is not None and c.end_col_offset is not None
        edits.append((pos(c.lineno, c.col_offset), pos(c.end_lineno, c.end_col_offset), text))
    for start, end, text in sorted(edits, reverse=True):
        source = source[:start] + text + source[end:]
    return source, len(edits)


def rewrite(path: Path) -> int:
    old = path.read_text(encoding="utf-8")
    new, total = old, 0
    while True:
        new, n = rewrite_once(new)
        total += n
        if n == 0:
            break
    if total == 0:
        return 0
    expected = ast.dump(_ToOperator().visit(ast.parse(old)))
    if ast.dump(ast.parse(new)) != expected:
        raise SystemExit(f"{path}: the rewritten file doesn't parse to the same expressions; left unchanged")
    path.write_text(new, encoding="utf-8")
    return total


_OPERATORS: dict[str, type[ast.operator]] = {"*": ast.Mult, "/": ast.Div, "//": ast.FloorDiv, "%": ast.Mod}


def main(argv: list[str]) -> int:
    if argv[:1] == ["--ops"]:
        OPS.clear()
        for pair in argv[1].split(","):
            name, op = pair.split("=")
            OPS[name] = _OPERATORS[op]
        argv = argv[2:]
    total = 0
    for name in argv:
        n = rewrite(Path(name))
        if n:
            print(f"{name}: {n}")
        total += n
    print(f"{total} rewritten")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

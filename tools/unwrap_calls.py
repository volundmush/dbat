#!/usr/bin/env python3
"""Replaces each call of the named one-argument functions with its argument (the C-math removal, PORT_HISTORY.md
§8.4): int32(a + b) * 2 becomes (a + b) * 2.

    tools/unwrap_calls.py NAME[,NAME...] FILE...

Parentheses go only where the argument binds looser than its new place needs. Each file is checked before it is
written: it must parse to exactly the tree the old one gives with each call replaced by its argument. The imports left
unused are for ruff --fix to take out.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cdiv_to_floordiv import _BINOP, prec  # noqa: E402 (the same precedence table)


def is_target(node: ast.AST, names: set[str]) -> bool:
    return (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in names
        and len(node.args) == 1
        and not node.keywords
        and not isinstance(node.args[0], ast.Starred)
    )


def needs_parens(arg: ast.expr, node: ast.AST, parent: ast.AST | None) -> bool:
    """Whether arg, put where node (the call) is, needs parentheses to keep its place in parent."""
    p = prec(arg)
    if isinstance(parent, ast.BinOp):
        q = _BINOP[type(parent.op)]
        if isinstance(parent.op, ast.Pow):  # right-associative, and tighter than a unary minus on its left
            return p <= q if parent.left is node else p < 12
        return p < q or (p == q and parent.right is node)
    if isinstance(parent, ast.UnaryOp):
        return p < (4 if isinstance(parent.op, ast.Not) else 12)
    if isinstance(parent, ast.Compare):
        return p <= 4
    if isinstance(parent, ast.BoolOp):
        return p < (2 if isinstance(parent.op, ast.Or) else 3) + (0 if parent.values[0] is node else 1)
    if isinstance(parent, ast.IfExp):
        return p <= 1
    if isinstance(parent, (ast.Attribute, ast.Await)) or (isinstance(parent, ast.Call) and parent.func is node):
        return p < 15
    if isinstance(parent, ast.Subscript) and parent.value is node:
        return p < 15
    return p == 0  # a walrus or a lambda, anywhere else


class _Unwrap(ast.NodeTransformer):
    def __init__(self, names: set[str]) -> None:
        self.names = names

    def visit_Call(self, node: ast.Call) -> ast.AST:
        self.generic_visit(node)
        return node.args[0] if is_target(node, self.names) else node


def rewrite_once(source: str, names: set[str]) -> tuple[str, int]:
    tree = ast.parse(source)
    parents: dict[ast.AST, ast.AST] = {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            parents[child] = node
    outer = []
    for c in (n for n in ast.walk(tree) if is_target(n, names)):
        p = parents.get(c)
        while p is not None and not is_target(p, names):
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
        assert isinstance(c, ast.Call)
        arg = c.args[0]
        text = ast.get_source_segment(source, arg) or ""
        if needs_parens(arg, c, parents.get(c)) or ("\n" in text and prec(arg) < 15):
            text = f"({text})"
        assert c.end_lineno is not None and c.end_col_offset is not None
        edits.append((pos(c.lineno, c.col_offset), pos(c.end_lineno, c.end_col_offset), text))
    for start, end, text in sorted(edits, reverse=True):
        source = source[:start] + text + source[end:]
    return source, len(edits)


def rewrite(path: Path, names: set[str]) -> int:
    old = path.read_text(encoding="utf-8")
    new, total = old, 0
    while True:
        new, n = rewrite_once(new, names)
        total += n
        if n == 0:
            break
    if total == 0:
        return 0
    if ast.dump(ast.parse(new)) != ast.dump(_Unwrap(names).visit(ast.parse(old))):
        raise SystemExit(f"{path}: the rewritten file doesn't parse to the same expressions; left unchanged")
    path.write_text(new, encoding="utf-8")
    return total


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    names = set(argv[0].split(","))
    total = 0
    for name in argv[1:]:
        n = rewrite(Path(name), names)
        if n:
            print(f"{name}: {n}")
        total += n
    print(f"{total} unwrapped")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

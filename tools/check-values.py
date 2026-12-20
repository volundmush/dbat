#!/usr/bin/env python3
"""check-values.py [--list]: an object's values are read and written by name (py/src/dbat/item_values.py names each
for each item type, and dbat.consts has a VAL_* constant for each), never by a bare number: `obj.value[3]` says
nothing of what it is. This finds `<anything>.value[<a number>]` in the Python port (py/src/dbat) and fails if there
is one. --list prints each, as file:line.

The port uses `lazy from`, so run it with the port's own Python: `py/.venv/bin/python -P tools/check-values.py`.
"""
import ast
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'py', 'src', 'dbat')


def find(f, tree):
    out = []
    for n in ast.walk(tree):
        if (
            isinstance(n, ast.Subscript)
            and isinstance(n.value, ast.Attribute)
            and n.value.attr == 'value'
            and isinstance(n.slice, (ast.Constant, ast.UnaryOp))
        ):
            number = n.slice.operand if isinstance(n.slice, ast.UnaryOp) else n.slice
            if isinstance(number, ast.Constant) and isinstance(number.value, int):
                out.append((f, n.lineno))
    return out


def main():
    found = []
    for dirpath, _, files in os.walk(SRC):
        for name in files:
            if name.endswith('.py'):
                path = os.path.join(dirpath, name)
                found += find(os.path.relpath(path, ROOT), ast.parse(open(path, encoding='utf-8').read()))
    found.sort()
    if '--list' in sys.argv:
        for f, line in found:
            print(f'{f}:{line}')
    print(f'check-values: {len(found)} values read or written by a bare number')
    return 1 if found else 0


if __name__ == '__main__':
    sys.exit(main())

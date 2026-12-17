#!/usr/bin/env python3
"""check-net.py [--update] [--list]: the networking a player goes through is written as Python, not as the C++ it came
from (PORT_HISTORY.md §8.17). This counts, per file, what the rewrite takes away:

- anywhere in the port and its tests: a call to write_to_output( (a session sends with d.send()), the name descriptor_data (it is
  GameSession), the attribute .connected (it is .state), isinstance(... .sock, int) (the transport knows its handle), a
  con_state( row (states are registered menus), and the camelCase account functions (userLoad, userCreate,
  userDelete, userRead, fingerUser);
- in the networking's own files (net/ but platform.py, server.py and messages.py): a `noqa` comment, a module-level
  `... = range(N)` (states as numbers), and a class named in snake_case.

The port uses `lazy from`, so run it with the port's own Python: `py/.venv/bin/python -P tools/check-net.py`.
check-net.baseline holds each file's count, and this fails if a file has more than its baseline (or any, if it isn't
listed). After a change that removes some, run it with --update to lower the baseline. --list prints each one, as
file:line: what.
"""
import ast
import collections
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'py', 'src', 'dbat')
TESTS = os.path.join(ROOT, 'py', 'tests')
BASELINE = os.path.join(ROOT, 'tools', 'check-net.baseline')

NET_DIR = 'net/'
NOT_IN_SCOPE = ('net/platform.py', 'net/server.py', 'net/messages.py')
CAMEL = ('userLoad', 'userCreate', 'userDelete', 'userRead', 'fingerUser')
SNAKE = re.compile(r'^_?[a-z][a-z0-9_]*$')


def _in_scope(rel):
    return rel.startswith(NET_DIR) and rel not in NOT_IN_SCOPE


def _is_sock_int_check(n):
    """isinstance(<x>.sock, int)"""
    return isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == 'isinstance' \
        and len(n.args) == 2 and isinstance(n.args[0], ast.Attribute) and n.args[0].attr == 'sock' \
        and isinstance(n.args[1], ast.Name) and n.args[1].id == 'int'


def find(rel, text, tree):
    """(file, line, what) for each C-shaped thing"""
    f = os.path.join('py', 'src', 'dbat', rel)
    out = []
    for n in ast.walk(tree):
        line = getattr(n, 'lineno', 0)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ('write_to_output', 'con_state'):
            out.append((f, line, f'{n.func.id}('))
        elif _is_sock_int_check(n):
            out.append((f, line, 'isinstance(.sock, int)'))
        elif isinstance(n, ast.Attribute) and n.attr == 'connected':
            out.append((f, line, '.connected'))
        elif isinstance(n, ast.Name) and n.id == 'descriptor_data':
            out.append((f, line, 'descriptor_data'))
        elif isinstance(n, ast.Constant) and n.value == 'descriptor_data':
            out.append((f, line, '"descriptor_data"'))
        elif isinstance(n, ast.ClassDef) and n.name == 'descriptor_data':
            out.append((f, line, 'class descriptor_data'))
        elif isinstance(n, ast.FunctionDef) and n.name in CAMEL:
            out.append((f, line, f'def {n.name}'))
        elif isinstance(n, ast.Name) and n.id in CAMEL:
            out.append((f, line, n.id))
        elif isinstance(n, ast.alias) and (n.name in CAMEL or n.name == 'descriptor_data'):
            out.append((f, line, f'import {n.name}'))
    if _in_scope(rel):
        for n in ast.walk(tree):
            if isinstance(n, ast.ClassDef) and SNAKE.match(n.name) and n.name != 'descriptor_data':
                out.append((f, n.lineno, f'class {n.name}'))
        for n in tree.body:
            if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call) and isinstance(n.value.func, ast.Name) \
                    and n.value.func.id == 'range':
                out.append((f, n.lineno, 'states as range()'))
        for i, line in enumerate(text.split('\n'), 1):
            if re.search(r'#\s*(ruff:\s*)?noqa', line):
                out.append((f, i, 'noqa'))
    return out


def main():
    found = []
    for top in (SRC, TESTS):
        for dirpath, _, names in os.walk(top):
            for name in names:
                if name.endswith('.py'):
                    path = os.path.join(dirpath, name)
                    rel = os.path.relpath(path, SRC)  # the tests' as ../../tests/...
                    text = open(path, encoding='utf-8').read()
                    found += find(rel, text, ast.parse(text))
    found.sort()
    if '--list' in sys.argv:
        for f, line, what in found:
            print(f'{f}:{line}: {what}')
    per = collections.Counter(f for f, *_ in found)
    if '--update' in sys.argv:
        with open(BASELINE, 'w') as out:
            out.write("# check-net.py's counts: <C-shaped things in the networking, and its old names anywhere> "
                      "<file>. Lower it with tools/check-net.py --update.\n")
            for f in sorted(per):
                out.write(f'{per[f]} {f}\n')
        print(f'check-net: baseline updated, {sum(per.values())} in {len(per)} files')
        return 0
    base = {}
    if os.path.exists(BASELINE):
        for line in open(BASELINE):
            if line[:1].isdigit():
                n, f = line.split(maxsplit=1)
                base[f.strip()] = int(n)
    fail = False
    for f, n in sorted(per.items()):
        if n > base.get(f, 0):
            print(f'check-net: {f} has {n}, more than its baseline of {base.get(f, 0)}')
            fail = True
    print(f'check-net: {sum(per.values())} in {len(per)} files' + (' (over the baseline)' if fail else ''))
    return 1 if fail else 0


if __name__ == '__main__':
    sys.exit(main())

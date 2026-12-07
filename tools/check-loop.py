#!/usr/bin/env python3
"""check-loop.py [--update] [--list]: the main loop and the services its heartbeat runs are written as Python, not as
the C++ they came from (PYTHON_PORT.md §8.18). This counts, per file, what the rewrite takes away:

- anywhere in the port and its tests: the C++'s names for the services (wishSYS, clearMemory, Crash_*), defined,
  called or imported;
- in the loop's and the services' own files: a `noqa` comment, a `global` statement, a module-level `... = range(N)`
  (kinds as numbers), a class named in snake_case, and a function longer than 120 lines;
- in the heartbeat: an import from dbat.commands (a service still living with the commands).

The port uses `lazy from`, so run it with the port's own Python: `py/.venv/bin/python -P tools/check-loop.py`.
check-loop.baseline holds each file's count, and this fails if a file has more than its baseline (or any, if it isn't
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
BASELINE = os.path.join(ROOT, 'tools', 'check-loop.baseline')

# the loop's and the services' own files (new ones join as the stages make them)
SCOPE = (
    'loop/',
    'net/server.py',
    'net/game_loop.py',
    'net/poll_driver.py',
    'systems/local_limits.py',
    'systems/mobact.py',
    'systems/weather.py',
    'systems/zone_reset.py',
    'systems/rent.py',
    'systems/player_tick.py',
    'entities/zone.py',
)
HEARTBEAT = ('net/game_loop.py', 'loop/heartbeat.py')
OLD_NAMES = ('wishSYS', 'clearMemory')
OLD_PREFIX = re.compile(r'^Crash_')
SNAKE = re.compile(r'^_?[a-z][a-z0-9_]*$')
LONG = 120


def _old(name):
    return name in OLD_NAMES or bool(OLD_PREFIX.match(name))


def _in_scope(rel):
    return any(rel.startswith(s) for s in SCOPE)


def find(rel, text, tree):
    """(file, line, what) for each C-shaped thing"""
    f = os.path.join('py', 'src', 'dbat', rel)
    out = []
    for n in ast.walk(tree):
        line = getattr(n, 'lineno', 0)
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and _old(n.name):
            out.append((f, line, f'def {n.name}'))
        elif isinstance(n, ast.Name) and _old(n.id):
            out.append((f, line, n.id))
        elif isinstance(n, ast.Attribute) and _old(n.attr):
            out.append((f, line, f'.{n.attr}'))
        elif isinstance(n, ast.alias) and _old(n.name):
            out.append((f, line, f'import {n.name}'))
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and _old(n.value):
            out.append((f, line, f'"{n.value}"'))
    if _in_scope(rel):
        for n in ast.walk(tree):
            if isinstance(n, ast.ClassDef) and SNAKE.match(n.name):
                out.append((f, n.lineno, f'class {n.name}'))
            elif isinstance(n, ast.Global):
                out.append((f, n.lineno, 'global ' + ', '.join(n.names)))
            elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                length = (n.end_lineno or n.lineno) - n.lineno + 1
                if length > LONG:
                    out.append((f, n.lineno, f'{n.name}: {length} lines'))
        for n in tree.body:
            if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call) and isinstance(n.value.func, ast.Name) \
                    and n.value.func.id == 'range':
                out.append((f, n.lineno, 'kinds as range()'))
        for i, line in enumerate(text.split('\n'), 1):
            if re.search(r'#\s*(ruff:\s*)?noqa', line):
                out.append((f, i, 'noqa'))
    if rel in HEARTBEAT:
        for n in ast.walk(tree):
            if isinstance(n, ast.ImportFrom) and (n.module or '').startswith('dbat.commands'):
                out.append((f, n.lineno, f'service in {n.module}'))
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
            out.write("# check-loop.py's counts: <C-shaped things in the loop and its services, and their old names "
                      "anywhere> <file>. Lower it with tools/check-loop.py --update.\n")
            for f in sorted(per):
                out.write(f'{per[f]} {f}\n')
        print(f'check-loop: baseline updated, {sum(per.values())} in {len(per)} files')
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
            print(f'check-loop: {f} has {n}, more than its baseline of {base.get(f, 0)}')
            fail = True
    print(f'check-loop: {sum(per.values())} in {len(per)} files' + (' (over the baseline)' if fail else ''))
    return 1 if fail else 0


if __name__ == '__main__':
    sys.exit(main())

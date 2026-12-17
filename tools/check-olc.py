#!/usr/bin/env python3
"""check-olc.py [--update] [--list]: the OLC is written as Python, not as the C++ it came from (PORT_HISTORY.md §8.16).
This counts, per file, what the rewrite takes away:

- in the OLC's files (py/src/dbat/olc, dg/olc.py, commands/olc.py and chargen's stat editor in net/chargen.py):
  a write_to_output(d, ...) call in a class (an editor writes with self.send(); a function of the connection's own,
  send_editor_help(d) say, may write to it), a module-level `... = range(N)` (states as numbers), a `noqa: E501`
  comment, a use of `.asking` (the number of what an editor is asking), and a class named in snake_case;
- anywhere in the port: an import of the modules the rewrite deletes (dbat.olc.session, dbat.olc.oasis,
  dbat.olc.modify and dbat.olc.gen*).

The port uses `lazy from`, so run it with the port's own Python: `py/.venv/bin/python -P tools/check-olc.py`.
check-olc.baseline holds each file's count, and this fails if a file has more than its baseline (or any, if it isn't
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
BASELINE = os.path.join(ROOT, 'tools', 'check-olc.baseline')

OLC_FILES = ('dg/olc.py', 'commands/olc.py', 'net/chargen.py')
OLC_DIR = 'olc/'
CHARGEN_CLASSES = ('stat_points',)  # the only part of net/chargen.py that is the OLC's
DELETED = ('dbat.olc.session', 'dbat.olc.oasis', 'dbat.olc.modify', 'dbat.olc.gen')
SNAKE = re.compile(r'^_?[a-z][a-z0-9_]*$')


def _in_olc(rel):
    return rel.startswith(OLC_DIR) or rel in OLC_FILES


def _chargen_spans(tree):
    """The lines of chargen's stat editor"""
    return [(n.lineno, n.end_lineno) for n in tree.body if isinstance(n, ast.ClassDef) and n.name in CHARGEN_CLASSES]


def find(rel, text, tree):
    """(file, line, what) for each C-shaped thing in an OLC file, and each import of a deleted module anywhere"""
    f = os.path.join('py', 'src', 'dbat', rel)
    out = []
    for n in ast.walk(tree):
        module = None
        if isinstance(n, ast.ImportFrom) and n.module:
            module = n.module
        elif isinstance(n, ast.Import):
            module = next((a.name for a in n.names if a.name.startswith(DELETED)), None)
        if module and module.startswith(DELETED) and not rel.startswith(OLC_DIR):
            out.append((f, n.lineno, f'import from {module}'))
    if not _in_olc(rel):
        return out
    spans = _chargen_spans(tree) if rel == 'net/chargen.py' else None

    def counts(line):
        return spans is None or any(a <= line <= b for a, b in spans)

    in_classes = {id(c) for k in ast.walk(tree) if isinstance(k, ast.ClassDef) for c in ast.walk(k)}
    for n in ast.walk(tree):
        line = getattr(n, 'lineno', 0)
        if not counts(line):
            continue
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == 'write_to_output' \
                and n.args and isinstance(n.args[0], ast.Name) and n.args[0].id == 'd' and id(n) in in_classes:
            out.append((f, line, 'write_to_output(d, ...)'))
        elif isinstance(n, ast.Attribute) and n.attr == 'asking':
            out.append((f, line, '.asking'))
        elif isinstance(n, ast.ClassDef) and SNAKE.match(n.name):
            out.append((f, line, f'class {n.name}'))
    for n in tree.body:
        if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call) and isinstance(n.value.func, ast.Name) \
                and n.value.func.id == 'range' and counts(n.lineno):
            out.append((f, n.lineno, 'states as range()'))
    for i, line in enumerate(text.split('\n'), 1):
        if 'noqa: E501' in line and counts(i):
            out.append((f, i, 'noqa: E501'))
    return out


def main():
    found = []
    for dirpath, _, names in os.walk(SRC):
        for name in names:
            if name.endswith('.py'):
                path = os.path.join(dirpath, name)
                rel = os.path.relpath(path, SRC)
                if rel.startswith('harness'):
                    continue
                text = open(path, encoding='utf-8').read()
                found += find(rel, text, ast.parse(text))
    found.sort()
    if '--list' in sys.argv:
        for f, line, what in found:
            print(f'{f}:{line}: {what}')
    per = collections.Counter(f for f, *_ in found)
    if '--update' in sys.argv:
        with open(BASELINE, 'w') as out:
            out.write("# check-olc.py's counts: <C-shaped things in the OLC, and imports of the modules it deletes> "
                      "<file>. Lower it with tools/check-olc.py --update.\n")
            for f in sorted(per):
                out.write(f'{per[f]} {f}\n')
        print(f'check-olc: baseline updated, {sum(per.values())} in {len(per)} files')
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
            print(f'check-olc: {f} has {n}, more than its baseline of {base.get(f, 0)}')
            fail = True
    print(f'check-olc: {sum(per.values())} in {len(per)} files' + (' (over the baseline)' if fail else ''))
    return 1 if fail else 0


if __name__ == '__main__':
    sys.exit(main())

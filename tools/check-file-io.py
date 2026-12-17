#!/usr/bin/env python3
"""check-file-io.py [--update] [--list]: the game reaches its files only through dbat.storage (PORT_HISTORY.md §8.15).
This counts, per file of the Python port (py/src/dbat), the places that don't: an import from dbat.db, dbat.io or
dbat.legacy, and a direct file operation (open(), os.remove() and the like, shutil, os.path's checks, a path's
read_text() and the like). The file layers themselves are left out (dbat/legacy and dbat/storage), and the test
harness; and two modules that open what isn't the game's data: net/platform.py (the process's own descriptors, in
/proc) and util/log.py (the log).

The port uses `lazy from`, so run it with the port's own Python: `py/.venv/bin/python -P tools/check-file-io.py`.
check-file-io.baseline holds each file's count, and this fails if a file has more than its baseline (or any, if it
isn't listed). After a change that moves some, run it with --update to lower the baseline. --list prints each one,
as file:line: what.
"""
import ast
import collections
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'py', 'src', 'dbat')
BASELINE = os.path.join(ROOT, 'tools', 'check-file-io.baseline')

LAYERS = ('legacy', 'storage', 'harness')
INFRASTRUCTURE = ('net/platform.py', 'util/log.py')
MODULES = ('dbat.db', 'dbat.io', 'dbat.legacy')
OS_CALLS = {'remove', 'unlink', 'replace', 'rename', 'listdir', 'walk', 'makedirs', 'mkdir', 'scandir', 'stat',
            'rmdir', 'open', 'fsync', 'truncate'}
OS_PATH_CALLS = {'exists', 'isfile', 'isdir', 'getsize', 'lexists', 'getmtime'}
PATH_METHODS = {'read_text', 'write_text', 'read_bytes', 'write_bytes', 'iterdir', 'rglob', 'touch'}


def find(f, tree):
    """(file, line, what) for each import from the old or new file layers and each direct file operation"""
    out = []
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom) and n.module and n.module.startswith(MODULES):
            out.append((f, n.lineno, f'import from {n.module}'))
        elif isinstance(n, ast.Import):
            out += [(f, n.lineno, f'import {a.name}') for a in n.names if a.name.startswith(MODULES)]
        elif isinstance(n, ast.Call):
            fn = n.func
            if isinstance(fn, ast.Name) and fn.id == 'open':
                out.append((f, n.lineno, 'open()'))
            elif isinstance(fn, ast.Attribute):
                v = fn.value
                if isinstance(v, ast.Name) and v.id == 'os' and fn.attr in OS_CALLS:
                    out.append((f, n.lineno, f'os.{fn.attr}()'))
                elif isinstance(v, ast.Name) and v.id == 'shutil':
                    out.append((f, n.lineno, f'shutil.{fn.attr}()'))
                elif (isinstance(v, ast.Attribute) and isinstance(v.value, ast.Name) and v.value.id == 'os'
                      and v.attr == 'path' and fn.attr in OS_PATH_CALLS):
                    out.append((f, n.lineno, f'os.path.{fn.attr}()'))
                elif fn.attr in PATH_METHODS:
                    out.append((f, n.lineno, f'.{fn.attr}()'))
    return out


def main():
    found = []
    for dirpath, _, names in os.walk(SRC):
        rel = os.path.relpath(dirpath, SRC)
        if rel.split(os.sep)[0] in LAYERS:
            continue
        for name in names:
            if name.endswith('.py') and os.path.join(rel, name) not in INFRASTRUCTURE:
                path = os.path.join(dirpath, name)
                f = os.path.relpath(path, ROOT)
                found += find(f, ast.parse(open(path, encoding='utf-8').read()))
    found.sort()
    if '--list' in sys.argv:
        for f, line, what in found:
            print(f'{f}:{line}: {what}')
    per = collections.Counter(f for f, *_ in found)
    if '--update' in sys.argv:
        with open(BASELINE, 'w') as out:
            out.write("# check-file-io.py's counts: <imports of the file layers and direct file operations> <file>. "
                      "Lower it with tools/check-file-io.py --update.\n")
            for f in sorted(per):
                out.write(f'{per[f]} {f}\n')
        print(f'check-file-io: baseline updated, {sum(per.values())} in {len(per)} files')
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
            print(f'check-file-io: {f} has {n}, more than its baseline of {base.get(f, 0)}')
            fail = True
    print(f'check-file-io: {sum(per.values())} in {len(per)} files' + (' (over the baseline)' if fail else ''))
    return 1 if fail else 0


if __name__ == '__main__':
    sys.exit(main())

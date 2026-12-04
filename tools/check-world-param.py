#!/usr/bin/env python3
"""check-world-param.py [--update] [--list]: a function that is handed an entity or a connection gets the world from it
(`ch.world`, `d.world`), so it takes no GameWorld as well. This counts, per file of the Python port (py/src/dbat), the
functions that still do: a parameter annotated `GameWorld` beside a required (not `| None`) Character, Object, Room,
Zone, Shop, Guild, MobTemplate, ObjectTemplate, Entity or descriptor_data; a method of an entity counts too, as `self`
is one.

The port uses `lazy from`, so run it with the port's own Python: `py/.venv/bin/python -P tools/check-world-param.py`.
check-world-param.baseline holds each file's count, and this fails if a file has more than its baseline (or any, if it
isn't listed). After a change that converts some, run it with --update to lower the baseline. --list prints each one
found, as file:line: function(parameter the world can come from).
"""
import ast
import collections
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'py', 'src', 'dbat')
BASELINE = os.path.join(ROOT, 'tools', 'check-world-param.baseline')

HOLDERS = {'Character', 'Object', 'Room', 'Zone', 'Shop', 'Guild', 'MobTemplate', 'ObjectTemplate', 'Entity',
           'descriptor_data'}


def _types(annotation):
    """the names an annotation is a union of"""
    text = ast.unparse(annotation).strip('\'"')
    return [part.strip() for part in text.split('|')]


def find(f, tree):
    """(file, line, function, holder) for each function taking a GameWorld it could get from a parameter"""
    out = []
    for cls in [None, *[n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]]:
        body = tree.body if cls is None else cls.body
        for fn in body:
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            params = fn.args.posonlyargs + fn.args.args + fn.args.kwonlyargs
            if not any(p.annotation is not None and _types(p.annotation) == ['GameWorld'] for p in params):
                continue
            holder = None
            for p in params:
                if p.arg == 'self' and cls is not None and (p.annotation is not None and _types(p.annotation)[0] in HOLDERS
                                                            or cls.name in HOLDERS):
                    holder = 'self'
                    break
                if p.annotation is None:
                    continue
                types = _types(p.annotation)
                if 'None' not in types and any(t in HOLDERS for t in types):
                    holder = p.arg
                    break
            if holder is not None:
                name = fn.name if cls is None else f'{cls.name}.{fn.name}'
                out.append((f, fn.lineno, name, holder))
    return out


def main():
    found = []
    for dirpath, _, names in os.walk(SRC):
        for name in names:
            if name.endswith('.py'):
                path = os.path.join(dirpath, name)
                f = os.path.relpath(path, ROOT)
                found += find(f, ast.parse(open(path, encoding='utf-8').read()))
    found.sort()
    if '--list' in sys.argv:
        for f, line, name, holder in found:
            print(f'{f}:{line}: {name}({holder})')
    per = collections.Counter(f for f, *_ in found)
    if '--update' in sys.argv:
        with open(BASELINE, 'w') as out:
            out.write("# check-world-param.py's counts: <functions taking a GameWorld they could get from a parameter> "
                      "<file>. Lower it with tools/check-world-param.py --update.\n")
            for f in sorted(per):
                out.write(f'{per[f]} {f}\n')
        print(f'check-world-param: baseline updated, {sum(per.values())} in {len(per)} files')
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
            print(f'check-world-param: {f} has {n}, more than its baseline of {base.get(f, 0)}')
            fail = True
    print(f'check-world-param: {sum(per.values())} in {len(per)} files' + (' (over the baseline)' if fail else ''))
    return 1 if fail else 0


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""check-rooms.py [--list]: the game names no room by its number. A room may become a tile (dbat.migrate turns
regions into Areas), and the code can't follow it there: a place the game sends someone to is a named place
(world/named_places.json, g.named_place()), and a test of where someone is asks the place (its planet, sector or
flags), not its number. This finds, in the Python port's game code (py/src/dbat, but for what reads or converts the
old files: legacy/, migrate/, the converters, the harness), a room's number written as a number:

- given to what takes a room (`g.at(300)`, `g.room(300)`, `room_vnum(300)`, `rooms.find(...)`, `vnum_range(...)`);
- compared with a place's number (`where.vnum == 300`, `ch.location.vnum in (...)`, `r.vnum.value < 20000`).

A table of rooms (`("planet-earth", 300)`) isn't seen: only a number given to what takes a room, or compared with one.

It's a ratchet: tools/check-rooms.baseline has each file's count when this was written (2026-12-30), each to be made a
named place or a test of the place as the world's regions become Areas, and it fails if a file has more. --list prints
each, as file:line; --update lowers the baseline to what's left.

The port uses `lazy from`, so run it with the port's own Python: `py/.venv/bin/python -P tools/check-rooms.py`.
"""
import ast
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'py', 'src', 'dbat')

# what reads, converts or tests the old world, which is all room numbers (and the room numbers' own types)
LEFT_OUT = ('legacy/', 'migrate/', 'harness/', 'convert_', 'import_', 'storage/landing.py', 'storage/planets.py',
            'vnum.py')

TAKES_A_ROOM = {'at', 'room', 'room_vnum', 'vnum_range', 'find', 'real_room', 'zone_for_room'}

BASELINE = os.path.join(ROOT, 'tools', 'check-rooms.baseline')


def _number(n):
    if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
        return None  # (-1, nowhere, is no room)
    return n.value if isinstance(n, ast.Constant) and type(n.value) is int and n.value > 0 else None


def _numbers(n):
    if isinstance(n, (ast.Tuple, ast.List, ast.Set)):
        return [v for e in n.elts if (v := _number(e)) is not None]
    v = _number(n)
    return [v] if v is not None else []


def _a_place_number(n):
    """`x.vnum`, `x.vnum.value`, `int(x.vnum)`."""
    if isinstance(n, ast.Attribute) and n.attr == 'value':
        n = n.value
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == 'int' and n.args:
        n = n.args[0]
    return isinstance(n, ast.Attribute) and n.attr == 'vnum'


def _is_rooms_find(func):
    return (isinstance(func, ast.Attribute) and func.attr == 'find'
            and isinstance(func.value, ast.Attribute) and func.value.attr == 'rooms')


def find(tree):
    out = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            name = n.func.attr if isinstance(n.func, ast.Attribute) else n.func.id if isinstance(n.func, ast.Name) else ''
            if name in TAKES_A_ROOM and (name != 'find' or _is_rooms_find(n.func)):
                if any(_numbers(a) for a in n.args):
                    out.append(n.lineno)
        elif isinstance(n, ast.Compare):
            sides = [n.left, *n.comparators]
            if any(_a_place_number(s) for s in sides) and any(_numbers(s) for s in sides):
                out.append(n.lineno)
    return sorted(set(out))


def main():
    found = {}
    for dirpath, _, files in os.walk(SRC):
        for name in files:
            if not name.endswith('.py'):
                continue
            path = os.path.join(dirpath, name)
            rel = os.path.relpath(path, SRC).replace(os.sep, '/')
            if rel.startswith(LEFT_OUT) or os.path.basename(rel).startswith(LEFT_OUT):
                continue
            lines = find(ast.parse(open(path, encoding='utf-8').read()))
            if lines:
                found[f'py/src/dbat/{rel}'] = lines
    if '--list' in sys.argv:
        for f, lines in sorted(found.items()):
            for line in lines:
                print(f'{f}:{line}')
    per = {f: len(lines) for f, lines in found.items()}
    if '--update' in sys.argv:
        with open(BASELINE, 'w') as out:
            out.write("# check-rooms.py's counts: <rooms named by their numbers> <file>. Lower it with "
                      "tools/check-rooms.py --update.\n")
            for f in sorted(per):
                out.write(f'{per[f]} {f}\n')
        print(f'check-rooms: baseline updated, {sum(per.values())} in {len(per)} files')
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
            print(f'check-rooms: {f} has {n}, more than its baseline of {base.get(f, 0)}')
            fail = True
    if any(per.get(f, 0) < n for f, n in base.items()):
        print('check-rooms: some files are below their baseline; lower it with tools/check-rooms.py --update')
    if not fail:
        print(f'check-rooms: OK, {sum(per.values())} left')
    return 1 if fail else 0


if __name__ == '__main__':
    sys.exit(main())

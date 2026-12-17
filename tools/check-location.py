#!/usr/bin/env python3
"""check-location.py [--update] [--list]: characters and objects have a Location (py/src/dbat/entities/location.py), and
code asks that about a place. This counts, per file of the Python port (py/src/dbat), what is left of the old way:

- `in_room`, the number of the room something is in (a Shop's own list of its rooms, shop.in_room, is another thing);
- a call of one of entities/room_utils.py's functions, which take a room's number;
- a call of char_to_room(), obj_to_room() or the two they end in, rather than put_at();
- a call of the GameWorld's send_to_room(), room_people(), room_contents() or room_contents_slot(), which take one too;
- a room's number read from a typed word, room_vnum(parse_int(...)) or g.at(parse_int(...)), rather than by
  g.find_location().

The port uses `lazy from`, so run it with the port's own Python: `py/.venv/bin/python -P tools/check-location.py`.
check-location.baseline holds each file's count, and this fails if a file has more than its baseline (or any, if it
isn't listed). After a change that converts some, run it with --update to lower the baseline. --list prints each one
found, as file:line: what.
"""
import ast
import collections
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'py', 'src', 'dbat')
BASELINE = os.path.join(ROOT, 'tools', 'check-location.baseline')
ROOM_UTILS = os.path.join(SRC, 'entities', 'room_utils.py')

# The tests' scenes are the C++'s, and go on calling what it had.
SKIP = ('harness',)
PLACING = {'char_to_room', 'obj_to_room', 'character_to_room', 'object_to_room'}
# Where put_at() and what it calls are written.
PUT_AT = {os.path.join('py', 'src', 'dbat', 'entities', *p) for p in
          (('components.py',), ('object.py',), ('character', '__init__.py'))}
WORLD = {'send_to_room', 'room_people', 'room_contents', 'room_contents_slot'}


def helpers():
    """the names of room_utils.py's functions, while there is one"""
    if not os.path.exists(ROOM_UTILS):
        return set()
    tree = ast.parse(open(ROOM_UTILS, encoding='utf-8').read())
    return {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}


def _name(node):
    return node.id if isinstance(node, ast.Name) else node.attr if isinstance(node, ast.Attribute) else ''


def find(f, tree, helper_names):
    out = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Attribute) and n.attr == 'in_room' and _name(n.value) != 'shop':
            out.append((f, n.lineno, 'in_room'))
        elif isinstance(n, ast.Call):
            called = _name(n.func)
            if called in helper_names or called in PLACING and f not in PUT_AT:
                out.append((f, n.lineno, f'{called}()'))
            elif called in WORLD and isinstance(n.func, ast.Attribute):
                out.append((f, n.lineno, f'{called}()'))
            elif called in ('room_vnum', 'at') and n.args and isinstance(n.args[0], ast.Call) and _name(n.args[0].func) == 'parse_int':
                out.append((f, n.lineno, f'{called}(parse_int())'))
    return out


def main():
    found = []
    names = helpers()
    for dirpath, dirs, files in os.walk(SRC):
        if dirpath == SRC:
            dirs[:] = [d for d in dirs if d not in SKIP]
        for name in files:
            if name.endswith('.py'):
                path = os.path.join(dirpath, name)
                found += find(os.path.relpath(path, ROOT), ast.parse(open(path, encoding='utf-8').read()), names)
    found.sort()
    if '--list' in sys.argv:
        for f, line, what in found:
            print(f'{f}:{line}: {what}')
    per = collections.Counter(f for f, *_ in found)
    if '--update' in sys.argv:
        with open(BASELINE, 'w') as out:
            out.write("# check-location.py's counts: <what is left of the old way to say where something is> <file>. "
                      "Lower it with tools/check-location.py --update.\n")
            for f in sorted(per):
                out.write(f'{per[f]} {f}\n')
        print(f'check-location: baseline updated, {sum(per.values())} in {len(per)} files')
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
            print(f'check-location: {f} has {n}, more than its baseline of {base.get(f, 0)}')
            fail = True
    print(f'check-location: {sum(per.values())} in {len(per)} files' + (' (over the baseline)' if fail else ''))
    return 1 if fail else 0


if __name__ == '__main__':
    sys.exit(main())

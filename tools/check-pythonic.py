#!/usr/bin/env python3
"""check-pythonic.py [--update] [--list] [--rank]: the port reads as Python, not as the C++ it was translated from
(PORT_HISTORY.md §8.19). This counts, per file of py/src/dbat (the harness aside), what the sweep takes away:

- a `noqa` marker saying the file was "made from the C++ one for one" (or holds "the game's messages" unwrapped);
- `fmt: skip` on a line longer than 120 characters (code kept long rather than wrapped);
- a function longer than 120 lines;
- an `if`/`elif` chain of 8 or more branches testing the same thing (data written as code);
- a translator's temporary (`_sw1`, `_roll2`: a C++ switch or roll copied as a variable);
- the C library's ways, outside legacy/ where the file formats need some: `str_format(` (std::format), `scanf(`,
  `until_nul(` (a C string's NUL), `c_atol(`/`c_atoll(`, C integer widths and division (`int32(`, `cdiv(`...),
  `opt_lt(`/`opt_gt(`/... (comparing optional vnums);
- a class named in snake_case, a `c_enum`, and an import from dbat.consts.other (constants grouped by C++ header);
- act() called the C++'s way, with its `act_target(...)` last;
- an index `while` loop (one whose body ends with `i += 1`), outside legacy/.

What stays C-shaped on purpose is in ON_PURPOSE, each file with its reason. raw_or_none() isn't counted: its calls
turn a None into the files' -1, and pyright flags one whose vnum can't be None (a deprecated overload in vnum.py).

The port uses `lazy from`, so run it with the port's own Python: `py/.venv/bin/python -P tools/check-pythonic.py`.
check-pythonic.baseline holds each file's count, and this fails if a file has more than its baseline (or any, if it
isn't listed). After a change that removes some, run it with --update to lower the baseline. --list prints each one, as
file:line: what; --rank prints the files, the worst first, with what each holds.
"""
import ast
import collections
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'py', 'src', 'dbat')
BASELINE = os.path.join(ROOT, 'tools', 'check-pythonic.baseline')

SKIP_DIRS = ('harness',)
FORMATS = ('legacy/',)  # the file formats: their readers may keep the C library's ways
MARKER = re.compile(r'#\s*ruff:\s*noqa.*(made from the C\+\+ one for one|the game\'s messages)')
FMT_SKIP = re.compile(r'#\s*fmt:\s*(skip|off)')
TEMP = re.compile(r'^_(sw|roll)\d+$')
# The vnum family stays as the C++ typedefs: value types named like Python's own (int, range), whose reprs
# (room_vnum(300)) are what the files driver's references record
VALUE_TYPES = frozenset({'vnum', 'room_vnum', 'obj_vnum', 'mob_vnum', 'zone_vnum', 'shop_vnum', 'trig_vnum', 'guild_vnum',
                         'vnum_range'})
SNAKE = re.compile(r'^_?[a-z][a-z0-9_]*$')
C_CALLS = {
    'str_format': 'str_format()',
    'scanf': 'scanf()',
    'until_nul': 'until_nul()',
    'c_atol': 'c_atol()',
    'c_atoll': 'c_atoll()',
    'opt_lt': 'opt_lt()', 'opt_le': 'opt_le()', 'opt_gt': 'opt_gt()', 'opt_ge': 'opt_ge()', 'opt_eq': 'opt_eq()',
    'int8': 'C integer', 'int16': 'C integer', 'int32': 'C integer', 'int64': 'C integer',
    'uint8': 'C integer', 'uint16': 'C integer', 'uint32': 'C integer', 'uint64': 'C integer',
    'cdiv': 'C division', 'cmod': 'C division',
}
LONG = 120
CHAIN = 8

# What a file keeps C-shaped on purpose: (the kinds it may hold, why)
_SCANNER = ({'index while loop'}, 'reads text a character at a time, as a scanner does')
ON_PURPOSE = {
    'util/rng.py': ({'C integer'}, "the C++'s random numbers, wraparound and all: the same seed gives the same game"),
    'util/cint.py': ({'C integer', 'C division'}, 'C integer arithmetic itself, for the files and the RNG'),
    'util/cscan.py': ({'index while loop', 'C integer', 'c_atol()'}, "the legacy readers' scanf"),
    'dg/expressions.py': _SCANNER,
    'dg/dispatch.py': _SCANNER,
    'dg/messages.py': _SCANNER,
    'dg/program.py': _SCANNER,
    'net/colour.py': _SCANNER,
    'net/input.py': _SCANNER,
    'net/server.py': ({'index while loop'}, 'reads the command line an option at a time, taking values as it goes'),
    'commands/informative/help.py': ({'index while loop'}, 'the help search: a binary search, quirks and all'),
    'commands/interpreter.py': _SCANNER,
    'olc/improved_edit.py': _SCANNER,
    'olc/script_editor.py': _SCANNER,
    'systems/aliases.py': _SCANNER,
    'systems/search.py': _SCANNER,
    'util/args.py': _SCANNER,
    'util/stringutils.py': _SCANNER,
    'storage/kept_json.py': ({'C integer'}, "writes an object's wear flags as its file has them: signed, as the C++ did"),
    'storage/character_json.py': (
        {'scanf()', 'c_atol()'}, "reads a player file's lines as dbat.legacy.pfile does, so its document reads the same"),
    'database/migrations/versions/0005_world.py': (
        {'long function'}, "made from the world's tables (database/world.py): every table, made and dropped"),
    'database/migrations/versions/0006_game_tables.py': (
        {'long function'}, "made from the game's tables (database/world.py): every table, made and dropped"),
    'database/migrations/versions/0007_players.py': (
        {'long function'}, "made from the players' tables (database/state.py): every table, made and dropped"),
    'database/migrations/versions/0008_kept_objects.py': (
        {'long function'}, "made from the kept objects' tables (database/state.py): every table, made and dropped"),
    'database/migrations/versions/0009_etc.py': (
        {'long function'}, "made from etc's tables (database/state.py, world.py): every table, made and dropped"),
}


def _call_name(n):
    f = n.func
    return f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else None


def _chain(n, seen):
    """How many branches the if/elif chain starting at n has, and whether each tests the same thing."""
    count, subject, same = 0, None, True
    cur = n
    while isinstance(cur, ast.If):
        seen.add(id(cur))
        count += 1
        test = cur.test
        tested = ast.dump(test.left) if isinstance(test, ast.Compare) else None
        if count == 1:
            subject = tested
        elif tested is None or tested != subject:
            same = False
        cur = cur.orelse[0] if len(cur.orelse) == 1 and isinstance(cur.orelse[0], ast.If) else None
    return count, same and subject is not None


def find(rel, text, tree):
    """(file, line, what) for each C-shaped thing"""
    f = os.path.join('py', 'src', 'dbat', rel)
    formats = rel.startswith(FORMATS)
    allowed = ON_PURPOSE.get(rel.replace(os.sep, '/'), (set(), ''))[0]
    out = []
    for i, line in enumerate(text.split('\n'), 1):
        if MARKER.search(line):
            out.append((f, i, 'one-for-one marker'))
        if FMT_SKIP.search(line) and len(line) > LONG:
            out.append((f, i, 'long line under fmt: skip'))
    seen = set()
    for n in ast.walk(tree):
        line = getattr(n, 'lineno', 0)
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            length = (n.end_lineno or n.lineno) - n.lineno + 1
            if length > LONG:
                out.append((f, line, f'{n.name}: {length} lines'))
        elif isinstance(n, ast.If) and id(n) not in seen:
            count, same = _chain(n, seen)
            if count >= CHAIN and same:
                out.append((f, line, f'if/elif chain of {count}'))
        elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store) and TEMP.match(n.id):
            out.append((f, line, f'temporary {n.id}'))
        elif isinstance(n, ast.Call):
            name = _call_name(n)
            if not formats and name in C_CALLS:
                out.append((f, line, C_CALLS[name]))
            elif name == 'act' and n.args and isinstance(n.args[-1], ast.Call) \
                    and _call_name(n.args[-1]) == 'act_target':
                out.append((f, line, 'act() the C++ way'))
        elif isinstance(n, ast.ClassDef):
            if SNAKE.match(n.name) and not (f.endswith('dbat/vnum.py') and n.name in VALUE_TYPES):
                out.append((f, line, f'class {n.name}'))
            if any(isinstance(b, ast.Name) and b.id == 'c_enum' for b in n.bases):
                out.append((f, line, f'c_enum {n.name}'))
        elif isinstance(n, ast.ImportFrom) and (n.module or '').startswith('dbat.consts.other'):
            out.append((f, line, f'import from {n.module}'))
        elif isinstance(n, ast.While) and not formats and n.body:
            last = n.body[-1]
            if isinstance(last, ast.AugAssign) and isinstance(last.op, ast.Add) \
                    and isinstance(last.value, ast.Constant) and last.value.value == 1:
                out.append((f, line, 'index while loop'))
    return [(f, line, what) for f, line, what in out if what not in allowed and _kind(what) not in allowed]


def _kind(what):
    """what, without the name or count that makes each one different"""
    if what.endswith(' lines'):
        return 'long function'
    for start, kind in (('if/elif', 'if/elif chain'), ('temporary', 'temporary'), ('class ', 'snake_case class'),
                        ('c_enum ', 'c_enum'), ('import from', 'consts.other import')):
        if what.startswith(start):
            return kind
    return what


def main():
    found = []
    for dirpath, dirs, names in os.walk(SRC):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and d != '__pycache__')
        for name in sorted(names):
            if name.endswith('.py'):
                path = os.path.join(dirpath, name)
                rel = os.path.relpath(path, SRC)
                text = open(path, encoding='utf-8').read()
                found += find(rel, text, ast.parse(text))
    found.sort()
    if '--list' in sys.argv:
        for f, line, what in found:
            print(f'{f}:{line}: {what}')
    per = collections.Counter(f for f, *_ in found)
    if '--rank' in sys.argv:
        kinds = collections.defaultdict(collections.Counter)
        for f, _, what in found:
            kinds[f][_kind(what)] += 1
        for f, n in per.most_common():
            print(f'{n:5} {f}  ' + ', '.join(f'{k} {v}' for k, v in kinds[f].most_common()))
    if '--update' in sys.argv:
        with open(BASELINE, 'w') as out:
            out.write("# check-pythonic.py's counts: <C-shaped things> <file>. "
                      "Lower it with tools/check-pythonic.py --update.\n")
            for f in sorted(per):
                out.write(f'{per[f]} {f}\n')
        print(f'check-pythonic: baseline updated, {sum(per.values())} in {len(per)} files')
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
            print(f'check-pythonic: {f} has {n}, more than its baseline of {base.get(f, 0)}')
            fail = True
    print(f'check-pythonic: {sum(per.values())} in {len(per)} files' + (' (over the baseline)' if fail else ''))
    return 1 if fail else 0


if __name__ == '__main__':
    sys.exit(main())

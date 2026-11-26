#!/usr/bin/env python3
"""check-vnums.py [--update] [--list]: a vnum is a vnum<Tag> (dbat/vnum.hpp), and "none" is an empty std::optional, not -1.
This counts, per file of the game and its tests (libs/dbat/src, libs/dbat/include, libs/dbat/tests, apps, tools/*.cpp),
what is left of the int vnums:

  - the -1 sentinels NOTHING, NOWHERE and NOBODY, and IDXTYPE, the int the vnum families were;
  - a vnum compared with -1 (`vnum == -1`, `to_room != -1`, `-1 == obj_get_vnum(obj)`), read from the text: a name
    with "vnum" in it (or a call to one), or a variable whose name ends in "room".

It reads the text, not the syntax tree. The counts are a ratchet while the families convert: check-vnums.baseline holds
each file's, and this fails if a file has more than its baseline (or any, if it isn't listed). After a change that
converts some, run it with --update to lower the baseline. --list prints each one found, as file:line: what.
"""
import collections
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASELINE = os.path.join(ROOT, 'tools', 'check-vnums.baseline')

SENTINEL = re.compile(r'\b(NOTHING|NOWHERE|NOBODY|IDXTYPE)\b')
# a vnum: a name with "vnum" in it (a call's too, like obj_get_vnum(obj)), or a variable whose name ends in "room"
NAME = r'(?:\w*vnum\w*(?:\s*\([^()\n]*\))?|\w*room\b(?!\s*\())'
MINUS_ONE = re.compile(r'\b' + NAME + r'\s*[!=]=\s*-1\b|(?<![\w.])-1\s*[!=]=\s*' + NAME, re.I)


def strip(s):
    """the text without comments and string or char literals, its lines kept where they were"""
    s = re.sub(r'/\*.*?\*/', lambda m: re.sub(r'[^\n]', '', m.group(0)), s, flags=re.S)
    s = re.sub(r'//[^\n]*', '', s)
    s = re.sub(r'"(?:[^"\\\n]|\\.)*"', '""', s)
    s = re.sub(r"'(?:[^'\\\n]|\\.)+'", "' '", s)
    return s


def files():
    found = []
    for pattern in ('libs/dbat/src/**/*.cpp', 'libs/dbat/src/**/*.hpp', 'libs/dbat/include/**/*.hpp', 'libs/dbat/tests/**/*.cpp',
                    'libs/dbat/tests/**/*.hpp', 'apps/**/*.cpp', 'apps/**/*.hpp', 'tools/*.cpp'):
        found += glob.glob(os.path.join(ROOT, pattern), recursive=True)
    return sorted(set(found))


def find(f, s):
    """(file, line, what) for each sentinel and each vnum compared with -1"""
    out = []
    for m in SENTINEL.finditer(s):
        out.append((f, s[:m.start()].count('\n') + 1, m.group(1)))
    for m in MINUS_ONE.finditer(s):
        out.append((f, s[:m.start()].count('\n') + 1, ' '.join(m.group(0).split())))
    return out


def main():
    found = []
    for path in files():
        f = os.path.relpath(path, ROOT)
        found += find(f, strip(open(path, encoding='utf-8', errors='replace').read()))
    found.sort()
    if '--list' in sys.argv:
        for f, line, what in found:
            print(f'{f}:{line}: {what}')
    per = collections.Counter(f for f, *_ in found)
    if '--update' in sys.argv:
        with open(BASELINE, 'w') as out:
            out.write("# check-vnums.py's counts: <sentinels and -1 vnum comparisons> <file>. Lower it with tools/check-vnums.py --update.\n")
            for f in sorted(per):
                out.write(f'{per[f]} {f}\n')
        print(f'check-vnums: baseline updated, {sum(per.values())} in {len(per)} files')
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
            print(f'check-vnums: {f} has {n}, more than its baseline of {base.get(f, 0)}')
            fail = True
    if any(per.get(f, 0) < n for f, n in base.items()):
        print('check-vnums: some files are below their baseline; lower it with tools/check-vnums.py --update')
    if not fail:
        print(f'check-vnums: OK, {sum(per.values())} left')
    return 1 if fail else 0


if __name__ == '__main__':
    sys.exit(main())

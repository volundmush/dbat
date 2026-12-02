#!/usr/bin/env python3
"""One-off (PYTHON_PORT.md §8.11): moves the code from a family's constants and tables to its GameEnum class.

usage: enums_codemod.py direction|position|sex|size|adminlevel   (run from py/; what's left is pyright's and a hand pass's)

Renames each constant to its member, and drops the tables: `dirs[x]` is `x.label`, `rev_dir[x]` `x.reverse()`,
`range(NUM_OF_DIRS)` `Direction`. Imports are fixed by rewriting the from-imports of dbat.consts."""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

SRC = [Path("src/dbat"), Path("tests")]
DIRECTIONS = ["NORTH", "EAST", "SOUTH", "WEST", "UP", "DOWN"]
DIRECTIONS += ["NORTHWEST", "NORTHEAST", "SOUTHEAST", "SOUTHWEST"]
FAMILIES: dict[str, dict[str, object]] = {
    "direction": {
        "class": "Direction",
        "members": {
            **{n: n for n in DIRECTIONS},
            "INDIR": "INSIDE",
            "OUTDIR": "OUTSIDE",
        },
        "tables": {"dirs": ".label", "abbr_dirs": ".abbr", "rev_dir": ".reverse()"},
        "count": "NUM_OF_DIRS",
        "drop": ["NUM_OF_DIRS", "dirs", "abbr_dirs", "rev_dir"],
        "exits": True,
        "params": {"dir_", "door", "direction", "curr_dir"},
    },
    "position": {
        "class": "Position",
        "members": {
            "POS_DEAD": "DEAD",
            "POS_MORTALLYW": "MORTALLY_WOUNDED",
            "POS_INCAP": "INCAPACITATED",
            "POS_STUNNED": "STUNNED",
            "POS_SLEEPING": "SLEEPING",
            "POS_RESTING": "RESTING",
            "POS_SITTING": "SITTING",
            "POS_FIGHTING": "FIGHTING",
            "POS_STANDING": "STANDING",
        },
        "tables": {"position_types": ".label"},
        "count": "NUM_POSITIONS",
    },
    "sex": {
        "class": "Sex",
        "members": {
            "SEX_NEUTRAL": "NEUTRAL",
            "SEX_MALE": "MALE",
            "SEX_FEMALE": "FEMALE",
        },
        "tables": {"genders": ".label"},
        "count": "NUM_SEX",
    },
    "size": {
        "class": "Size",
        "members": {
            "SIZE_FINE": "FINE",
            "SIZE_DIMINUTIVE": "DIMINUTIVE",
            "SIZE_TINY": "TINY",
            "SIZE_SMALL": "SMALL",
            "SIZE_MEDIUM": "MEDIUM",
            "SIZE_LARGE": "LARGE",
            "SIZE_HUGE": "HUGE",
            "SIZE_GARGANTUAN": "GARGANTUAN",
            "SIZE_COLOSSAL": "COLOSSAL",
        },
        "tables": {"size_names": ".label"},
        "count": "NUM_SIZES",
    },
    "adminlevel": {
        "class": "AdminLevel",
        "members": {
            "ADMLVL_NONE": "MORTAL",
            "ADMLVL_IMMORT": "IMMORTAL",
            "ADMLVL_BUILDER": "BUILDER",
            "ADMLVL_GOD": "GOD",
            "ADMLVL_VICE": "VICE_ADMIN",
            "ADMLVL_GRGOD": "GREATER_GOD",
            "ADMLVL_IMPL": "IMPLEMENTOR",
            "ADMLVL_FREEZE": "GREATER_GOD",
        },
        "tables": {"admin_level_names": ".label"},
        "count": "NUM_ADMLVLS",
    },
}


def convert(path: Path, fam: dict[str, object]) -> bool:
    text = path.read_text()
    cls: str = fam["class"]  # type: ignore[assignment]
    members: dict[str, str] = fam["members"]  # type: ignore[assignment]
    tables: dict[str, str] = fam["tables"]  # type: ignore[assignment]
    count = fam["count"]
    names = set(members) | set(tables) | {count}
    if not (any(re.search(rf"\b{n}\b", text) for n in names) or "dir_option" in text):  # type: ignore[arg-type]
        return False
    tree = ast.parse(text)
    data = text.encode()
    off = [0]
    for line in data.splitlines(keepends=True):
        off.append(off[-1] + len(line))

    def span(n: ast.AST) -> tuple[int, int]:
        return off[n.lineno - 1] + n.col_offset, off[n.end_lineno - 1] + n.end_col_offset  # type: ignore[attr-defined]

    edits: list[tuple[int, int, str]] = []
    imported = False
    used_members = False

    def name_of(n: ast.AST) -> str | None:
        if isinstance(n, ast.Name):
            return n.id
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "c":
            return n.attr
        return None

    def src(n: ast.AST) -> str:
        s, e = span(n)
        return data[s:e].decode()

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("dbat.consts"):
            if any(a.name in names for a in node.names):
                imported = True
        elif isinstance(node, ast.Subscript):
            base = name_of(node.value)
            if base in tables:
                s, e = span(node)
                inner = src(node.slice)
                if not re.fullmatch(r"[\w.]+", inner):
                    inner = f"({inner})" if "(" not in inner and "[" not in inner else inner
                edits.append((s, e, f"\0{inner}{tables[base]}\0"))
                used_members = True
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "range":
            if len(node.args) == 1 and name_of(node.args[0]) == count:
                s, e = span(node)
                edits.append((s, e, cls))
                used_members = True
        elif (n := name_of(node)) in members and isinstance(getattr(node, "ctx", None), ast.Load):
            s, e = span(node)
            edits.append((s, e, f"{cls}.{members[n]}"))  # type: ignore[index]
            used_members = True
    # outermost edits win (a table's subscript over the constant inside it)
    edits.sort(key=lambda x: (x[0], -x[1]))
    keep: list[tuple[int, int, str]] = []
    for ed in edits:
        if keep and ed[0] < keep[-1][1]:
            continue
        keep.append(ed)
    for s, e, new in reversed(keep):
        data = data[:s] + new.replace("\0", "").encode() + data[e:]
    out = data.decode()
    if imported or used_members:
        for n in names:
            out = re.sub(rf"^(    +){n},\n", "", out, flags=re.M)
            out = re.sub(rf"(^[ \t]*(?:lazy )?from dbat\.consts[\w.]* import .*?)\b{n}\b(, )?", r"\1", out, flags=re.M)
        out = re.sub(r"^([ \t]*(?:lazy )?from dbat\.consts[\w.]* import .*?),[ \t]*$", r"\1", out, flags=re.M)
        out = re.sub(r"^[ \t]*(?:lazy )?from dbat\.consts[\w.]* import[ \t]*$\n", "", out, flags=re.M)
        k = "from __future__ import annotations\n"
        i = out.index(k) + len(k)
        out = out[:i] + f"\nfrom dbat.consts import {cls}\n" + out[i:]
    path.write_text(out)
    return True


def main() -> int:
    fam = FAMILIES[sys.argv[1]]
    n = 0
    for root in SRC:
        for p in sorted(root.rglob("*.py")):
            if "consts" in p.parts or p.name == "game_enum.py":
                continue
            n += convert(p, fam)
    print(n, "files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

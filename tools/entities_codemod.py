#!/usr/bin/env python3
"""The entities plan's rewrites (PYTHON_PORT.md §8.8), stage by stage.

    py/.venv/bin/python tools/entities_codemod.py rename     # E1: the classes renamed and moved to dbat.entities

rename: char_data -> Character and the rest (CLASSES), by whole word in py/src and py/tests (the names are unique);
each class moves from dbat/structs.py to its own module (MODULES), re-exported lazily by dbat/entities/__init__.py;
the imports of them from dbat.structs become imports from dbat.entities. Then ruff --fix sorts what moved.
"""

from __future__ import annotations

import ast
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from races_codemod import Edits  # noqa: E402

PY = Path(os.environ.get("DBAT_PY", Path(__file__).resolve().parent.parent / "py"))
SRC = PY / "src" / "dbat"
STRUCTS = SRC / "structs.py"

CLASSES = {"char_data": "Character", "obj_data": "Object", "room_data": "Room", "zone_data": "Zone",
           "shop_data": "Shop", "guild_data": "Guild", "trig_data": "Trigger"}  # fmt: skip
# the new name -> its module under dbat/entities (Trigger stays in dbat.structs)
MODULES = {"Character": "character/__init__.py", "Object": "object.py", "Room": "room.py", "Zone": "zone.py",
           "Shop": "shop.py", "Guild": "guild.py"}  # fmt: skip
DOCS = {
    "Character": "A character: a player or a mob, as libs/dbat/include/dbat/characters.hpp's char_data.",
    "Object": "An object in the game, as libs/dbat/include/dbat/objects.hpp's obj_data. (Not Python's `object`:\n"
    "the legacy names, obj_to_char() and the like, and the C++'s comments call these objects.)",
    "Room": "A room, as libs/dbat/include/dbat/rooms.hpp's room_data.",
    "Zone": "A zone and its reset commands, as libs/dbat/include/dbat/zones.hpp's zone_data.",
    "Shop": "A shop, as libs/dbat/include/dbat/shop.hpp's shop_data.",
    "Guild": "A guild, as libs/dbat/include/dbat/guild.hpp's guild_data.",
}
WORD = re.compile(r"\b(" + "|".join(CLASSES) + r")\b")


def files() -> list[Path]:
    return sorted([*SRC.rglob("*.py"), *(PY / "tests").rglob("*.py")])


def rename_words() -> None:
    for p in files():
        s = p.read_text()
        t = WORD.sub(lambda m: CLASSES[m.group(1)], s)
        if t != s:
            p.write_text(t)


def _names(node: ast.AST) -> set[str]:
    return {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}


def move_classes() -> None:
    """Cuts each class (with its decorator) from structs.py into its module, importing what it uses: from
    dbat.structs and structs.py's own imports at run time, the other entities for the checker only."""
    source = STRUCTS.read_text()
    tree = ast.parse(source)
    structs_names = {n.name for n in tree.body if isinstance(n, ast.ClassDef)}
    imports = [n for n in tree.body if isinstance(n, ast.ImportFrom) and n.module != "__future__"]
    imported = {(a.asname or a.name): n.module for n in imports for a in n.names}
    lines = source.splitlines(keepends=True)
    cuts: list[tuple[int, int]] = []
    for node in tree.body:
        if not isinstance(node, ast.ClassDef) or node.name not in MODULES:
            continue
        start = min([d.lineno for d in node.decorator_list] + [node.lineno]) - 1
        end = node.end_lineno or node.lineno
        body = "".join(lines[start:end])
        # the class's own docstring becomes the module's; the class gets the plain description
        cls_tree = ast.parse(body).body[0]
        assert isinstance(cls_tree, ast.ClassDef)
        runtime: set[str] = set()
        checker: set[str] = set()
        for item in cls_tree.body:
            if isinstance(item, ast.AnnAssign):
                checker |= _names(item.annotation)
                if item.value is not None:
                    runtime |= _names(item.value)
        for d in cls_tree.decorator_list:
            runtime |= _names(d)
        own = node.name
        entity_names = set(MODULES) - {own}
        rt_structs = sorted(n for n in runtime if n in structs_names and n not in MODULES)
        ck_structs = sorted(n for n in checker - runtime if n in structs_names and n not in MODULES and n != own)
        ck_entities = sorted(n for n in checker if n in entity_names)
        rt_other: dict[str, list[str]] = {}
        for n in sorted((runtime | checker) - structs_names - set(MODULES)):
            if n in imported:
                rt_other.setdefault(imported[n] or "", []).append(n)
        out = [f'"""{DOCS[own]}"""\n\nfrom __future__ import annotations\n\n']
        out.append("from typing import TYPE_CHECKING\n")
        for mod, names in sorted(rt_other.items()):
            out.append(f"from {mod} import {', '.join(names)}\n")
        if rt_structs:
            out.append(f"from dbat.structs import {', '.join(rt_structs)}\n")
        if ck_structs or ck_entities:
            out.append("\nif TYPE_CHECKING:\n")
            for n in ck_entities:
                out.append(f"    from dbat.entities import {n}\n")
            if ck_structs:
                out.append(f"    from dbat.structs import {', '.join(ck_structs)}\n")
        out.append(f'\n__all__ = ["{own}"]\n\n\n')
        out.append(body)
        target = SRC / "entities" / MODULES[own]
        target.parent.mkdir(exist_ok=True)
        target.write_text("".join(out))
        cuts.append((start, end))
    for start, end in sorted(cuts, reverse=True):
        # take the blank lines after the class too, so two classes' worth of spacing doesn't pile up
        while end < len(lines) and lines[end].strip() == "":
            end += 1
        del lines[start:end]
    text = "".join(lines)
    for own in MODULES:
        text = text.replace(f'    "{own}",\n', "", 1)  # __all__
    lazy = "".join(f"lazy from dbat.entities import {own}\n" for own in sorted(MODULES))
    text = text.replace("\n__all__ = [", "\n" + lazy + "\n__all__ = [", 1)
    STRUCTS.write_text(text)


def write_package_init() -> None:
    lines = ['"""The game\'s entities: what has a vnum or an id (PYTHON_PORT.md §8.8). Each class lives in its own\n'
             'module and is imported from here; the imports are lazy, so dbat.structs and the entities can name each\n'
             'other."""\n\nfrom __future__ import annotations\n\n']  # fmt: skip
    for own, mod in sorted(MODULES.items()):
        dotted = mod.removesuffix("/__init__.py").removesuffix(".py").replace("/", ".")
        lines.append(f"lazy from dbat.entities.{dotted} import {own}\n")
    lines.append("\n__all__ = [" + ", ".join(f'"{own}"' for own in sorted(MODULES)) + "]\n")
    (SRC / "entities" / "__init__.py").write_text("".join(lines))


def fix_imports() -> None:
    """`from dbat.structs import ..., Character, ...` -> the moved names from dbat.entities, beside it (lazy, or
    under TYPE_CHECKING, as it was)."""
    for p in files():
        if p == STRUCTS or p.parent == SRC / "entities" and p.name in ("__init__.py",):
            continue
        source = p.read_text()
        if "dbat.structs" not in source:
            continue
        tree = ast.parse(source)
        e = Edits(source)
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom) or node.module != "dbat.structs":
                continue
            moved = [a for a in node.names if a.name in MODULES]
            if not moved:
                continue
            kept = [a for a in node.names if a.name not in MODULES]
            lazy = "lazy " if node.is_lazy else ""  # pyright: ignore[reportAttributeAccessIssue]
            indent = " " * node.col_offset

            def clause(names: list[ast.alias]) -> str:
                return ", ".join(a.name + (f" as {a.asname}" if a.asname else "") for a in names)

            new = f"{lazy}from dbat.entities import {clause(moved)}"
            text = f"{lazy}from dbat.structs import {clause(kept)}\n{indent}{new}" if kept else new
            e.replace(node, text)
        t = e.apply()
        if t != source:
            p.write_text(t)


def rename() -> None:
    rename_words()
    move_classes()
    write_package_init()
    fix_imports()
    subprocess.run([sys.executable, "-m", "ruff", "check", "--fix", "-q", "--select", "I,F401", "src", "tests"], cwd=PY)
    subprocess.run([sys.executable, "-m", "ruff", "format", "-q", "src", "tests"], cwd=PY)


def main() -> None:
    match sys.argv[1:]:
        case ["rename"]:
            rename()
        case _:
            sys.exit(__doc__)


if __name__ == "__main__":
    main()

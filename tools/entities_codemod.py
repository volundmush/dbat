#!/usr/bin/env python3
"""The entities plan's rewrites (PORT_HISTORY.md §8.8), stage by stage.

    py/.venv/bin/python tools/entities_codemod.py rename      # E1: the classes renamed and moved to dbat.entities
    py/.venv/bin/python tools/entities_codemod.py accessors   # E3: the simple accessors made field reads and writes
    py/.venv/bin/python tools/entities_codemod.py properties  # E3: id references and player-only fields made properties
    py/.venv/bin/python tools/entities_codemod.py components  # E4: moves and walks made the components' methods
    py/.venv/bin/python tools/entities_codemod.py methods     # E5: the functions of e5_renames.py made methods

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
    lines = ['"""The game\'s entities: what has a vnum or an id (PORT_HISTORY.md §8.8). Each class lives in its own\n'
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


ACCESSORS = SRC / "entities" / "accessors.py"
LEGACY = SRC / "harness" / "legacy_api.py"
_ATOMS = (ast.Name, ast.Attribute, ast.Call, ast.Subscript)


def _plain(e: ast.AST) -> bool:
    return all(isinstance(n, (ast.Name, ast.Attribute, ast.Subscript, ast.Constant, ast.Load, ast.Store)) for n in ast.walk(e))


def inlinable() -> dict[str, tuple[str, list[str], str]]:
    """The accessors whose body is one field read (`return x.f`, `return x.a.b`, `return x.f[i]`) or one field write
    (`x.f = v`), each parameter used once: name -> (get or set, parameters, the field expression with each parameter
    a placeholder)."""
    table: dict[str, tuple[str, list[str], str]] = {}
    for f in ast.parse(ACCESSORS.read_text()).body:
        if not isinstance(f, ast.FunctionDef) or f.args.defaults or f.args.kwonlyargs or f.args.vararg:
            continue
        body = [s for s in f.body if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))]
        params = [a.arg for a in f.args.args]
        if len(body) != 1:
            continue
        s = body[0]
        if isinstance(s, ast.Return) and isinstance(s.value, (ast.Attribute, ast.Subscript)) and _plain(s.value):
            kind, field_expr, rest = "get", s.value, []
        elif (isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], (ast.Attribute, ast.Subscript))
              and _plain(s.targets[0]) and isinstance(s.value, ast.Name) and s.value.id == params[-1]):  # fmt: skip
            kind, field_expr, rest = "set", s.targets[0], [s.value.id]
        else:
            continue
        used = [n.id for n in ast.walk(field_expr) if isinstance(n, ast.Name)] + rest
        if sorted(used) != sorted(params) or len(set(used)) != len(used):
            continue
        tmpl = ast.parse(ast.unparse(field_expr), mode="eval").body
        for n in ast.walk(tmpl):
            if isinstance(n, ast.Name):
                n.id = f"__P{params.index(n.id)}__"
        table[f.name] = (kind, params, ast.unparse(tmpl))
    return table


def _arg_text(e: Edits, a: ast.expr, as_base: bool) -> str:
    t = e.text(a)
    if isinstance(a, ast.NamedExpr) or (as_base and not isinstance(a, _ATOMS)):
        return f"({t})"
    return t


def rewrite_accessors(table: dict[str, tuple[str, list[str], str]]) -> list[str]:
    """Each call of an inlinable accessor imported from dbat.entities.accessors made its field expression; a setter
    only as a statement, and not where both the target's and the value's arguments call something (the order they're
    worked out in would change). Returns what was left, for a hand."""
    left: list[str] = []
    for p in files():
        if p in (ACCESSORS, LEGACY):
            continue
        source = p.read_text()
        tree = ast.parse(source)
        imported = {a.asname or a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)
                    and n.module == "dbat.entities.accessors" for a in n.names if a.name == (a.asname or a.name)}  # fmt: skip
        defined = {n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
        names = (imported - defined) & set(table)
        if not names:
            continue
        parents: dict[ast.AST, ast.AST] = {}
        for n in ast.walk(tree):
            for c in ast.iter_child_nodes(n):
                parents[c] = n
        e = Edits(source)
        done: list[ast.Call] = []
        for n in ast.walk(tree):
            if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in names):
                continue
            kind, params, tmpl = table[n.func.id]
            where = f"{p.relative_to(PY)}:{n.lineno}"
            if n.keywords or len(n.args) != len(params) or any(isinstance(a, ast.Starred) for a in n.args):
                left.append(f"{where} {n.func.id}: unusual arguments")
                continue
            if "#" in e.text(n):
                left.append(f"{where} {n.func.id}: a comment inside the call")
                continue
            dropped = [a for i, a in enumerate(n.args) if f"__P{i}__" not in tmpl and (kind == "get" or i < len(n.args) - 1)]
            if any(not _plain(a) for a in dropped):  # an argument the field doesn't need (the world) mustn't do anything
                left.append(f"{where} {n.func.id}: an argument left out would have been worked out")
                continue
            # nested accessor calls inside the arguments: leave this one for a second pass
            if any(isinstance(x, ast.Call) and isinstance(x.func, ast.Name) and x.func.id in names
                   for a in n.args for x in ast.walk(a)):  # fmt: skip
                continue
            if kind == "get":
                out = tmpl
                for i, a in enumerate(n.args):
                    out = out.replace(f"__P{i}__", _arg_text(e, a, as_base=True))
                e.replace(n, out)
                done.append(n)
            else:
                if not isinstance(parents.get(n), ast.Expr):
                    continue  # in an expression (a lambda's): kept as a call
                target_args, value = n.args[:-1], n.args[-1]
                if any(isinstance(x, ast.Call) for x in ast.walk(value)) and any(
                    isinstance(x, ast.Call) for a in target_args for x in ast.walk(a)
                ):
                    left.append(f"{where} {n.func.id}: both sides call something")
                    continue
                out = tmpl
                for i, a in enumerate(target_args):
                    out = out.replace(f"__P{i}__", _arg_text(e, a, as_base=True))
                e.replace(n, f"{out} = {_arg_text(e, value, as_base=False)}")
                done.append(n)
        t = e.apply()
        if t != source:
            p.write_text(t)
    return left


def _referenced() -> set[str]:
    names: set[str] = set()
    for p in files():
        if p in (ACCESSORS, LEGACY):
            continue
        tree = ast.parse(p.read_text())
        imports = {id(a) for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names}
        for n in ast.walk(tree):
            if isinstance(n, ast.Name):
                names.add(n.id)
            elif isinstance(n, ast.alias) and id(n) not in imports:
                names.add(n.name)
    return names


def prune_accessors(table: dict[str, tuple[str, list[str], str]]) -> list[str]:
    """Deletes the inlined accessors nothing uses now; those the scene files call move, as they are, to
    dbat/harness/legacy_api.py."""
    sys.path.insert(0, str(PY / "src"))
    from dbat.harness.scene_names import GAME

    used = _referenced()
    source = ACCESSORS.read_text()
    tree = ast.parse(source)
    lines = source.splitlines(keepends=True)
    gone: list[str] = []
    legacy: list[str] = []
    cuts: list[tuple[int, int]] = []
    for f in tree.body:
        if isinstance(f, ast.FunctionDef) and f.name in table and f.name not in used:
            start, end = f.lineno - 1, f.end_lineno or f.lineno
            if f.name in GAME:
                legacy.append("".join(lines[start:end]))
            cuts.append((start, end))
            gone.append(f.name)
    for start, end in sorted(cuts, reverse=True):
        while end < len(lines) and lines[end].strip() == "":
            end += 1
        del lines[start:end]
    ACCESSORS.write_text("".join(lines))
    if legacy and LEGACY.exists():  # a later stage's: after the earlier ones (ruff sorts the imports it needs)
        header_end = source.index("\n\n\ndef ")
        head = source[:header_end].split('"""', 2)[2]
        old = LEGACY.read_text()
        doc_end = old.index('"""', 3) + 3
        LEGACY.write_text(old[:doc_end] + head + old[doc_end:].rstrip("\n") + "\n\n\n" + "\n\n".join(legacy))
    elif legacy:
        header_end = source.index("\n\n\ndef ")  # the accessors' module header: their imports
        head = source[:header_end].split('"""', 2)[2]  # without its docstring
        LEGACY.write_text(
            '"""The simple accessors the scene files (shared with the frozen C++) still call by their C++ names, moved '
            "here as they were\nwhen the game's code took to reading and writing the fields themselves (PORT_HISTORY.md "
            '§8.8). dbat.harness.scene_bindings\nfinds them; nothing else should use them."""' + head + "\n\n\n"
            + "\n\n".join(legacy)
        )
    return gone


def accessors() -> None:
    table = inlinable()
    print(f"{len(table)} inlinable accessors")
    left: list[str] = []
    for _ in range(4):  # nested calls (an accessor's argument another's) come out a pass at a time
        left = rewrite_accessors(table)
    gone = prune_accessors(table)
    print(f"{len(gone)} removed; left for a hand:", *sorted(set(left)), sep="\n  ")
    subprocess.run([sys.executable, "-m", "ruff", "check", "--fix", "-q", "--select", "I,F401", "src", "tests"], cwd=PY)
    subprocess.run([sys.executable, "-m", "ruff", "format", "-q", "src", "tests"], cwd=PY)


_REF = re.compile(r"return (char|obj)_by_id\(g, (\w+)\.(\w+)_uid\) if \2\.\3_uid else None")
_PS = re.compile(r'ps = ps_of\(g, ch, "(\w+)"\)\n    return ps\.\1 if ps is not None else (.+)')
CHARACTER = SRC / "entities" / "character" / "__init__.py"
OBJECT = SRC / "entities" / "object.py"


def property_accessors() -> tuple[dict[str, tuple[str, list[str], str]], dict[Path, list[str]]]:
    """The id references (char_get_fighting(g, ch) -> ch.fighting) and the player-only fields
    (char_get_gauntlet(g, ch) -> ch.gauntlet): the call table, and the properties each class gets."""
    source = ACCESSORS.read_text()
    fns = {f.name: f for f in ast.parse(source).body if isinstance(f, ast.FunctionDef)}
    table: dict[str, tuple[str, list[str], str]] = {}
    props: dict[Path, list[str]] = {CHARACTER: [], OBJECT: []}
    for name, f in fns.items():
        text = ast.get_source_segment(source, f) or ""
        setter = name.replace("_get_", "_set_")
        if setter not in fns or not name.startswith(("char_get_", "obj_get_")):
            continue
        returns = ast.unparse(f.returns) if f.returns is not None else "None"
        set_params = [a.arg for a in fns[setter].args.args]
        if m := _REF.search(text):
            field = m.group(3)
            what = "Character" if m.group(1) == "char" else "Object"
            table_name = "characters" if what == "Character" else "objects"
            props[CHARACTER if name.startswith("char_") else OBJECT].append(
                f"""    @property
    def {field}(self) -> {returns}:
        \"\"\"By id ({field}_uid): None if it's 0 or names no {what.lower()} now.\"\"\"
        return self.world.{table_name}.find(self.{field}_uid) if self.{field}_uid else None

    @{field}.setter
    def {field}(self, v: {what} | None) -> None:
        self.{field}_uid = v.id if v is not None else 0
""")
        elif m := _PS.search(text):
            field = m.group(1)
            props[CHARACTER].append(
                f"""    @property
    def {field}(self) -> {returns}:
        \"\"\"A player's; for an NPC, logged, and {m.group(2)}.\"\"\"
        ps = ps_or_log(self, "{field}")
        return ps.{field} if ps is not None else {m.group(2)}

    @{field}.setter
    def {field}(self, v: {returns}) -> None:
        ps = ps_or_log(self, "{field}")
        if ps is not None:
            ps.{field} = v
""")
        else:
            continue
        params = [a.arg for a in f.args.args]
        table[name] = ("get", params, f"__P{params.index(params[-1])}__.{field}")
        table[setter] = ("set", set_params, f"__P{len(set_params) - 2}__.{field}")
    return table, props


def add_properties(props: dict[Path, list[str]]) -> None:
    for path, code in props.items():
        if not code:
            continue
        s = path.read_text()
        anchor = "\n    @property\n    def uid(self) -> int:"
        assert s.count(anchor) == 1, path
        s = s.replace(anchor, "\n" + "\n".join(code) + anchor)
        if "ps_or_log" in "".join(code) and "def ps_or_log" not in s:
            s = s.replace("\nfrom dbat.entities.entity import Entity\n",
                          "\nfrom dbat.entities.entity import Entity\nlazy from dbat.entities.accessors import ps_or_log\n", 1)
        path.write_text(s)


def properties() -> None:
    table, props = property_accessors()
    print(f"{len(table)} accessors to properties")
    add_properties(props)
    left: list[str] = []
    for _ in range(4):
        left = rewrite_accessors(table)
    gone = prune_accessors(table)
    print(f"{len(gone)} removed; left for a hand:", *sorted(set(left)), sep="\n  ")
    subprocess.run([sys.executable, "-m", "ruff", "check", "--fix", "-q", "--select", "I,F401", "src", "tests"], cwd=PY)
    subprocess.run([sys.executable, "-m", "ruff", "format", "-q", "src", "tests"], cwd=PY)


# E4: the moves and walks made the components'. name -> (its modules, its parameters, the new text over them)
_MOVES = ("dbat.entities.relocate",)
_WALKS = ("dbat.entities.iterate",)
COMPONENT_CALLS: dict[str, tuple[tuple[str, ...], int, str]] = {
    "obj_to_char": (_MOVES, 3, "{2}.inventory.add({1})"),
    "obj_to_obj": (_MOVES, 3, "{2}.inventory.add({1})"),
    "obj_from_char": (_MOVES, 2, "{1}.leave()"),
    "obj_from_room": (_MOVES, 2, "{1}.leave()"),
    "obj_from_obj": (_MOVES, 2, "{1}.leave()"),
    "equip_char": (_MOVES, 4, "{1}.equipment.equip({2}, {3})"),
    "unequip_char": (_MOVES, 3, "{1}.equipment.unequip({2})"),
    "char_from_room": (_MOVES, 2, "{1}.leave()"),
    "char_inventory": (_WALKS, 2, "{1}.inventory"),
    "obj_contents": (_WALKS, 2, "{1}.inventory"),
    "char_followers": (_WALKS, 2, "{1}.followers"),
}
# the walks handed a raw list: which component that list is, by the field it's read from
_LIST_OF = {"carrying": "inventory", "contains": "inventory", "contents": "inventory", "people": "occupants",
            "follower_ids": "followers"}  # fmt: skip
LIST_CALLS: dict[str, tuple[int, str]] = {
    "first_obj": (2, "{L}.first()"),
    "first_char": (2, "{L}.first()"),
    "obj_list": (2, "{L}"),
    "char_list": (2, "{L}"),
    "obj_list_from": (3, "{L}.starting_at({2})"),
    "char_list_from": (3, "{L}.starting_at({2})"),
}


def rewrite_components() -> list[str]:
    left: list[str] = []
    for p in files():
        if p.name in ("relocate.py", "iterate.py", "components.py", "legacy_api.py"):
            continue
        source = p.read_text()
        tree = ast.parse(source)
        imported = {a.asname or a.name: n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)
                    for a in n.names}  # fmt: skip
        e = Edits(source)
        for n in ast.walk(tree):
            if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Name)) or n.keywords:
                continue
            name = n.func.id
            where = f"{p.relative_to(PY)}:{n.lineno} {name}"
            if name in COMPONENT_CALLS and imported.get(name) in COMPONENT_CALLS[name][0]:
                _, count, tmpl = COMPONENT_CALLS[name]
            elif name in LIST_CALLS and imported.get(name) in _WALKS:
                count, tmpl = LIST_CALLS[name]
                lst = n.args[1] if len(n.args) > 1 else None
                if not (isinstance(lst, ast.Attribute) and lst.attr in _LIST_OF):
                    left.append(f"{where}: a list not read from an entity's field")
                    continue
                tmpl = tmpl.replace("{L}", f"{_arg_text(e, lst.value, as_base=True)}.{_LIST_OF[lst.attr]}")
            else:
                continue
            if len(n.args) != count or any(isinstance(a, ast.Starred) for a in n.args) or "#" in e.text(n):
                left.append(f"{where}: unusual arguments")
                continue
            if not _plain(n.args[0]):  # the world, which the new form doesn't take
                left.append(f"{where}: the world argument does something")
                continue
            if any(isinstance(x, ast.Call) and isinstance(x.func, ast.Name)
                   and (x.func.id in COMPONENT_CALLS or x.func.id in LIST_CALLS) for a in n.args for x in ast.walk(a)):
                continue  # an inner one first, next pass
            out = tmpl
            for i, a in enumerate(n.args):
                out = out.replace(f"{{{i}}}", _arg_text(e, a, as_base=tmpl.startswith(f"{{{i}}}.")))
            e.replace(n, out)
        t = e.apply()
        if t != source:
            p.write_text(t)
    return left


def components() -> None:
    left: list[str] = []
    for _ in range(4):
        left = rewrite_components()
    print("left for a hand:", *sorted(set(left)), sep="\n  ")
    subprocess.run([sys.executable, "-m", "ruff", "check", "--fix", "-q", "--select", "I,F401", "src", "tests"], cwd=PY)
    subprocess.run([sys.executable, "-m", "ruff", "format", "-q", "src", "tests"], cwd=PY)


def main() -> None:
    match sys.argv[1:]:
        case ["components"]:
            components()
        case ["methods"]:
            import e5_methods

            e5_methods.main()
        case ["rename"]:
            rename()
        case ["accessors"]:
            accessors()
        case ["properties"]:
            properties()
        case _:
            sys.exit(__doc__)


if __name__ == "__main__":
    main()

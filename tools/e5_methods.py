"""E5 (PORT_HISTORY.md §8.8): the functions of tools/e5_renames.py made methods, and their calls made method calls.

    py/.venv/bin/python tools/entities_codemod.py methods

1. Each function moves into its class: a Character mixin (dbat/entities/character/<group>.py, class <Group>, or
   <Group>Template where its receiver is a MobTemplate), Object or ObjectTemplate, Room, Zone, GameWorld, Sensei or
   Race. Its receiver (the first parameter of the class's type) becomes self, `g` goes (`g = self.world` where the
   body uses it), and the module-level names its body uses come with it as lazy imports. A private module-level
   name a moved body needs is made public where it is.
2. Every call `old(g, recv, *rest)` becomes `recv.new(*rest)`; TO_FIELD's become the field, REPLACED's the other
   function. What can't be done so (a function passed as a value) is listed for a hand.
3. The scene files' names among them get wrappers in dbat/harness/legacy_api.py.
"""

from __future__ import annotations

import ast
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e5_renames as R  # noqa: E402
from races_codemod import Edits  # noqa: E402

PY = Path(os.environ.get("DBAT_PY", Path(__file__).resolve().parent.parent / "py"))
SRC = PY / "src" / "dbat"
CHAR_DIR = SRC / "entities" / "character"

SOURCES = ["entities/character_utils.py", "entities/accessors.py", "entities/room_utils.py",
           "entities/object_utils.py", "entities/objects.py", "entities/extract.py", "entities/affect.py",
           "entities/characters.py", "entities/zone_utils.py", "entities/relocate.py", "entities/iterate.py",
           "db/reset.py"]  # fmt: skip
SOURCE_MODULES = {f"dbat.{s[:-3].replace('/', '.')}": SRC / s for s in SOURCES}

CHAR_GROUPS = ["VITALS", "CARRYING", "SKILLS", "SENSES", "APPEARANCE", "BODY", "FORMS", "COMBAT", "FOLLOWING",
               "PLACES", "STATUS", "AFFECTS", "LIFECYCLE"]  # fmt: skip
# a dedupe: the first of these keeps its body under the new name, the rest go
SHARED = {"has_class_ranks"}
HAND = {"is_shadow_dragon"}  # written by hand after the move (one method for seven)


@dataclass
class Target:
    file: Path
    cls: str
    mixin: bool  # a mixin file (made here): its methods annotate self
    self_type: str


@dataclass
class Move:
    old: str
    new: str
    source: Path
    fn: ast.FunctionDef
    target: Target
    recv: str  # the receiver parameter
    params: list[str] = field(default_factory=list)


def _receiver(fn: ast.FunctionDef, types: tuple[str, ...]) -> str:
    for a in fn.args.args:
        ann = ast.unparse(a.annotation) if a.annotation is not None else ""
        if any(re.fullmatch(rf"{t}( \| None)?", ann) for t in types):
            return a.arg
    raise SystemExit(f"{fn.name}: no parameter of {types}")


def plan() -> tuple[list[Move], dict[str, Path]]:
    fns: dict[str, tuple[Path, ast.FunctionDef]] = {}
    for path in SOURCE_MODULES.values():
        for n in ast.parse(path.read_text()).body:
            if isinstance(n, ast.FunctionDef):
                fns.setdefault(n.name, (path, n))
    moves: list[Move] = []
    for group in CHAR_GROUPS:
        for old, new in getattr(R, group).items():
            path, fn = fns[old]
            recv = _receiver(fn, ("Character", "MobTemplate"))
            ann = ast.unparse(next(a.annotation for a in fn.args.args if a.arg == recv) or ast.Name("Character"))
            template = ann.startswith("MobTemplate")
            name = group.title() + ("Template" if template else "")
            moves.append(Move(old, new, path, fn, Target(CHAR_DIR / f"{group.lower()}.py", name, True,
                                                         "MobTemplate" if template else "Character"), recv))
    # ROOM's take a vnum (rooms are referred to by vnum): their Room methods are written by hand, the vnum helpers
    # kept to call them
    entity = {"OBJECT": (("Object", "ObjectTemplate"), SRC / "entities/object.py"),
              "ZONE": (("Zone",), SRC / "entities/zone.py"),
              "WORLD": (("GameWorld",), SRC / "structs.py"), "SENSEI": (("Sensei",), SRC / "senseis.py"),
              "RACE": (("Race",), SRC / "races.py")}  # fmt: skip
    for table, (types, file) in entity.items():
        for old, new in getattr(R, table).items():
            path, fn = fns[old]
            recv = _receiver(fn, types)
            ann = ast.unparse(next(a.annotation for a in fn.args.args if a.arg == recv) or ast.Name(types[0]))
            cls = ann.split(" ")[0]
            moves.append(Move(old, new, path, fn, Target(file, cls, False, cls), recv))
    for m in moves:
        m.params = [a.arg for a in m.fn.args.args]
    return moves, {k: v for k, (v, _) in fns.items()}


def _bound_at_module(tree: ast.Module) -> dict[str, ast.stmt]:
    out: dict[str, ast.stmt] = {}
    for n in tree.body:
        if isinstance(n, ast.ImportFrom | ast.Import):
            for a in n.names:
                out[(a.asname or a.name).split(".")[0]] = n
        elif isinstance(n, ast.FunctionDef | ast.ClassDef):
            out[n.name] = n
        elif isinstance(n, ast.Assign | ast.AnnAssign):
            targets = n.targets if isinstance(n, ast.Assign) else [n.target]
            for t in targets:
                if isinstance(t, ast.Name):
                    out[t.id] = n
        elif isinstance(n, ast.TypeAlias):
            out[n.name.id] = n
        elif isinstance(n, ast.If):  # if TYPE_CHECKING:
            for s in n.body:
                if isinstance(s, ast.ImportFrom | ast.Import):
                    for a in s.names:
                        out[(a.asname or a.name).split(".")[0]] = s
    return out


def method_text(m: Move, source: str) -> tuple[str, set[str]]:
    """The method's text (at class-body indentation) and the names its body uses."""
    fn = m.fn
    seg = lambda node: ast.get_source_segment(source, node) or ""  # noqa: E731
    args = fn.args
    pos = args.args
    defaults = [None] * (len(pos) - len(args.defaults)) + list(args.defaults)
    parts: list[str] = []
    self_ann = f": {m.target.self_type}" if m.target.mixin else ""
    parts.append(f"self{self_ann}")
    for a, d in zip(pos, defaults, strict=True):
        if a.arg == m.recv or (a.arg == "g" and m.recv != "g"):
            continue
        parts.append(seg(a) + (f" = {seg(d)}" if d is not None else ""))
    if args.vararg is not None:
        parts.append("*" + seg(args.vararg))
    for a, d in zip(args.kwonlyargs, args.kw_defaults, strict=True):
        parts.append(seg(a) + (f" = {seg(d)}" if d is not None else ""))
    returns = f" -> {seg(fn.returns)}" if fn.returns is not None else ""
    lines = source.splitlines(keepends=True)
    first = fn.body[0]
    body_lines = lines[first.lineno - 1 : fn.end_lineno]
    body = "".join(body_lines)
    # the receiver made self, by position
    base = sum(len(x) for x in lines[: first.lineno - 1])
    edits: list[tuple[int, int, str]] = []
    used: set[str] = set()
    uses_g = False
    for n in ast.walk(fn):
        if isinstance(n, ast.Name):
            used.add(n.id)
            if n.id == m.recv:
                a = sum(len(x) for x in lines[: n.lineno - 1]) + len(lines[n.lineno - 1].encode()[: n.col_offset].decode())
                edits.append((a - base, a - base + len(n.id), "self"))
            if n.id == "g" and m.recv != "g" and n.lineno >= first.lineno:
                uses_g = True
    for a, b, t in sorted(edits, reverse=True):
        if a >= 0:
            body = body[:a] + t + body[b:]
    body = "".join("    " + x if x.strip() else x for x in body.splitlines(keepends=True))
    if uses_g and "g" in m.params:
        # after the docstring, if there is one
        doc = isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str)
        if doc:
            doc_end = (first.end_lineno or first.lineno) - first.lineno + 1
            bl = body.splitlines(keepends=True)
            body = "".join(bl[:doc_end]) + "        g = self.world\n" + "".join(bl[doc_end:])
        else:
            body = "        g = self.world\n" + body
    head = f"    def {m.new}({', '.join(parts)}){returns}:\n"
    return head + body, used


def build() -> tuple[list[Move], list[str]]:
    moves, where = plan()
    report: list[str] = []
    by_source: dict[Path, list[Move]] = {}
    for m in moves:
        by_source.setdefault(m.source, []).append(m)
    moved_names = {m.old for m in moves}
    texts: dict[str, str] = {}  # old -> method text
    imports_for: dict[Path, dict[str, str]] = {}  # target file -> name -> import line
    publicize: dict[Path, set[str]] = {}  # source -> private names to make public
    for source, ms in by_source.items():
        src = source.read_text()
        tree = ast.parse(src)
        bound = _bound_at_module(tree)
        module = "dbat." + str(source.relative_to(SRC))[:-3].replace("/", ".")
        for m in ms:
            if m.new.split("(")[0] in HAND or (m.new in SHARED and m.new in {t.split("::")[1] for t in texts if "::" in t}):
                texts[m.old] = ""
                continue
            text, used = method_text(m, src)
            texts[m.old] = text
            texts[f"{m.target.file}::{m.new}"] = text
            imp = imports_for.setdefault(m.target.file, {})
            for name in used - {m.recv, "g", "self"}:
                node = bound.get(name)
                if node is None or name in moved_names:
                    continue
                if isinstance(node, ast.ImportFrom) and node.module and node.module != "__future__":
                    alias = next(a for a in node.names if (a.asname or a.name) == name)
                    as_ = f" as {alias.asname}" if alias.asname else ""
                    imp[name] = f"lazy from {node.module} import {alias.name}{as_}"
                elif isinstance(node, ast.Import):
                    imp[name] = f"lazy import {name}"
                else:  # the source module's own: a function that stays, a constant, a class
                    public = R.PUBLIC_NAMES.get(name, name.lstrip("_"))
                    if public != name:
                        publicize.setdefault(source, set()).add(name)
                    imp[public] = f"lazy from {module} import {public}"
                    if public != name:
                        texts[m.old] = re.sub(rf"(?<![\w.]){re.escape(name)}\b", public, texts[m.old])
                        texts[f"{m.target.file}::{m.new}"] = texts[m.old]
    legacy = legacy_wrappers(moves)
    # 1. cut the moved functions from their sources (and those TO_FIELD and REPLACED retire), make the private names
    # the moved bodies use public
    gone = set(R.TO_FIELD) | set(R.REPLACED)
    for path in SOURCE_MODULES.values():
        by_source.setdefault(path, [])
    for source, ms in by_source.items():
        src = source.read_text()
        lines = src.splitlines(keepends=True)
        cuts = []
        for m in ms:
            start = m.fn.lineno - 1
            end = m.fn.end_lineno or m.fn.lineno
            cuts.append((start, end))
        for n in ast.parse(src).body:
            if isinstance(n, ast.FunctionDef) and n.name in gone:
                cuts.append((n.lineno - 1, n.end_lineno or n.lineno))
        for start, end in sorted(cuts, reverse=True):
            while end < len(lines) and lines[end].strip() == "":
                end += 1
            del lines[start:end]
        out = "".join(lines)
        for name in sorted(publicize.get(source, ()), key=len, reverse=True):
            out = re.sub(rf"(?<![\w.]){re.escape(name)}\b", R.PUBLIC_NAMES.get(name, name.lstrip("_")), out)
        retired = {m.old for m in ms} | gone
        tree_out = ast.parse(out)
        for n in tree_out.body:
            if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "__all__" for t in n.targets):
                assert isinstance(n.value, ast.List)
                keep = [e.value for e in n.value.elts if isinstance(e, ast.Constant) and e.value not in retired]
                publics = {R.PUBLIC_NAMES.get(x, x.lstrip("_")) for x in publicize.get(source, ())}
                keep = sorted(set(keep) | publics)
                e = Edits(out)
                e.replace(n.value, "[" + ", ".join(f'"{k}"' for k in keep) + "]")
                out = e.apply()
                break
        source.write_text(out)
    write_legacy(legacy)
    # 2. the methods into their classes
    by_target: dict[tuple[Path, str], list[Move]] = {}
    for m in moves:
        by_target.setdefault((m.target.file, m.target.cls), []).append(m)
    for file in sorted({f for f, _ in by_target}):
        classes = {c: ms for (f, c), ms in by_target.items() if f == file}
        methods = {
            c: [texts[f"{file}::{new}"] for new in dict.fromkeys(m.new for m in ms) if texts.get(f"{file}::{new}")]
            for c, ms in classes.items()
        }
        imports = sorted(set(imports_for.get(file, {}).values()))
        if file.parent == CHAR_DIR and not file.exists():
            group = file.stem
            body = [f'"""Character methods: {group} (PORT_HISTORY.md §8.8). A mixin: Character (or MobTemplate, for the\n'
                    f'*Template class) inherits it; its methods annotate self as that class, which pyright allows only\n'
                    f'with reportGeneralTypeIssues off here."""\n\n'
                    "# pyright: reportGeneralTypeIssues=false\n\nfrom __future__ import annotations\n\n"
                    "from typing import TYPE_CHECKING\n\n"]  # fmt: skip
            body += [line + "\n" for line in imports]
            imported_names = {line.split(" import ")[1].split(" as ")[-1] for line in imports}
            checker = [c for c in ("Character", "MobTemplate") if c not in imported_names]
            if checker:
                body.append(f"\nif TYPE_CHECKING:\n    from dbat.entities import {', '.join(checker)}\n\n")
            body.append("__all__ = [" + ", ".join(f'"{c}"' for c in sorted(classes)) + "]\n")
            for c in sorted(classes):
                body.append(f"\n\nclass {c}:\n    __slots__ = ()\n\n" + "\n".join(methods[c]))
            file.write_text("".join(body))
        else:
            s = file.read_text()
            tree = ast.parse(s)
            lines = s.splitlines(keepends=True)
            inserts = []
            for c, texts_c in methods.items():
                node = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == c)
                inserts.append((node.end_lineno or node.lineno, "\n" + "\n".join(texts_c)))
            for at, text in sorted(inserts, reverse=True):
                lines.insert(at, text)
            s = "".join(lines)
            have = _bound_at_module(ast.parse(s))
            wanted = [line for line in imports if line.split(" import ")[1].split(" as ")[-1] not in have]
            if wanted:
                anchor = re.search(r"^from __future__ import annotations\n", s, re.M)
                assert anchor is not None, file
                s = s[: anchor.end()] + "\n" + "\n".join(wanted) + "\n" + s[anchor.end() :]
            file.write_text(s)
    return moves, report


def legacy_wrappers(moves: list[Move]) -> dict[str, tuple[str, set[str], Path]]:
    """For each moved name the scene files call: a function of its old signature calling the method."""
    sys.path.insert(0, str(PY / "src"))
    from dbat.harness.scene_names import GAME

    out: dict[str, tuple[str, set[str], Path]] = {}
    for m in moves:
        if m.old not in GAME:
            continue
        src = m.source.read_text()
        lines = src.splitlines(keepends=True)
        head = "".join(lines[m.fn.lineno - 1 : m.fn.body[0].lineno - 1]).rstrip()
        rest = [a for a in m.params if a not in (m.recv, "g")]
        if m.fn.args.vararg is not None:
            rest.append("*" + m.fn.args.vararg.arg)
        call = f"{m.recv}.{m.new}" if "(" in m.new else f"{m.recv}.{m.new}({', '.join(rest)})"
        returns = m.fn.returns is not None and ast.unparse(m.fn.returns) != "None"
        used = {n.id for n in ast.walk(m.fn.args) if isinstance(n, ast.Name)}
        if m.fn.returns is not None:
            used |= {n.id for n in ast.walk(m.fn.returns) if isinstance(n, ast.Name)}
        out[m.old] = (f"{head}\n    {'return ' if returns else ''}{call}\n", used, m.source)
    return out


def write_legacy(legacy: dict[str, tuple[str, set[str], Path]]) -> None:
    if not legacy:
        return
    path = SRC / "harness" / "legacy_api.py"
    s = path.read_text()
    have = _bound_at_module(ast.parse(s))
    imports: set[str] = set()
    for _, used, source in legacy.values():
        bound = _bound_at_module(ast.parse(source.read_text()))
        for name in used - set(have):
            node = bound.get(name)
            if isinstance(node, ast.ImportFrom) and node.module:
                imports.add(f"from {node.module} import {name}")
    doc_end = s.index('"""', 3) + 3
    s = s[:doc_end] + "\n\n" + "\n".join(sorted(imports)) + s[doc_end:]
    s = s.rstrip("\n") + "\n\n\n" + "\n\n".join(text for text, _, _ in legacy.values())
    path.write_text(s)


# ---- the calls -------------------------------------------------------------------------------------------------


def _has_comment(text: str) -> bool:
    import io
    import tokenize

    try:
        return any(t.type == tokenize.COMMENT for t in tokenize.generate_tokens(io.StringIO(text).readline))
    except (tokenize.TokenError, SyntaxError):
        return True


def _plain(e: ast.AST) -> bool:
    return all(isinstance(n, ast.Name | ast.Attribute | ast.Subscript | ast.Constant | ast.Load) for n in ast.walk(e))


_ATOMS = (ast.Name, ast.Attribute, ast.Call, ast.Subscript)


def _text(e: Edits, a: ast.expr, as_base: bool) -> str:
    t = e.text(a)
    return f"({t})" if as_base and not isinstance(a, _ATOMS) else t


def rewrite_calls(moves: list[Move], passes: int = 6) -> list[str]:
    spec = {m.old: m for m in moves}
    names = set(spec) | set(R.TO_FIELD) | set(R.REPLACED)
    left: list[str] = []
    files = sorted([*SRC.rglob("*.py"), *(PY / "tests").rglob("*.py")])
    for _ in range(passes):
        left = []
        for p in files:
            source = p.read_text()
            if not any(n in source for n in names):
                continue
            tree = ast.parse(source)
            imported = {a.asname or a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)
                        and n.module in SOURCE_MODULES for a in n.names}  # fmt: skip
            bound = set(_bound_at_module(tree))  # a module-level name of that name is another's
            known = {n for n in names if n in imported or n not in bound}
            aliases = {a.asname or a.name for x in ast.walk(tree) if isinstance(x, ast.ImportFrom) and x.module
                       and any(f"{x.module}.{a.name}" in SOURCE_MODULES for a in x.names) for a in x.names
                       if f"{x.module}.{a.name}" in SOURCE_MODULES}  # fmt: skip
            aliases |= {a.asname for x in ast.walk(tree) if isinstance(x, ast.Import) for a in x.names
                        if a.name in SOURCE_MODULES and a.asname}  # fmt: skip
            if not known and not aliases:
                continue
            parents: dict[ast.AST, ast.AST] = {}
            for n in ast.walk(tree):
                for c in ast.iter_child_nodes(n):
                    parents[c] = n
            e = Edits(source)
            for n in ast.walk(tree):
                if isinstance(n, ast.Name) and n.id in known:
                    name = n.id
                elif (isinstance(n, ast.Attribute) and n.attr in names and isinstance(n.value, ast.Name)
                      and n.value.id in aliases):  # fmt: skip
                    name = n.attr
                else:
                    continue
                call = parents.get(n)
                where = f"{p.relative_to(PY)}:{n.lineno} {name}"
                if isinstance(parents.get(n), ast.alias | ast.ImportFrom):
                    continue
                if not (isinstance(call, ast.Call) and call.func is n):
                    left.append(f"{where}: used as a value")
                    continue
                if any(isinstance(x, ast.Call) and (isinstance(x.func, ast.Name) and x.func.id in known
                       or isinstance(x.func, ast.Attribute) and x.func.attr in names)
                       for a in [*call.args, *(k.value for k in call.keywords)] for x in ast.walk(a)):  # fmt: skip
                    continue  # an inner one first
                if _has_comment(e.text(call)):
                    left.append(f"{where}: a comment inside the call")
                    continue
                if name in R.REPLACED:
                    out = R.REPLACED[name]
                    for i, a in enumerate(call.args):
                        out = out.replace(f"{{{i}}}", e.text(a))
                    e.replace(call, out)
                    continue
                if name in R.TO_FIELD:
                    fn_params = _params_of(name)
                    args = dict(zip(fn_params, call.args, strict=False))
                    recv = next((args[q] for q in fn_params if q != "g"), None)
                    if recv is None or ("g" in args and not _plain(args["g"])):
                        left.append(f"{where}: unusual arguments")
                        continue
                    tmpl = R.TO_FIELD[name]
                    out = f"{_text(e, recv, True)}.{tmpl}"
                    for q, a in args.items():
                        out = out.replace("{" + q + "}", e.text(a))
                    if " = " in tmpl and not isinstance(parents.get(call), ast.Expr):
                        left.append(f"{where}: a setter in an expression")
                        continue
                    e.replace(call, out)
                    continue
                m = spec[name]
                stars = [i for i, a in enumerate(call.args) if isinstance(a, ast.Starred)]
                if stars and stars[0] <= m.params.index(m.recv):
                    left.append(f"{where}: a *argument before the receiver")
                    continue
                if call.keywords and any(k.arg in (m.recv, "g") for k in call.keywords):
                    left.append(f"{where}: the receiver passed by name")
                    continue
                args = dict(zip(m.params, call.args, strict=False))
                if m.recv not in args:
                    left.append(f"{where}: no receiver")
                    continue
                if "g" in args and m.recv != "g" and not _plain(args["g"]):
                    left.append(f"{where}: the world argument does something")
                    continue
                dropped = {m.recv, "g"}
                rest = [e.text(a) for q, a in args.items() if q not in dropped]
                rest += [e.text(a) for a in call.args[len(m.params) :]]  # what a *args takes
                if stars:  # f(g, ch, *rest): the star is among args already (zip stops at the shorter)
                    rest = [e.text(a) for a in call.args[m.params.index(m.recv) + 1 :]]
                rest += [f"{k.arg}={e.text(k.value)}" if k.arg else f"**{e.text(k.value)}" for k in call.keywords]
                new = m.new
                if "(" in new:  # is_shadow_dragon(3)
                    e.replace(call, f"{_text(e, args[m.recv], True)}.{new}")
                    continue
                e.replace(call, f"{_text(e, args[m.recv], True)}.{new}({', '.join(rest)})")
            t = e.apply()
            if t != source:
                p.write_text(t)
    return left


_PARAMS: dict[str, list[str]] = {}


def _params_of(name: str) -> list[str]:
    if not _PARAMS:
        for path in SOURCE_MODULES.values():
            for n in ast.parse(path.read_text()).body:
                if isinstance(n, ast.FunctionDef):
                    _PARAMS[n.name] = [a.arg for a in n.args.args]
    return _PARAMS[name]


def drop_unused_world(files: list[Path]) -> None:
    """`g = self.world` where the method no longer uses g (the calls that did took the world away)."""
    for p in files:
        if not p.exists():
            continue
        src = p.read_text()
        tree = ast.parse(src)
        lines = src.splitlines(keepends=True)
        dead: list[int] = []
        for fn in ast.walk(tree):
            if not isinstance(fn, ast.FunctionDef):
                continue
            for st in fn.body:
                if (isinstance(st, ast.Assign) and ast.unparse(st) == "g = self.world"):
                    uses = [x for x in ast.walk(fn) if isinstance(x, ast.Name) and x.id == "g" and isinstance(x.ctx, ast.Load)]
                    if not uses:
                        dead.append(st.lineno - 1)
        for i in sorted(dead, reverse=True):
            del lines[i]
        p.write_text("".join(lines))


def main() -> None:
    for name in [*R.TO_FIELD, *R.REPLACED]:
        _params_of(name)  # before the move takes them away
    moves, report = build()
    left = rewrite_calls(moves)
    drop_unused_world(sorted({m.target.file for m in moves}))
    print(f"{len(moves)} moved; left for a hand:", *sorted(set(left)), *report, sep="\n  ")
    subprocess.run([sys.executable, "-m", "ruff", "check", "--fix", "-q", "--select", "I,F401", "src", "tests"], cwd=PY)
    subprocess.run([sys.executable, "-m", "ruff", "format", "-q", "src", "tests"], cwd=PY)


if __name__ == "__main__":
    main()

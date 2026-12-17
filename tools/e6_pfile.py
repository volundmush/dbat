"""E6 (PORT_HISTORY.md §8.8): the pfile tags that read and write one field of the character, made declarative.

    py/.venv/bin/python tools/e6_pfile.py

A tag whose reader is `lambda r: char_set_x(r.ch, <value>)` (one of accessors.py's setters, used here as a value)
names the field instead: int_field("Sex ", "sex", PFDEF_SEX), text_field("Voic", "voice"). Its writer is generated
when it is the usual one for that field (written unless it's the default, or always, or text unless empty); else
it's kept, and only the reader changes.
"""

from __future__ import annotations

import ast
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from races_codemod import Edits  # noqa: E402

PY = Path(os.environ.get("DBAT_PY", Path(__file__).resolve().parent.parent / "py"))
PFILE = PY / "src/dbat/db/players/pfile.py"
ACCESSORS = PY / "src/dbat/entities/accessors.py"

HELPERS = '''

def _path_get(ch: Character, path: str) -> Any:
    """ch's field at path: "gold", "real_abils.str", "genome[0]" (a property reads through its getter)."""
    obj: Any = ch
    for part in path.split("."):
        name, _, index = part.partition("[")
        obj = getattr(obj, name)
        if index:
            obj = obj[int(index[:-1])]
    return obj


def _path_set(ch: Character, path: str, v: object) -> None:
    """ch's field at path set to v (a property's setter runs, and so whatever it tells clients)."""
    *outer, last = path.split(".")
    obj: Any = _path_get(ch, ".".join(outer)) if outer else ch
    name, _, index = last.partition("[")
    if index:
        getattr(obj, name)[int(index[:-1])] = v
    else:
        setattr(obj, name, v)


_ALWAYS = object()  # int_field's default for a tag written whatever its value


def int_field(tag: str, path: str, default: object = _ALWAYS,
              read: Callable[[pfile_reader], object] = pfile_reader.as_int) -> pfile_tag:  # fmt: skip
    """A tag holding one field of the character, by its path: written unless it's the default (or always)."""
    if default is _ALWAYS:
        return pfile_tag(tag, lambda r: _path_set(r.ch, path, read(r)), lambda w, t: w.number(t, _path_get(w.ch, path)))
    return pfile_tag(
        tag, lambda r: _path_set(r.ch, path, read(r)), lambda w, t: w.unless(t, _path_get(w.ch, path), default)  # type: ignore[arg-type]
    )


def text_field(tag: str, path: str, *, always: bool = False) -> pfile_tag:
    """A tag holding one text field of the character: written unless it's empty (or always)."""
    if always:
        return pfile_tag(tag, lambda r: _path_set(r.ch, path, r.value), lambda w, t: w.text(t, _path_get(w.ch, path)))
    return pfile_tag(tag, lambda r: _path_set(r.ch, path, r.value), lambda w, t: w.text_unless_empty(t, _path_get(w.ch, path)))


def field_tag(tag: str, path: str, read: Callable[[pfile_reader], object],
              write: Callable[[pfile_writer, str], object] | None) -> pfile_tag:  # fmt: skip
    """A tag holding one field of the character, read by read, written by write (None: only read, from older files)."""
    return pfile_tag(tag, lambda r: _path_set(r.ch, path, read(r)), write)
'''


def setter_paths() -> dict[str, tuple[str, list[str]]]:
    """accessors.py's setters: name -> (the field path with its parameters as placeholders, the parameters)."""
    out: dict[str, tuple[str, list[str]]] = {}
    src = ACCESSORS.read_text()
    for f in ast.parse(src).body:
        if not isinstance(f, ast.FunctionDef) or "_set_" not in f.name:
            continue
        params = [a.arg for a in f.args.args]
        body = [s for s in f.body if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))]
        target: ast.expr | None = None
        if len(body) == 1 and isinstance(body[0], ast.Assign):
            target = body[0].targets[0]
        elif len(body) == 2 and isinstance(body[1], ast.If):  # ps = ps_of(...); if ps is not None: ps.x = v
            inner = body[1].body[0]
            if isinstance(inner, ast.Assign) and isinstance(inner.targets[0], ast.Attribute):
                out[f.name] = (inner.targets[0].attr, params)  # the property of that name
            continue
        if target is None:
            continue
        text = ast.unparse(target)
        if not text.startswith("ch."):
            continue
        out[f.name] = (text[3:], params)
    return out


def _read_text(e: Edits, value: ast.expr) -> str:
    t = e.text(value)
    if t == "r.as_int()":
        return ""
    if t == "r.as_llong()":
        return "pfile_reader.as_llong"
    return f"lambda r: {t}"


def main() -> None:
    paths = setter_paths()
    src = PFILE.read_text()
    tree = ast.parse(src)
    table = next(n for n in tree.body if isinstance(n, ast.AnnAssign) and ast.unparse(n.target) == "PFILE_TAGS")
    assert isinstance(table.value, ast.Tuple)
    e = Edits(src)
    done = kept = 0
    for call in table.value.elts:
        assert isinstance(call, ast.Call)
        tag = e.text(call.args[0])
        reader = call.args[1]
        writer = call.args[2] if len(call.args) > 2 else None
        if not (isinstance(reader, ast.Lambda) and isinstance(reader.body, ast.Call)
                and isinstance(reader.body.func, ast.Name) and reader.body.func.id in paths):  # fmt: skip
            continue
        path, params = paths[reader.body.func.id]
        args = dict(zip(params, reader.body.args, strict=True))
        value = args[params[-1]]
        # an index parameter (char_set_genome(ch, i, v)) made part of the path
        for q, a in args.items():
            if q in ("g", "ch", params[-1]):
                continue
            path = path.replace(f"[{q}]", f"[{e.text(a)}]")
        if not re.fullmatch(r"[\w.]+(\[\d+\])?", path):
            continue  # an index by name (HUNGER): kept as it is
        read = _read_text(e, value)
        wtext = e.text(writer) if writer is not None else "None"
        field_ref = "w.ch." + path
        m_unless = re.fullmatch(r"lambda w, t: w\.unless\(t, (.+?), (.+)\)", wtext)
        if m_unless and m_unless.group(1) == field_ref:
            default = m_unless.group(2)
            extra = f", read={read}" if read else ""
            new = f'int_field({tag}, "{path}", {default}{extra})'
        elif wtext == f"lambda w, t: w.number(t, {field_ref})" and read in ("", "pfile_reader.as_llong", "lambda r: c_atol(r.value)"):
            extra = f", read={read}" if read else ""
            new = f'int_field({tag}, "{path}"{extra})'
        elif e.text(value) == "r.value" and wtext == f"lambda w, t: w.text_unless_empty(t, {field_ref})":
            new = f'text_field({tag}, "{path}")'
        elif e.text(value) == "r.value" and wtext == f"lambda w, t: w.text(t, {field_ref})":
            new = f'text_field({tag}, "{path}", always=True)'
        else:
            new = f'field_tag({tag}, "{path}", {read or "pfile_reader.as_int"}, {wtext})'
            kept += 1
        e.replace(call, new)
        done += 1
    out = e.apply()
    anchor = "\n\n# In the order they are written\n"
    assert anchor in out
    out = out.replace(anchor, HELPERS + anchor, 1)
    if "from typing import" in out and "Any" not in out.split("from typing import")[1].split("\n")[0]:
        out = out.replace("from typing import ", "from typing import Any, ", 1)
    elif "from typing import" not in out:
        out = out.replace("from __future__ import annotations\n", "from __future__ import annotations\n\nfrom typing import Any\n", 1)
    PFILE.write_text(out)
    print(f"{done} tags made declarative ({kept} keeping their writer)")


if __name__ == "__main__":
    main()

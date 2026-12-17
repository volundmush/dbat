"""fix_imports.py FILE... (run from py/: uv run python ../tools/fix_imports.py FILE...): adds imports for the names a draft port uses but doesn't define (ruff's F821), from where
the port defines them: dbat.consts for a constant, else the module of the port's function of that name (the generated
accessors last, as dbat.harness.scene_bindings finds them). Prints what it couldn't find. (PORT_HISTORY.md P5, with
tools/cpp2py.py.)"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from collections import defaultdict

from dbat import consts

STRUCTS = "dbat.structs"


def undefined(path: str) -> set[str]:
    res = subprocess.run(["ruff", "check", "--select", "F821", "--output-format", "json", path], capture_output=True,
                         text=True, check=False)  # fmt: skip
    return {re.search(r"`(\w+)`", d["message"])[1] for d in json.loads(res.stdout or "[]")}  # type: ignore[index]


# Names that two modules have, and the one to import from: structs.py's copy of a header's struct is dead weight
PREFERRED = {"act_msgs": "dbat.net.messages"}


def where(name: str) -> str | None:
    import dbat.structs as structs
    import dbat.vnum as vnums

    def ours(mod: object) -> bool:
        """Whether mod has name as its own, not something it imported from elsewhere (dataclass, Callable...)."""
        if not hasattr(mod, name):
            return False
        origin = getattr(getattr(mod, name), "__module__", None)
        return not isinstance(origin, str) or origin.startswith("dbat")

    if name in PREFERRED:
        return PREFERRED[name]
    if ours(consts):
        return "dbat.consts"
    if ours(structs) and isinstance(getattr(structs, name), type):
        return STRUCTS
    if ours(vnums):
        return "dbat.vnum"
    fn = _index().get(name)
    return fn.__module__ if fn is not None else None


_found: dict[str, str] = {}


def _index() -> dict:
    """The port's functions by name, as dbat.harness.scene_bindings's game_index() has them, passing over a module
    that doesn't import (the draft being fixed, say)."""
    import importlib
    import inspect
    import pkgutil

    import dbat

    if _found:
        return _found
    late: dict = {}
    for m in pkgutil.walk_packages(dbat.__path__, "dbat."):
        if m.name.startswith("dbat.harness"):
            continue
        try:
            mod = importlib.import_module(m.name)
        except Exception as e:  # noqa: BLE001
            print(f"(passing over {m.name}: {type(e).__name__})", file=sys.stderr)
            continue
        into = late if m.name == "dbat.entities.accessors" else _found
        for name, f in vars(mod).items():
            if (inspect.isfunction(f) or inspect.isclass(f)) and f.__module__ == m.name:
                into.setdefault(name, f)
    for name, f in late.items():
        _found.setdefault(name, f)
    return _found


def main() -> None:
    for path in sys.argv[1:]:
        names = undefined(path)
        by_module: dict[str, list[str]] = defaultdict(list)
        missing = []
        for n in sorted(names):
            m = where(n)
            if m is None:
                missing.append(n)
            else:
                by_module[m].append(n)
        text = open(path).read()
        lines = [f"from {m} import {', '.join(sorted(ns))}\n" for m, ns in sorted(by_module.items())]
        marker = "from __future__ import annotations\n"
        if marker in text:
            text = text.replace(marker, marker + "\n" + "".join(lines), 1)
        else:
            text = "".join(lines) + text
        open(path, "w").write(text)
        if missing:
            print(f"{path}: not found: {' '.join(missing)}")


if __name__ == "__main__":
    main()

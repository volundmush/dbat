"""E5: Character and MobTemplate given the mixins tools/e5_methods.py made (their class lines and imports)."""

from __future__ import annotations

import ast
import os
import re
from pathlib import Path

PY = Path(os.environ.get("DBAT_PY", Path(__file__).resolve().parent.parent / "py"))
CHAR = PY / "src" / "dbat" / "entities" / "character"


def main() -> None:
    plain: list[tuple[str, str]] = []
    template: list[tuple[str, str]] = []
    for f in sorted(CHAR.glob("*.py")):
        if f.name == "__init__.py":
            continue
        for n in ast.parse(f.read_text()).body:
            if isinstance(n, ast.ClassDef):
                (template if n.name.endswith("Template") else plain).append((f.stem, n.name))
    init = CHAR / "__init__.py"
    s = init.read_text()
    imports = "".join(f"from dbat.entities.character.{m} import {c}\n" for m, c in [*plain, *template])
    s = s.replace("from dbat.entities.entity import Entity\n", "from dbat.entities.entity import Entity\n" + imports, 1)
    s = s.replace("class MobTemplate(Entity):", f"class MobTemplate(Entity, {', '.join(c for _, c in template)}):", 1)
    s = re.sub(r"class Character\(MobTemplate\):", f"class Character(MobTemplate, {', '.join(c for _, c in plain)}):", s, count=1)
    init.write_text(s)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""One-off (PORT_HISTORY.md §8.7): moves the code from SKILL_*/SPELL_* ints to dbat.skills' members.

    cd py && uv run python ../tools/skills_codemod.py FILE...

By name, through dbat.skills.C_NAMES (SKILL_TSKIN -> Skill.TOUGH_SKIN), adding the import; the old names left in
import lists ruff's --fix then drops. What else mixes ints with skills, pyright lists for a hand.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from races_codemod import Edits  # noqa: E402

from dbat.skills import C_NAMES  # noqa: E402

NEW = {old: f"{type(m).__name__}.{m.name}" for old, m in C_NAMES.items()}


def rewrite(source: str) -> tuple[str, set[str]]:
    tree = ast.parse(source)
    e = Edits(source)
    used: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) and node.id in NEW:
            text = NEW[node.id]
            e.replace(node, text)
            used.add(text.split(".")[0])
    return e.apply(), used


def main(argv: list[str]) -> int:
    changed = 0
    for name in argv:
        p = Path(name)
        if p.name == "skills.py" and p.parent.name == "dbat":
            continue
        old = p.read_text(encoding="utf-8")
        new, used = rewrite(old)
        if new == old:
            continue
        missing = sorted(u for u in used if f"from dbat.skills import" not in new or u not in _imported(new))
        if missing:
            line = f"from dbat.skills import {', '.join(missing)}\n"
            new = new.replace("from __future__ import annotations\n", "from __future__ import annotations\n\n" + line, 1)
        ast.parse(new)
        p.write_text(new, encoding="utf-8")
        changed += 1
    print(f"{changed} files changed")
    return 0


def _imported(source: str) -> set[str]:
    out: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom) and node.module == "dbat.skills":
            out |= {a.asname or a.name for a in node.names}
    return out


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

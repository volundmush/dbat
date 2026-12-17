#!/usr/bin/env python3
"""One-off (PORT_HISTORY.md §8.5): writes each flag family as a dbat.flags.GameFlag class, beside the old flag_family
enum in its dbat.consts module, until every use has moved over.

    py/.venv/bin/python tools/gen_flag_classes.py

For each family registered with flag_traits(): members from the enum (upper-cased), labels from its name table, and
descriptions from the C++ header's comment on each enumerator (libs/dbat/include/dbat/**/*.hpp).
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "py" / "src"))

import dbat.consts  # noqa: E402, F401 (registers every family)
from dbat import flag_set as fs  # noqa: E402

HEADERS = ROOT / "libs" / "dbat" / "include" / "dbat"
CONSTS_INIT = ROOT / "py" / "src" / "dbat" / "consts" / "__init__.py"


def class_name(family: str) -> str:
    return "".join(part.capitalize() for part in family.split("_"))


def member_name(name: str) -> str:
    return name.rstrip("_").upper()


def quoted(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def header_comments(family: str) -> tuple[dict[str, str], str]:
    """Each enumerator's comment in the C++ header that defines the family, and the header's path under dbat/."""
    for hpp in sorted(HEADERS.rglob("*.hpp")):
        text = hpp.read_text(encoding="latin-1")
        m = re.search(rf"enum class {family}\b[^{{]*\{{(.*?)\}};", text, re.S)
        if not m:
            continue
        comments: dict[str, str] = {}
        for line in m.group(1).splitlines():
            e = re.match(r"\s*(\w+)\s*=\s*[^,]*,?\s*/\*(.*?)\*/", line)
            if e:
                comments[e.group(1)] = " ".join(e.group(2).split())
        return comments, str(hpp.relative_to(HEADERS.parent))
    return {}, ""


def build(family: type[fs.flag_family], table: object) -> str:
    comments, where = header_comments(family.__name__)
    names = list(fs._names(family))  # noqa: SLF001
    members = [m for m in family if m.name != "count_"]
    lines = [f"class {class_name(family.__name__)}(GameFlag):", f'    """{where or family.__name__}"""', ""]
    seen: set[str] = set()
    for m in members:
        assert m.name is not None
        new = member_name(m.name)
        assert new not in seen, (family.__name__, new)
        seen.add(new)
        label = quoted(names[int(m)]) if int(m) < len(names) else "None"
        doc = quoted(comments.get(m.name, ""))
        lines.append(f"    {new} = {int(m)}, {label}, {doc}")
    return "\n".join(lines) + "\n"


def main() -> int:
    added: list[tuple[str, str]] = []
    for family, table in sorted(fs._NAMES.items(), key=lambda kv: kv[0].__name__):  # noqa: SLF001
        module = sys.modules[family.__module__]
        path = Path(module.__file__ or "")
        text = path.read_text(encoding="utf-8")
        new_name = class_name(family.__name__)
        if f"class {new_name}(GameFlag)" in text:
            continue
        traits = re.search(rf"^flag_traits\({family.__name__}, \w+\)\n", text, re.M)
        assert traits, family.__name__
        text = text[: traits.end()] + "\n\n" + build(family, table) + text[traits.end() :]
        if "from dbat.flags import GameFlag" not in text:
            text = text.replace(
                "from dbat.flag_set import flag_family, flag_traits\n",
                "from dbat.flag_set import flag_family, flag_traits\nfrom dbat.flags import GameFlag\n",
            )
        text = re.sub(r'(__all__ = \[)', rf'\1"{new_name}", ', text, count=1)
        path.write_text(text, encoding="utf-8")
        added.append((family.__module__, new_name))
    init = CONSTS_INIT.read_text(encoding="utf-8")
    for module, name in added:
        init = init.rstrip("\n") + f"\nfrom {module} import (\n    {name} as {name},\n)\n"
    CONSTS_INIT.write_text(init, encoding="utf-8")
    print(f"{len(added)} families written")
    return 0


if __name__ == "__main__":
    sys.exit(main())

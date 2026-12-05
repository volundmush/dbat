"""The game's numbers are plain Python ones (PYTHON_PORT.md §8.4): no C division (cdiv, cmod) and no fixed-width
wrapping (int8() to uint64()) outside the few places that need them, the RNG's arithmetic and the files' bit layouts.
The test harness is left out: its scene setups are the tests' own."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src" / "dbat"

NEVER = {"cdiv", "cmod", "float32", "float32_of", "long_double_times", "long_double_div"}
WIDTHS = {"int8", "uint8", "int16", "uint16", "int32", "uint32", "int64", "uint64"}

# Where a fixed width is the point: the RNG's algorithm, and the 32-bit words and packed fields of the files
BIT_LAYOUTS = {
    "util/rng.py",
    "util/formatting.py",  # an unsigned conversion (%u, %x) of a negative number
    "legacy/text.py",  # ascii_flags(): a flag word
    "entities/object_utils.py",  # a container's flags, a word
    "db/players/object_records.py",  # the wear flags, saved as signed words
    "db/world/shops.py",  # the shop flags, and the keeper's packed field
    "db/world/guilds.py",  # the guild's trade flags
    "db/world/triggers.py",  # the attach type byte and the trigger flags
    "dg/effects.py",  # an exit's flags
}


def _modules() -> list[Path]:
    return [p for p in sorted(SRC.rglob("*.py")) if "harness" not in p.parts and p.name != "cint.py"]


@pytest.mark.parametrize("path", _modules(), ids=lambda p: str(p.relative_to(SRC)))
def test_no_c_math(path: Path) -> None:
    rel = str(path.relative_to(SRC))
    allowed: set[str] = WIDTHS if rel in BIT_LAYOUTS else set()
    found: list[str] = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module in ("dbat.util.cint", "dbat.util.cfloat"):
            found += [f"line {node.lineno}: {a.name}" for a in node.names if a.name in NEVER | (WIDTHS - allowed)]
    assert not found, f"{rel} uses C arithmetic: {', '.join(found)}"

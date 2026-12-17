"""The scene files (shared with the frozen C++) call the game's functions by their C++ names. Since the game's code took
to reading and writing fields itself (PORT_HISTORY.md §8.8), the simple accessors they still call live in
dbat.harness.legacy_api: every name they may call must still be found."""

from __future__ import annotations

from dbat.harness import scene_kit
from dbat.harness.scene_bindings import game_index
from dbat.harness.scene_names import GAME


def test_every_scene_name_resolves() -> None:
    index = game_index()
    missing = [n for n in GAME if not hasattr(scene_kit, n) and not n.startswith("do_") and n not in index]
    assert missing == []


def test_game_code_uses_no_legacy_name() -> None:
    """The old names live only for the scene files: no game module imports legacy_api, nor calls or imports one of
    its names."""
    import ast
    from pathlib import Path

    import dbat
    from dbat.harness import legacy_api

    src = Path(dbat.__file__).parent
    legacy = {
        n for n, f in vars(legacy_api).items() if callable(f) and getattr(f, "__module__", "") == legacy_api.__name__
    }
    game = [p for p in sorted(src.rglob("*.py")) if "harness" not in p.parts]
    trees = {p: ast.parse(p.read_text()) for p in game}
    # a name the game still defines (room_get_zone by vnum, beside the old one by room) is the game's
    legacy -= {n.name for t in trees.values() for n in ast.walk(t) if isinstance(n, ast.FunctionDef)}
    found: list[str] = []
    for p, tree in trees.items():
        for n in ast.walk(tree):
            if isinstance(n, ast.ImportFrom) and n.module == "dbat.harness.legacy_api":
                found.append(f"{p.relative_to(src)}:{n.lineno} imports legacy_api")
            elif isinstance(n, ast.ImportFrom):
                found += [f"{p.relative_to(src)}:{n.lineno} imports {a.name}" for a in n.names if a.name in legacy]
            elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in legacy:
                found.append(f"{p.relative_to(src)}:{n.lineno} calls {n.func.id}")
    assert found == []

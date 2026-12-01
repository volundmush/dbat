"""The pfile tags that name a field of the character (int_field() and the rest, PYTHON_PORT.md §8.8): every path is
one a player character has, readable and writable (a name no field or property has would only fail on a file with
that tag)."""

from __future__ import annotations

from dbat.db.players.pfile import PFILE_TAGS
from dbat.entities import Character
from dbat.entities.field_paths import get_path, set_path
from dbat.entities.game_world import game_world_create
from dbat.structs import player_special_data


def test_every_named_field_exists() -> None:
    ch = Character(game_world_create())
    ch.player_specials = player_special_data()
    named = [t for t in PFILE_TAGS if t.path is not None]
    assert len(named) > 100
    for t in named:
        assert t.path is not None
        v = get_path(ch, t.path)
        set_path(ch, t.path, v)
        assert get_path(ch, t.path) == v, t.tag


def test_every_path_in_the_code_exists() -> None:
    """The same for the paths the code names to getter(), setter() and set_path() (the set command, training ...)."""
    import ast
    from pathlib import Path

    import dbat

    ch = Character(game_world_create())
    ch.player_specials = player_special_data()
    paths: list[tuple[str, str]] = []
    for p in Path(dbat.__file__).parent.rglob("*.py"):
        for n in ast.walk(ast.parse(p.read_text())):
            if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Name)):
                continue
            if n.func.id not in ("getter", "setter", "set_path"):
                continue
            arg = n.args[0] if n.func.id != "set_path" else n.args[1]
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                paths.append((f"{p.name}:{n.lineno}", arg.value))
    assert paths
    for where, path in paths:
        v = get_path(ch, path)
        set_path(ch, path, v)
        assert get_path(ch, path) == v, where

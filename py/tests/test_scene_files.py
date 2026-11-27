"""Every scene file the C++ harness reads parses here too (PYTHON_PORT.md §8.1)."""

from __future__ import annotations

from pathlib import Path

import pytest

from dbat.harness.scenes import Assign, Call, Eval, Let, Literal, Name, load_scenes

SCENES = Path(__file__).resolve().parents[2] / "libs/dbat/tests/scenes"
FILES = sorted(SCENES.glob("*.scenes"))


def test_there_are_scene_files() -> None:
    assert FILES, f"no scene files in {SCENES}"


@pytest.mark.parametrize("path", FILES, ids=[p.stem for p in FILES])
def test_scene_file_parses(path: Path) -> None:
    scenes = load_scenes(path)
    assert scenes
    for sc in scenes:
        assert sc.line, sc.where
        for st in sc.setup:
            assert isinstance(st, Eval | Let | Assign)


def test_social_scenes() -> None:
    scenes = load_scenes(SCENES / "social.scenes")
    assert len(scenes) == 48
    sleeper = next(s for s in scenes if s.name == "by a sleeper" and s.line == "nod namek")
    assert sleeper.seeds == 1
    assert sleeper.setup[0] == Eval(
        Call("char_set_position", (Name("victim"), Name("POS_SLEEPING"))), sleeper.setup[0].line
    )
    field = sleeper.setup[1]
    assert isinstance(field, Assign)
    assert field.target == Call("nod", ())
    assert field.field == "min_victim_position"
    soundproof = next(s for s in scenes if s.name == "in a soundproof room")
    assert soundproof.setup[0] == Eval(
        Call("room_set_flag", (Name("ARENA"), Name("room_flag::soundproof"), Literal(True))), soundproof.setup[0].line
    )

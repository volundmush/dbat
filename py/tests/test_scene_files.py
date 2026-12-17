"""Every scene file the C++ harness reads parses here too (PORT_HISTORY.md §8.1)."""

from __future__ import annotations

from pathlib import Path

import pytest

from dbat.harness.scenes import (
    Assign,
    Binary,
    Call,
    Eval,
    For,
    If,
    ListOf,
    Literal,
    Name,
    Record,
    SetLocal,
    Unary,
    load_entries,
    load_scenes,
)

SCENES = Path(__file__).resolve().parents[2] / "libs/dbat/tests/scenes"
FILES = sorted(SCENES.glob("*.scenes"))
GRIDS = sorted(SCENES.glob("*.grid"))


def test_there_are_scene_files() -> None:
    assert FILES, f"no scene files in {SCENES}"


@pytest.mark.parametrize("path", FILES, ids=[p.stem for p in FILES])
def test_scene_file_parses(path: Path) -> None:
    scenes = load_scenes(path)
    assert scenes
    for sc in scenes:
        assert sc.line, sc.where
        assert all(st.line > 0 for st in sc.setup), sc.where


def test_every_scene_is_read() -> None:
    """As many scenes as the C++ runs (it reads the same files, and its transcript is checked against the original)."""
    assert sum(len(load_scenes(p)) for p in FILES) == 6175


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


def test_structured_setup() -> None:
    scenes = load_scenes(SCENES / "informative.scenes")
    snoop = next(s for s in scenes if s.name == "implementor, with a snoop of another")
    loop = snoop.setup[3]
    assert isinstance(loop, For)
    assert loop.name == "c"
    assert loop.iterable == Call("others_of", (Name("att"),))
    first, second = loop.body
    assert isinstance(first, If) and isinstance(second, If)
    assert first.branches[0][0] == Binary(
        "||", Call("char_is_npc", (Name("c"),)), Unary("!", Call("char_get_desc", (Name("c"),)))
    )
    assert len(second.branches) == 2  # if !a ... elif !b
    assert isinstance(second.branches[0][1][0], SetLocal)


def test_records_and_flags() -> None:
    items = load_scenes(SCENES / "items.scenes")
    calls = [st.expr for sc in items for st in sc.setup if isinstance(st, Eval) and isinstance(st.expr, Call)]
    assert any(any(isinstance(a, Record) for a in c.args) for c in calls)
    other = load_scenes(SCENES / "other.scenes")
    door = next(
        st
        for sc in other
        for st in sc.setup
        if isinstance(st, Assign) and st.field == "exit_info" and isinstance(st.expr, Binary)
    )
    assert isinstance(door, Assign)
    assert door.expr == Binary("|", Name("exit_flag::isdoor"), Name("exit_flag::closed"))
    assert isinstance(ListOf(()), ListOf)


def kinds(path: Path) -> dict[str, int]:
    out: dict[str, int] = {}
    for e in load_entries(path):
        out[e.kind] = out.get(e.kind, 0) + 1
    return out


def test_the_grids() -> None:
    """The other drivers' grids, as many of each as the C++ runs (its transcripts are checked against the original)."""
    assert [p.name for p in GRIDS] == ["commands.grid", "login.grid", "olc.grid", "techniques.grid"]
    assert kinds(SCENES / "commands.grid") == {"skip": 2, "level": 3, "state": 4, "argument": 19}
    t = kinds(SCENES / "techniques.grid")
    assert (t["attack"], t["attacker"], t["situation"], t["target"], t["charge"]) == (66, 4, 53, 4, 2)
    assert kinds(SCENES / "login.grid")["journey"] == 210
    assert kinds(SCENES / "olc.grid")["journey"] == 291


def test_grid_words() -> None:
    attacks = [e for e in load_entries(SCENES / "techniques.grid", ("skill",)) if e.kind == "attack"]
    breath = next(e for e in attacks if e.words[0] == "breath")
    assert breath.words == ["breath", 0, Name("beast")]
    olc = load_entries(SCENES / "olc.grid")
    assert any(e.options.get("level") == Name("ADMLVL_BUILDER") for e in olc)
    unskilled = next(e for e in load_entries(SCENES / "techniques.grid", ("skill",)) if e.words[:1] == ["unskilled"])
    assert isinstance(unskilled.setup[0], If)

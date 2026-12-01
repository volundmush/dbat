"""The scene files (shared with the frozen C++) call the game's functions by their C++ names. Since the game's code took
to reading and writing fields itself (PYTHON_PORT.md §8.8), the simple accessors they still call live in
dbat.harness.legacy_api: every name they may call must still be found."""

from __future__ import annotations

from dbat.harness import scene_kit
from dbat.harness.scene_bindings import game_index
from dbat.harness.scene_names import GAME


def test_every_scene_name_resolves() -> None:
    index = game_index()
    missing = [n for n in GAME if not hasattr(scene_kit, n) and not n.startswith("do_") and n not in index]
    assert missing == []

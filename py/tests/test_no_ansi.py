"""Raw ANSI is only where the colour codes are made escapes (net/colour.py, PORT_HISTORY.md §8.23): the game's text has
codes, which each client's side works out. And what that changed: the screen cleared by a call, the snooper's copy."""

from __future__ import annotations

import ast
import os
from pathlib import Path

import pytest

import dbat
from dbat.consts import PrefFlag
from dbat.entities.flags import set_flag
from dbat.entities.game_world import game_world_create
from dbat.harness import th
from dbat.net.colour import CLEAR_SCREEN
from dbat.net.link import FlushResult
from dbat.net.session import GameSession

SRC = Path(next(iter(dbat.__path__)))
CONVERTS = {"net/colour.py"}
# these take escapes out of what the game sent, to read it
STRIPS = {"harness/combat.py", "harness/live.py"}


def _escapes(tree: ast.AST) -> list[int]:
    """The lines with an escape in a string (however it's written), or the start of one in a raw string"""
    return [
        n.lineno
        for n in ast.walk(tree)
        if isinstance(n, ast.Constant)
        and ((isinstance(n.value, str) and ("\x1b" in n.value or r"\x1b" in n.value or r"\033" in n.value))
             or (isinstance(n.value, bytes) and b"\x1b" in n.value))
    ]  # fmt: skip


def test_no_ansi_but_in_colour() -> None:
    found: dict[str, list[int]] = {}
    for path in sorted(SRC.rglob("*.py")):
        rel = path.relative_to(SRC).as_posix()
        lines = _escapes(ast.parse(path.read_text()))
        if lines and rel not in CONVERTS | STRIPS:
            found[rel] = lines
    assert not found


def test_the_check_finds_one() -> None:
    assert _escapes(ast.parse('a = "\\033[H"\nb = f"{a}\\x1b[0m"\nc = "@r"')) == [1, 2]


@pytest.fixture
def two():
    """Two sessions over sockets, the second snooping the first; each with what its client has been sent"""
    g = game_world_create()
    g.config_info.operation.max_playing = 10
    peers: list[int] = []

    def connect() -> tuple[GameSession, int]:
        d, peer = th.th_connect(g)
        assert d is not None
        peers.append(peer)
        d.flush()
        os.read(peer, 65536)
        return d, peer

    victim, snooper = connect(), connect()
    snooper[0].snooping, victim[0].snoop_by = victim[0], snooper[0]
    yield victim, snooper
    for d in (victim[0], snooper[0]):
        d.close()
    for peer in peers:
        os.close(peer)


def test_clear_screen(two: tuple[tuple[GameSession, int], tuple[GameSession, int]]) -> None:
    (victim, peer), (snooper, _) = two
    victim.send("before ")
    victim.clear_screen()
    victim.send("after")
    assert victim.flush() is FlushResult.SENT
    assert os.read(peer, 65536).decode().endswith(f"before {CLEAR_SCREEN}after")
    assert "before after" in th.th_sent(snooper).text  # the snooper's screen stays


def test_the_snooper_has_their_own_colours(two: tuple[tuple[GameSession, int], tuple[GameSession, int]]) -> None:
    (victim, _), (snooper, _) = two
    assert snooper.character is not None
    set_flag(snooper.character, PrefFlag.COLOR, False)
    victim.send("@Rred@n, and typed @@R")
    victim.flush()
    assert "\nred, and typed @R\n" in th.th_sent(snooper).text  # not a code the second time


def test_the_snooper_is_told_once(two: tuple[tuple[GameSession, int], tuple[GameSession, int]]) -> None:
    (victim, _), (snooper, _) = two
    victim.send("once")
    victim.flush()
    th.th_sent(victim).text = "left over"  # as a full socket leaves it
    victim.flush()
    assert th.th_sent(snooper).text.count("[Snoop]") == 2  # one copy's two borders


def test_send_now_in_colour(two: tuple[tuple[GameSession, int], tuple[GameSession, int]]) -> None:
    (victim, peer), _ = two
    assert victim.send_now("@Rfold@n")
    assert os.read(peer, 65536) == b"\x1b[1;31mfold\x1b[0m"
    assert victim.character is not None
    set_flag(victim.character, PrefFlag.COLOR, False)
    assert victim.send_now("@Rfold@n")
    assert os.read(peer, 65536) == b"fold"

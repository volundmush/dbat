"""A place someone types (PYTHON_PORT.md, "Data"): every command, editor and script command that takes a room reads it
with g.find_location(), as "301" or "#R301", and nothing sloppier."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from dbat.consts import AdminLevel, ConnectionState, Direction, PlayerFlag
from dbat.entities import Character
from dbat.entities.flags import has_flag
from dbat.entities.location import NOWHERE
from dbat.harness import th
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.vnum import mob_vnum, room_vnum

_BOTH = ("301", "#R301")


@pytest.fixture(scope="module")
def booted() -> Iterator[GameWorld]:
    g = th.th_boot_at(1_800_000_000)
    yield g
    th.th_shutdown(g)


@pytest.fixture
def imm(booted: GameWorld) -> Iterator[Character]:
    ch = th.th_player(booted, "Placer", AdminLevel.IMPLEMENTOR)
    ch.leave()
    ch.put_at(booted.at(300))
    yield ch
    ch.leave()
    ch.extract()


def _typed(ch: Character, line: str) -> str:
    th.th_take_output(ch)
    th.th_type(ch, line)
    return th.th_output(ch)


@pytest.mark.parametrize("word", _BOTH)
def test_goto(imm: Character, word: str) -> None:
    _typed(imm, f"goto {word}")
    assert imm.location == imm.world.at(301)


@pytest.mark.parametrize("word", ["301x", "#R99999", "99999"])
def test_goto_nowhere(imm: Character, word: str) -> None:
    assert "No room exists with that number." in _typed(imm, f"goto {word}")
    assert imm.location == imm.world.at(300)


def test_goto_someone(imm: Character) -> None:
    g = imm.world
    mob = nn(g.read_mobile(mob_vnum(300)))
    mob.name = "zorblax"
    mob.put_at(g.at(302))
    _typed(imm, "goto zorblax")
    assert imm.location == g.at(302)
    mob.extract()


@pytest.mark.parametrize("word", _BOTH)
def test_at(imm: Character, word: str) -> None:
    assert imm.world.at(301).name in _typed(imm, f"at {word} look")
    assert imm.location == imm.world.at(300)


@pytest.mark.parametrize("word", _BOTH)
def test_teleport_and_transfer(imm: Character, word: str) -> None:
    g = imm.world
    mob = nn(g.read_mobile(mob_vnum(300)))
    mob.name = name = f"zorblax{len(word)}"  # (one extracted before stays until the pass ends)
    mob.put_at(g.at(302))
    _typed(imm, f"teleport {name} {word}")
    assert mob.location == g.at(301)
    _typed(imm, f"transfer {name}")
    assert mob.location == g.at(300)
    mob.extract()


@pytest.mark.parametrize("word", _BOTH)
def test_set_loadroom_and_droom(imm: Character, word: str) -> None:
    g = imm.world
    _typed(imm, f"set self loadroom {word}")
    assert imm.load_room == g.at(301) and has_flag(imm, PlayerFlag.LOADROOM)
    _typed(imm, f"set self droom {word}")
    assert imm.droom == g.at(301)
    assert "That room does not exist!" in _typed(imm, "set self droom 99999")
    _typed(imm, "set self droom 0")
    assert imm.droom == NOWHERE


@pytest.mark.parametrize("word", _BOTH)
def test_tunnel(imm: Character, word: str) -> None:
    g = imm.world
    _typed(imm, "goto 302")
    old = g.at(302).exit(Direction.UP), g.at(301).exit(Direction.DOWN)
    try:
        _typed(imm, f"tunnel up {word}")
        assert nn(g.at(302).exit(Direction.UP)).to_room == g.at(301)
        _typed(imm, "tunnel up -1")
        assert g.at(302).exit(Direction.UP) is None
        assert "That isn't a room's number." in _typed(imm, "tunnel up 301x")
    finally:
        nn(g.at(302).room).set_exit(Direction.UP, old[0])
        nn(g.at(301).room).set_exit(Direction.DOWN, old[1])


@pytest.mark.parametrize("word", ["#R300", "300"])
def test_redit_opens_the_room(imm: Character, word: str) -> None:
    _typed(imm, f"redit {word}")
    d = nn(imm.desc)
    assert d.state == ConnectionState.REDIT and getattr(d.olc, "vnum", None) == room_vnum(300)
    _typed(imm, "q")
    if nn(imm.desc).state != ConnectionState.PLAYING:  # asked whether to save
        _typed(imm, "n")
    assert nn(imm.desc).state == ConnectionState.PLAYING


def test_redit_exit_to(imm: Character) -> None:
    """An exit's room, and where a failed save sends someone, as redit's exit menu asks them"""
    from dbat.olc.redit import RoomEditor

    g = imm.world
    _typed(imm, "redit 302")
    d = nn(imm.desc)
    editor = d.olc
    assert isinstance(editor, RoomEditor)
    _typed(imm, "9")  # up
    for line, said in (("1", "Exit to room number"), ("301x", "That room does not exist, try again"), ("#R301", "")):
        assert said in _typed(imm, line)
    assert editor.exit().to_room == g.at(301)
    for key, field in (("d", "failroom"), ("e", "totalfailroom")):
        _typed(imm, key)
        assert "That room does not exist, try again" in _typed(imm, "99999")
        _typed(imm, "#R303")
        assert getattr(editor.exit(), field) == g.at(303)
        _typed(imm, key)
        _typed(imm, "-4")  # any negative: none
        assert getattr(editor.exit(), field) == NOWHERE
    _typed(imm, "0")
    _typed(imm, "q")
    _typed(imm, "n")  # not saved
    assert d.state == ConnectionState.PLAYING and g.at(302).exit(Direction.UP) is None


@pytest.mark.parametrize("word", _BOTH)
def test_script_commands(imm: Character, word: str) -> None:
    g = imm.world
    room = nn(g.at(300).room)
    room.execute_command(f"wteleport placer {word}")
    assert imm.location == g.at(301)
    imm.leave()
    imm.put_at(g.at(300))
    room.execute_command(f"wload mob 300 {word}")
    loaded = [c for c in g.at(301).people if c.is_npc()]
    assert loaded
    for mob in loaded:
        mob.extract()


def test_find_room_by_word(booted: GameWorld) -> None:
    g = booted
    assert g.find_room("#R301") is g.room(room_vnum(301))
    assert g.find_room("301") is g.room(room_vnum(301))
    assert g.find_room("301x") is None and g.find_room("-4") is None
    assert g.find_room("hello") is g.room(room_vnum(0))  # a text: the void, whose globals scripts read (kept)

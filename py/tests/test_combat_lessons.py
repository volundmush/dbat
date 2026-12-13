"""Combat lessons (PYTHON_PORT.md §8.20): who is people, who spars unasked, and who can threaten whom."""

from __future__ import annotations

from dbat.combat.threat import can_reach, can_threaten, disabled
from dbat.consts import AffFlag, MobFlag, Position
from dbat.entities import Character
from dbat.entities.character import PlayerSpecials
from dbat.entities.flags import set_flag
from dbat.entities.game_world import game_world_create
from dbat.entities.mob_talk import would_spar
from dbat.races import Race

_WORLD = game_world_create()


def _mob(race: Race = Race.HUMAN, level: int = 20, pl: int = 1000) -> Character:
    ch = Character(_WORLD)
    ch.race = race
    ch.level = level
    ch.max_hit = pl
    ch.health = 1.0
    ch.position = Position.FIGHTING
    return ch


def _player(level: int = 20, pl: int = 1000) -> Character:
    ch = _mob(Race.HUMAN, level, pl)
    ch.player_specials = PlayerSpecials()
    return ch


def test_people() -> None:
    assert [r.name for r in Race.all() if not r.people] == ["Animal", "Saiba", "Serpent", "Mechanical"]


def test_who_spars_unasked() -> None:
    you = _player()
    assert would_spar(_mob(), you)
    assert would_spar(_mob(pl=100000), you)  # no matter how far apart in power (asking still minds that)
    assert would_spar(_mob(pl=10), you)
    assert not would_spar(_mob(Race.ANIMAL), you)
    assert not would_spar(_mob(Race.MECHANICAL), you)
    assert not would_spar(_mob(level=4), you)
    evil = _mob()
    evil.alignment = -1
    assert not would_spar(evil, you)
    for flag in (MobFlag.AGGRESSIVE, MobFlag.DUMMY, MobFlag.NOKILL):
        m = _mob()
        set_flag(m, flag, True)
        assert not would_spar(m, you), flag
    hurt = _mob()
    hurt.health = 0.5
    assert not would_spar(hurt, you)
    assert not would_spar(you, _player())  # players spar by their stance alone
    assert not would_spar(_mob(), _mob())


def test_who_can_threaten() -> None:
    you = _player()
    assert can_threaten(_mob(), you)
    for pos in (Position.SITTING, Position.RESTING, Position.SLEEPING, Position.STUNNED):
        m = _mob()
        m.position = pos
        assert disabled(m) and not can_threaten(m, you), pos
    for flag in (AffFlag.KNOCKED, AffFlag.SLEEP, AffFlag.PARA):
        m = _mob(Race.ANIMAL)
        set_flag(m, flag, True)
        assert not can_threaten(m, you), flag
    for flag in (AffFlag.PARALYZE, AffFlag.ENSNARED):  # a schooled fighter's blows stopped; a beast still bites
        m, beast = _mob(), _mob(Race.ANIMAL)
        set_flag(m, flag, True)
        set_flag(beast, flag, True)
        assert not can_threaten(m, you) and can_threaten(beast, you), flag
    dummy = _mob()
    set_flag(dummy, MobFlag.DUMMY, True)
    assert not can_threaten(dummy, you)


def test_who_can_reach_a_flier() -> None:
    flier = _player()
    set_flag(flier, AffFlag.FLYING, True)
    assert not can_reach(_mob(Race.ANIMAL), flier)  # a sabertooth can only bite
    assert not can_reach(_mob(level=10), flier)  # a weak humanoid won't take to the air
    assert can_reach(_mob(level=11), flier)
    winged = _mob(Race.ANIMAL)
    set_flag(winged, AffFlag.FLYING, True)
    assert can_reach(winged, flier)
    assert can_reach(_player(), flier)
    assert can_reach(_mob(Race.ANIMAL), _player())

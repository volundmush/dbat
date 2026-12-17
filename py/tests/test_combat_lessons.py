"""Combat lessons (PORT_HISTORY.md §8.20): who is people, who spars unasked, who can threaten whom, and what a fight
teaches as it goes."""

from __future__ import annotations

import pytest

from dbat.combat.fighting import offer_spar, set_fighting, stop_fighting
from dbat.combat.hit import Hit, spar_offered
from dbat.combat.rewards import (
    DEALING_SHARE,
    TAKING_SHARE,
    _threat_ratio,  # pyright: ignore[reportPrivateUsage]
    kill_gain,
    kill_worth,
    learn_from_hit,
    solo_gain,
)
from dbat.combat.rounds import _spars_to_the_end  # pyright: ignore[reportPrivateUsage]
from dbat.combat.threat import can_reach, can_threaten, disabled
from dbat.consts import AffFlag, MobFlag, PlayerFlag, Position
from dbat.entities import Character
from dbat.entities.character import PlayerSpecials
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.game_world import game_world_create
from dbat.entities.mob_talk import would_spar
from dbat.races import Race

_WORLD = game_world_create()
_WORLD.config_info.play.combat_lessons = False  # on only where a test asks for it (the lessons_on fixture)


def _mob(race: Race = Race.HUMAN, level: int = 20, pl: int = 1000, exp: int = 100000) -> Character:
    ch = Character(_WORLD)
    ch.id = _WORLD.max_mob_id = _WORLD.max_mob_id + 1
    _WORLD.characters.add(ch.id, ch)
    ch.exp = exp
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


@pytest.fixture
def lessons_on() -> object:
    _WORLD.config_info.play.combat_lessons = True
    _WORLD.config_info.play.max_exp_gain = 10**9
    yield
    _WORLD.config_info.play.combat_lessons = False
    _WORLD.config_info.play.max_exp_gain = 0
    _WORLD.combat_ledgers.clear()


def _paid(mob: Character, player: Character, attacker: Character, victim: Character, damage: int) -> int:
    """What learn_from_hit pays player for a hit between attacker and victim, by mob's ledger."""
    lesson = _WORLD.combat_ledgers.get(mob.id, {}).get(player.id)
    before = (lesson.paid_dealing + lesson.paid_taking) if lesson else 0
    learn_from_hit(attacker, victim, damage)
    lesson = _WORLD.combat_ledgers.get(mob.id, {}).get(player.id)
    return (lesson.paid_dealing + lesson.paid_taking) - before if lesson else 0


def test_nothing_taught_with_the_switch_off() -> None:
    you, mob = _player(), _mob()
    learn_from_hit(you, mob, 500)
    learn_from_hit(mob, you, 500)
    assert not _WORLD.combat_ledgers


@pytest.mark.usefixtures("lessons_on")
def test_dealing_pays_by_the_share_of_health_taken() -> None:
    you, mob = _player(), _mob()
    worth = int(kill_worth(you, mob) * DEALING_SHARE)
    assert worth > 0
    assert _paid(mob, you, you, mob, 250) == worth // 4
    assert _paid(mob, you, you, mob, 250) == worth // 2 - worth // 4
    mob.health = 0.25  # only what is left counts
    assert _paid(mob, you, you, mob, 900) == worth * 3 // 4 - worth // 2
    mob.health = 1.0  # healed, and fought again: the cap holds
    assert _paid(mob, you, you, mob, 1000) == worth - worth * 3 // 4
    assert _paid(mob, you, you, mob, 1000) == 0


@pytest.mark.usefixtures("lessons_on")
def test_a_foe_that_cant_fight_back_teaches_nothing() -> None:
    you, asleep = _player(), _mob()
    set_flag(asleep, AffFlag.SLEEP, True)
    assert _paid(asleep, you, you, asleep, 500) == 0
    lesson = _WORLD.combat_ledgers[asleep.id][you.id]
    assert (lesson.dealt, lesson.threatened, lesson.paid_dealing) == (500, 0, 0)
    flier, beast = _player(), _mob(Race.ANIMAL)
    set_flag(flier, AffFlag.FLYING, True)
    assert _paid(beast, flier, flier, beast, 500) == 0


@pytest.mark.usefixtures("lessons_on")
def test_taking_pays_by_the_share_of_ones_own_health_lost() -> None:
    you, mob = _player(), _mob()
    worth = int(kill_worth(you, mob) * TAKING_SHARE)
    assert _paid(mob, you, mob, you, 500) == worth // 2
    assert _paid(mob, you, mob, you, 5000) == worth - worth // 2
    assert _paid(mob, you, mob, you, 5000) == 0  # capped
    assert _paid(mob, you, you, mob, 0) == 0


@pytest.mark.usefixtures("lessons_on")
def test_players_and_clones() -> None:
    you, other = _player(), _player()
    learn_from_hit(you, other, 500)  # fights between players teach nothing
    learn_from_hit(other, you, 500)
    assert not _WORLD.combat_ledgers
    clone, mob = _mob(), _mob()
    clone.original = you
    assert _paid(mob, you, clone, mob, 500) > 0  # a clone's lessons are its maker's
    learn_from_hit(mob, clone, 500)
    learn_from_hit(you, clone, 500)
    assert list(_WORLD.combat_ledgers) == [mob.id]


@pytest.mark.usefixtures("lessons_on")
def test_one_who_can_hold_no_more_is_owed_the_lesson() -> None:
    you, mob = _player(), _mob()
    worth = int(kill_worth(you, mob) * DEALING_SHARE)
    you.exp = 10**12  # full: they need to level
    assert _paid(mob, you, you, mob, 500) == 0
    you.exp = 0  # leveled (as far as holding goes)
    assert _paid(mob, you, you, mob, 1) == worth * 501 // 1000  # the lesson owed, and this one


def _exp_by(you: Character, *what: object) -> int:
    before = you.exp
    for w in what:
        assert callable(w)
        w()
    return you.exp - before


@pytest.mark.usefixtures("lessons_on")
def test_an_honest_fight_pays_the_whole_worth() -> None:
    you, mob = _player(), _mob()
    worth = kill_worth(you, mob)
    got = _exp_by(you, lambda: learn_from_hit(you, mob, 1000), lambda: solo_gain(you, mob))
    assert got == int(worth * DEALING_SHARE) + int(worth * (1 - DEALING_SHARE))


@pytest.mark.usefixtures("lessons_on")
def test_a_foe_that_never_fought_back_pays_nothing_at_the_end() -> None:
    you, mob = _player(), _mob()
    set_flag(mob, AffFlag.SLEEP, True)
    assert _exp_by(you, lambda: learn_from_hit(you, mob, 1000), lambda: solo_gain(you, mob)) == 0


@pytest.mark.usefixtures("lessons_on")
def test_the_victory_by_the_share_dealt_while_it_could_fight_back() -> None:
    you, mob = _player(), _mob()
    worth = kill_worth(you, mob)
    learn_from_hit(you, mob, 500)
    set_flag(mob, AffFlag.SLEEP, True)
    mob.health = 0.5
    learn_from_hit(you, mob, 500)  # half of it while it slept
    assert _exp_by(you, lambda: solo_gain(you, mob)) == int(worth * (1 - DEALING_SHARE) * 0.5)


@pytest.mark.usefixtures("lessons_on")
def test_an_instant_kill_counts_what_was_left() -> None:
    you, mob, asleep = _player(), _mob(), _mob()
    worth = kill_worth(you, mob)
    assert _exp_by(you, lambda: kill_gain(you, mob)) == int(worth * DEALING_SHARE) + int(worth * (1 - DEALING_SHARE))
    set_flag(asleep, AffFlag.SLEEP, True)
    assert _exp_by(you, lambda: kill_gain(you, asleep)) == 0  # beheading one asleep


@pytest.mark.usefixtures("lessons_on")
def test_a_group_shares_its_ratio() -> None:
    you, friend, mob = _player(), _player(), _mob()
    learn_from_hit(you, mob, 300)
    set_flag(mob, AffFlag.KNOCKED, True)
    learn_from_hit(friend, mob, 100)
    assert _threat_ratio(you, [you, friend], mob) == 0.75
    assert _threat_ratio(you, [friend], mob) == 0.0


@pytest.mark.usefixtures("lessons_on")
def test_killing_a_player_by_whether_they_could_fight_back_as_they_fell() -> None:
    you, other = _player(), _player()
    other.exp = 100000
    assert _threat_ratio(you, [you], other) == 1.0
    other.position = Position.SLEEPING
    assert _threat_ratio(you, [you], other) == 0.0
    assert _exp_by(you, lambda: solo_gain(you, other)) == 0


def test_the_switch_off_pays_the_kill_as_before() -> None:
    you, mob = _player(), _mob()
    _WORLD.config_info.play.max_exp_gain = 10**9
    try:
        set_flag(mob, AffFlag.SLEEP, True)
        worth = kill_worth(you, mob)  # (before the kill: the mob loses it)
        assert _exp_by(you, lambda: solo_gain(you, mob)) == worth
    finally:
        _WORLD.config_info.play.max_exp_gain = 0


def _stance(ch: Character) -> Character:
    set_flag(ch, PlayerFlag.SPAR, True)
    return ch


def _part(*who: Character) -> None:
    for ch in who:
        stop_fighting(ch)


def test_a_willing_mob_spars_unasked(lessons_on: object) -> None:
    you, mob = _stance(_player()), _mob(pl=100000)
    set_fighting(you, mob)
    set_fighting(mob, you)
    assert has_flag(mob, MobFlag.SPAR)  # whatever the power gap
    _part(you, mob)
    you, mob = _stance(_player()), _mob()
    set_fighting(mob, you)  # whichever side starts it
    assert has_flag(mob, MobFlag.SPAR)
    _part(you, mob)


def test_an_unwilling_mob_fights_for_real(lessons_on: object) -> None:
    for mob in (_mob(Race.ANIMAL), _mob(level=4)):
        you = _stance(_player())
        set_fighting(you, mob)
        assert not has_flag(mob, MobFlag.SPAR), mob.race
        _part(you, mob)
    you, mob = _player(), _mob()  # no stance, no spar
    set_fighting(you, mob)
    assert not has_flag(mob, MobFlag.SPAR)
    _part(you, mob)


def test_a_mob_busy_with_another_doesnt_spar(lessons_on: object) -> None:
    you, other, mob = _stance(_player()), _player(), _mob()
    set_fighting(mob, other)
    set_fighting(you, mob)
    assert not has_flag(mob, MobFlag.SPAR)
    _part(you, other, mob)


def test_taking_up_the_stance_mid_fight(lessons_on: object) -> None:
    you, mob = _player(), _mob()
    set_fighting(you, mob)
    set_fighting(mob, you)
    assert not has_flag(mob, MobFlag.SPAR)
    _stance(you)
    offer_spar(you, mob)
    assert has_flag(mob, MobFlag.SPAR)
    _part(you, mob)


def test_no_spar_unasked_with_the_switch_off() -> None:
    you, mob = _stance(_player()), _mob()
    set_fighting(you, mob)
    set_fighting(mob, you)
    assert not has_flag(mob, MobFlag.SPAR)
    _part(you, mob)


def test_the_first_blow_already_spares(lessons_on: object) -> None:
    you, mob = _stance(_player()), _mob()
    spar_offered(Hit(you, mob, 10**9))  # before the blow counts: the sparring step then knocks out, not kills
    assert has_flag(mob, MobFlag.SPAR)


def test_a_sparring_partner_doesnt_run_when_hurt(lessons_on: object) -> None:
    you, mob, beast = _stance(_player()), _mob(), _mob(Race.ANIMAL)
    for m in (mob, beast):
        set_flag(m, MobFlag.SPAR, True)  # the beast was asked; it doesn't understand
        m.fighting = you
    assert _spars_to_the_end(mob) and not _spars_to_the_end(beast)
    set_flag(you, PlayerFlag.SPAR, False)  # out of the stance: a real fight, and it may run
    assert not _spars_to_the_end(mob)
    mob.fighting = beast.fighting = None


def test_running_when_hurt_with_the_switch_off() -> None:
    you, mob = _stance(_player()), _mob()
    set_flag(mob, MobFlag.SPAR, True)
    mob.fighting = you
    assert not _spars_to_the_end(mob)
    mob.fighting = None

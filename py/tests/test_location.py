"""Where something is (entities/location.py)."""

from __future__ import annotations

import copy
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest

from dbat.commands.other.scouter import _snet_reaches  # pyright: ignore[reportPrivateUsage]
from dbat.consts import ConnectionState, Direction, MobFlag, RoomFlag, Sector
from dbat.entities import Character, Object, Room
from dbat.entities.game_world import game_world_create
from dbat.entities.location import NOWHERE, Location
from dbat.entities.room import Exit
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.vnum import mob_vnum, room_vnum, zone_vnum

if TYPE_CHECKING:
    from dbat.net.session import GameSession

_MISSING = ["999", "#R999", "9" * 5000, "٣٠٠", "³", "bob", "#R300x"]


def _world() -> GameWorld:
    """Rooms 0, 300 (water, with a way north) and 301."""
    g = game_world_create()
    zone = g.zones.emplace(zone_vnum(3))
    zone.number = zone_vnum(3)
    for n in (0, 300, 301):
        room = Room(g)
        room.number, room.zone, room.name = room_vnum(n), zone, f"Room {n}"
        g.put_room(room)
    r = nn(g.room(room_vnum(300)))
    r.sector_type, r.gravity, r.room_flags = Sector.WATER, 10, RoomFlag.DARK
    r.set_exit(Direction.NORTH, Exit(to_room=g.at(301)))
    return g


def _thing(g: GameWorld) -> Object:
    obj = Object(g, id=1)
    g.objects.add(obj.id, obj)
    return obj


def _someone(g: GameWorld) -> Character:
    ch = Character(g, id=2)
    g.characters.add(ch.id, ch)
    return ch


def test_a_place_is_a_value() -> None:
    g = _world()
    assert g.at(300) == g.at(room_vnum(300)) and g.at(300) != g.at(301)
    assert len({g.at(300), g.at(300), g.at(301), NOWHERE}) == 3
    assert g.at(300) and g.at(0) and not NOWHERE and not g.at(None)
    assert g.at(None) is NOWHERE
    assert copy.deepcopy(g.at(300)).world is g


def test_it_answers_for_its_room() -> None:
    g = _world()
    here = g.at(300)
    r = nn(here.room)
    assert (here.name, here.sector_type, here.gravity) == ("Room 300", Sector.WATER, 10)
    assert here.is_dark() and not here.is_light() and not here.is_sunken()
    assert nn(here.exit(Direction.NORTH)).to_room == g.at(301) and here.exit(Direction.SOUTH) is None
    r.gravity = 20
    r.geffect = -1
    assert here.gravity == 20 and here.is_sunken()


@pytest.mark.parametrize("missing", [False, True])
def test_nowhere_and_a_missing_room_answer_harmlessly(missing: bool) -> None:
    here = _world().at(999) if missing else NOWHERE
    assert here.room is None and here.zone is None
    assert (here.name, here.description, here.ex_description) == ("", "", [])
    assert here.sector_type is Sector.INSIDE and here.room_flags == RoomFlag(0)
    assert [here.gravity, here.geffect, here.light, here.dmg, here.timed] == [0] * 5
    assert here.exit(Direction.NORTH) is None and here.cooking_fire() == 0 and here.player_count() == 0
    assert not here.is_dark() and here.is_light() and not here.is_sunken()
    assert list(here.people) == [] and list(here.contents) == []
    here.send("Is anybody there?\r\n")


def test_who_and_what_is_there() -> None:
    g = _world()
    ch, obj = _someone(g), _thing(g)
    ch.put_at(g.at(301))
    obj.put_at(g.at(301))
    here = g.at(301)
    assert here.people_ids.ids() == [ch.id] and here.contents_ids.ids() == [obj.id]
    assert here == nn(here.room).location
    assert here.playing_count() == 0  # nobody is playing them
    ch.nr = mob_vnum(5)
    ch.mob_flags = MobFlag.ISNPC
    assert here.has_mob(mob_vnum(5)) and not here.has_mob(mob_vnum(6)) and not g.at(300).has_mob(mob_vnum(5))
    assert not NOWHERE.people_ids and not NOWHERE.contents_ids and NOWHERE.playing_count() == 0


def test_zenith() -> None:
    """The old world's Zenith, by its rooms' numbers (its zones are made by the import, tests/test_planets.py)."""
    from dbat.consts import RoomFlag
    from dbat.legacy.planets import legacy_planet_key

    on = [n for n in (3399, 3400, 3599, 3600, 19600, 62900, 62999, 63000) if legacy_planet_key(RoomFlag(0), n)]
    assert on == [3400, 3599, 19600, 62900, 62999]
    assert legacy_planet_key(RoomFlag.EARTH, 3400) == "earth"  # a flag first
    assert NOWHERE.planet is None


def test_put_at() -> None:
    g = _world()
    obj, ch = _thing(g), _someone(g)
    assert obj.location is NOWHERE and ch.location is NOWHERE
    obj.put_at(g.at(301))
    ch.put_at(g.at(301))
    assert obj.location == ch.location == g.at(301)
    assert list(g.at(301).contents) == [obj] and list(g.at(301).people) == [ch]
    obj.leave()
    ch.leave()
    assert not obj.location and not ch.location
    assert list(g.at(301).contents) == [] and list(g.at(301).people) == []


def test_put_at_a_place_that_isnt_there_does_nothing() -> None:
    g = _world()
    obj, ch = _thing(g), _someone(g)
    for where in (g.at(999), NOWHERE):
        obj.put_at(where)
        ch.put_at(where)
        assert obj.location is NOWHERE and ch.location is NOWHERE


@pytest.mark.parametrize("word", ["300", "#R300", "#r300", "0300"])
def test_find_location(word: str) -> None:
    g = _world()
    assert g.find_location(word) == g.at(300)


@pytest.mark.parametrize(
    "word",
    [
        "",
        " ",
        "300x",
        "x300",
        " 300",
        "300 ",
        "300\n",
        "-1",
        "+300",
        "#300",
        "R300",
        "#R",
        "#RR300",
        "#R-1",
        "#A2",
        "#",
        *_MISSING,
    ],
)
def test_find_location_refuses(word: str) -> None:
    assert _world().find_location(word) is None


def test_it_reads_back_what_str_gives() -> None:
    g = _world()
    for n in (0, 300, 301):
        assert g.find_location(str(g.at(n))) == g.at(n)
    assert str(g.at(300)) == "#R300" and g.find_location(str(NOWHERE)) is None


def test_a_location_shows_its_number_not_its_world() -> None:
    assert repr(Location(_world(), room_vnum(300))) == "Location(vnum=room_vnum(300))"


def test_a_scouter_reaches_the_living_from_the_living_and_the_dead_from_the_dead() -> None:
    """_snet_reaches() compares two `in`s, which chain without their brackets."""
    g = _world()
    ch, other = _someone(g), Character(g, id=3)
    g.characters.add(other.id, other)
    ch.put_at(g.at(300))
    other.put_at(g.at(301))
    d = cast("GameSession", SimpleNamespace(character=other, state=ConnectionState.PLAYING))
    here, there = nn(g.at(300).room), nn(g.at(301).room)
    for flag in (RoomFlag.AL, RoomFlag.RHELL):
        for mine, theirs in ((False, False), (True, False), (False, True), (True, True)):
            here.room_flags, there.room_flags = (flag if on else RoomFlag(0) for on in (mine, theirs))
            assert _snet_reaches(ch, d) is (mine == theirs)

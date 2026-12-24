"""The places that are kept (PYTHON_PORT.md, "Places"): Locations in the game, rooms' numbers in the files."""

from __future__ import annotations

import pytest

from dbat.boot import check_start_rooms, renum_world
from dbat.commands.informative.look import _buoys_here  # pyright: ignore[reportPrivateUsage]
from dbat.consts import Direction
from dbat.entities import Character, Room
from dbat.entities.character import PlayerSpecials
from dbat.entities.game_world import game_world_create
from dbat.entities.location import NOWHERE
from dbat.legacy import hcontrol, time_file
from dbat.legacy.hcontrol import House
from dbat.legacy.pfile import PFILE_TAGS, PfileWriter, loads, reset
from dbat.legacy.text import TextReader
from dbat.net.resume import place_to_return_to
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.vnum import room_vnum, shop_vnum, zone_vnum

_PLACES = ("Home", "Room", "Droo", "Rad1", "Rad2", "Rad3")


def _world(*rooms: int) -> GameWorld:
    g = game_world_create()
    zone = g.zones.emplace(zone_vnum(3))
    zone.number = zone_vnum(3)
    for n in rooms:
        room = Room(g)
        room.number, room.zone, room.name = room_vnum(n), zone, f"Room {n}"
        g.put_room(room)
    return g


def _loaded(text: str) -> Character:
    ch = Character(game_world_create())
    ch.player_specials = PlayerSpecials()
    reset(ch)
    loads(ch, TextReader("test", text))
    return ch


def _written(ch: Character) -> str:
    w = PfileWriter(ch.world, ch, [], [])
    for t in PFILE_TAGS:
        if t.tag.strip() in _PLACES and t.write is not None:
            t.write(w, t.tag)
    return "".join(w.out)


def test_a_players_places() -> None:
    text = "Home: 1\nRoom: 4001\nDroo: 5002\nRad1: 40979\nRad3: 41000\n"
    ch = _loaded(text)
    at = ch.world.at
    assert (ch.hometown, ch.load_room, ch.droom) == (at(1), at(4001), at(5002))
    assert [ch.buoy(n) for n in (1, 2, 3)] == [at(40979), NOWHERE, at(41000)]
    assert sorted(_written(ch).split("\n")) == sorted(text.split("\n"))


def test_a_player_without_them() -> None:
    ch = _loaded("")
    assert ch.load_room == ch.world.at(300)  # what a file that doesn't say means
    assert not (ch.hometown or ch.droom or ch.buoy(1) or ch.buoys)
    assert _written(ch) == ""
    ch.load_room = NOWHERE
    assert _written(ch) == "Room: -1\n"
    assert _loaded("Room: -1\n").load_room is NOWHERE


@pytest.mark.parametrize("n", [0, -1])
def test_an_old_files_number_for_none(n: int) -> None:
    ch = _loaded(f"Home: {n}\nDroo: {n}\nRad2: {n}\n")
    assert not (ch.hometown or ch.droom or ch.buoys) and _written(ch) == ""


def test_the_shadow_dragons() -> None:
    g = _world()
    g.SHADOW_DRAGON1, g.SHADOW_DRAGON2 = g.at(4001), g.at(0)
    again = _world()
    time_file.loads(again, time_file.dumps(g, g.time_info), 0)
    assert [g.at(4001), g.at(0), NOWHERE] == [again.SHADOW_DRAGON1, again.SHADOW_DRAGON2, again.SHADOW_DRAGON3]


def test_a_houses_atrium() -> None:
    g = _world()
    text = hcontrol.dumps(g, [House(vnum=room_vnum(5), atrium=g.at(6)), House(vnum=room_vnum(7))])
    assert "Atrium: 6\n" in text and "Atrium: -1\n" in text
    houses = hcontrol.loads(g, TextReader("test", text))
    assert [h.atrium for h in houses] == [g.at(6), NOWHERE]


def test_exits_to_rooms_that_dont_exist_lead_nowhere() -> None:
    g = _world(0, 300, 301)
    room = nn(g.room(room_vnum(300)))
    kept = room.make_exit(Direction.NORTH, g.at(301))
    lost = room.make_exit(Direction.SOUTH, g.at(999))
    renum_world(g)
    assert kept.to_room == g.at(301) and lost.to_room is NOWHERE


def test_a_deleted_room_is_forgotten() -> None:
    g = _world(0, 300, 301, 302)
    rooms = g.config_info.room_nums
    rooms.mortal_start_room, rooms.immort_start_room, rooms.frozen_start_room = g.at(300), g.at(301), g.at(999)
    check_start_rooms(g)
    assert [g.r_immort_start_room, g.r_frozen_start_room] == [g.at(301), g.at(300)]
    here = nn(g.room(room_vnum(300)))
    here.make_exit(Direction.NORTH, g.at(301))
    here.make_exit(Direction.SOUTH, g.at(301)).keyword = "door"
    shop = g.shops.emplace(shop_vnum(3))
    shop.rooms = [g.at(301), g.at(302)]
    assert not g.delete_room(room_vnum(300))  # where mortals start
    assert g.delete_room(room_vnum(301))
    assert here.exit(Direction.NORTH) is None and nn(here.exit(Direction.SOUTH)).to_room is NOWHERE
    assert shop.rooms == [g.at(0), g.at(302)] and g.r_immort_start_room == g.at(0)


def test_where_a_session_is_taken_up_again() -> None:
    ch = _loaded("")
    at = ch.world.at
    ch.location = at(4001)
    assert place_to_return_to(ch) == at(4001)
    ch.location, ch.was_in_room = at(1), at(4002)  # idled into the void
    assert place_to_return_to(ch) == at(4002)
    ch.was_in_room = NOWHERE
    assert place_to_return_to(ch) == at(300)


def test_no_buoys_float_in_the_void(monkeypatch: pytest.MonkeyPatch) -> None:
    """Room 0 once stood for a buoy not launched, so everyone's floated there."""
    ch = _loaded("")
    told: list[str] = []
    monkeypatch.setattr(Character, "send", lambda self, text: told.append(text))  # pyright: ignore[reportUnknownLambdaType, reportUnknownArgumentType]
    _buoys_here(ch, ch.world.at(0))
    assert told == []
    ch.set_buoy(2, ch.world.at(40979))
    _buoys_here(ch, ch.world.at(40979))
    assert told == ["@CYour @cBuoy #2@C is floating here.@n\r\n"]

"""Rooms and their zones: the link is the room's own, whatever its number."""

from __future__ import annotations

from dbat.consts import SaveKind
from dbat.entities import Room, Zone
from dbat.entities.game_world import game_world_create
from dbat.legacy import rooms
from dbat.legacy.text import TextReader
from dbat.structs import GameWorld
from dbat.vnum import room_vnum, zone_vnum


def _world() -> GameWorld:
    """Zones 1 (100-199) and 2 (200-299)."""
    g = game_world_create()
    for n in (1, 2):
        zone = g.zones.emplace(zone_vnum(n))
        zone.number, zone.bot, zone.top = zone_vnum(n), n * 100, n * 100 + 99
        zone.cmd = zone.no_commands()
    return g


def _zone(g: GameWorld, n: int) -> Zone:
    zone = g.zone(zone_vnum(n))
    assert zone is not None
    return zone


def _add(g: GameWorld, n: int, zone: int) -> Room:
    room = Room(g)
    room.number, room.zone, room.name = room_vnum(n), _zone(g, zone), f"Room {n}"
    g.put_room(room)
    there = g.room(room_vnum(n))
    assert there is not None
    return there


def _numbers(zone: Zone) -> list[int]:
    return [room.number.value for room in zone.rooms()]


def test_a_room_belongs_where_it_is_put() -> None:
    g = _world()
    _add(g, 150, 1)
    _add(g, 120, 1)
    room = _add(g, 110, 2)  # a number in zone 1's range
    assert _numbers(_zone(g, 1)) == [120, 150]
    assert _numbers(_zone(g, 2)) == [110]
    assert room.zone is _zone(g, 2)
    assert g.zone_for_room(room_vnum(110)) is _zone(g, 2)
    assert g.zone_for_room(room_vnum(111)) is _zone(g, 1)  # no such room: where one would go


def test_moving_a_room() -> None:
    g = _world()
    room = _add(g, 150, 1)
    g.save_list.clear()
    edited = room.copy()
    edited.zone = _zone(g, 2)
    assert _numbers(_zone(g, 1)) == [150]  # an editor's copy changes nothing yet
    g.put_room(edited)
    assert g.room(room_vnum(150)) is room
    assert room.zone is _zone(g, 2)
    assert _numbers(_zone(g, 1)) == [] and _numbers(_zone(g, 2)) == [150]
    assert g.is_unsaved(zone_vnum(1), SaveKind.WLD) and g.is_unsaved(zone_vnum(2), SaveKind.WLD)


def test_a_deleted_room_leaves_its_zone() -> None:
    g = _world()
    _add(g, 150, 1)
    assert g.delete_room(room_vnum(150))
    assert _numbers(_zone(g, 1)) == []


def test_a_moved_room_is_reset_by_its_new_zone() -> None:
    g = _world()
    room = _add(g, 150, 1)
    room.move_to_zone(_zone(g, 2))
    room.dmg = 50
    _zone(g, 1).reset()
    assert room.dmg == 50
    _zone(g, 2).reset()
    assert room.dmg < 50


def test_a_moved_room_is_saved_and_loaded_in_its_new_zone() -> None:
    g = _world()
    _add(g, 150, 1)
    _add(g, 151, 1).move_to_zone(_zone(g, 2))
    files = {n: rooms.dumps(g, _zone(g, n)) for n in (1, 2)}
    again = _world()
    for n, text in files.items():
        rooms.loads(again, TextReader(f"world/wld/{n}.wld", text))
    assert _numbers(_zone(again, 1)) == [150]
    assert _numbers(_zone(again, 2)) == [151]


def test_a_room_file_decides_the_zone_not_the_number_in_the_record() -> None:
    g = _world()
    _add(g, 250, 2)
    text = rooms.dumps(g, _zone(g, 2)).replace("\n2 ", "\n1 ")
    again = _world()
    rooms.loads(again, TextReader("world/wld/2.wld", text))
    assert _numbers(_zone(again, 2)) == [250]

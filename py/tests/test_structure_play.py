"""Structures and Vehicles in play (entities/structures.py, systems/structures.py): standing in a place, listed and
looked at there, entered through the hatch and left from anywhere inside, walked about with doors of their own; their
zone, nesting, and where you come out when where they stood is gone; and saved with what lies on their tiles, kept
through a reboot and a copyover."""

from __future__ import annotations

import json
import os
import re
from collections.abc import Iterator

import pytest

from dbat.consts import AdminLevel, Direction, ExitFlag, Sector
from dbat.entities import Character, Room
from dbat.entities.areas import Coordinates, Tile
from dbat.entities.game_world import game_world_create
from dbat.entities.location import GridKind, GridRef
from dbat.entities.room import Exit
from dbat.entities.structures import Hatch, Structure, copy_prototype, standing_at
from dbat.harness import th
from dbat.net import admin_writes, copyover
from dbat.net.account_service import Refused
from dbat.net.accounts import Account
from dbat.net.login import start_room
from dbat.net.resume import place_to_return_to
from dbat.storage import structure_json, world_json
from dbat.storage.structures import make_structure, save_changed_structures
from dbat.storage.world import save_prototype
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.util.rng import circle_srandom
from dbat.vnum import obj_vnum, room_vnum, zone_vnum

C = Coordinates
S = GridKind.STRUCTURE
WHEN = 1_800_000_000

# A hall at (0, 0, 0), where it's entered, and a kitchen east of it, whose way up is a ladder through a trapdoor to an
# attic at (5, 5, 1)
HOUSE = {
    "format": 1,
    "number": 1,
    "name": "Capsule house, small",
    "keywords": "house capsule",
    "short_description": "a small capsule house",
    "long_description": "A small capsule house stands here.",
    "outside_description": "It is round and white.\n",
    "shapes": [{"reach": {"east": 1}, "sector": "inside", "name": "A hall", "description": "A plain hall.\n"}],
    "overrides": [
        {"at": [1, 0, 0], "name": "A kitchen",
         "exits": {"up": {"to": "#S:5:5:1", "keyword": "trapdoor", "door": True}}},
        {"at": [5, 5, 1], "name": "An attic", "description": "Dusty.\n", "sector": "inside",
         "exits": {"down": {"to": "#S:1:0:0"}}},
    ],
}  # fmt: skip


@pytest.fixture
def world() -> Iterator[GameWorld]:
    g = th.th_boot_at(WHEN)
    save_prototype(g, world_json.prototype_loads(g, S, "1.json", json.dumps(HOUSE)))
    g.structure_prototypes.next = 2
    yield g
    th.th_shutdown(g)


def _house(g: GameWorld, where: str = "300") -> Structure:
    made = make_structure(g, S, 1, nn(g.find_location(where)))
    assert isinstance(made, Structure), made
    return made


def _player(g: GameWorld, name: str = "Visitor", level: AdminLevel = AdminLevel.MORTAL) -> Character:
    ch = th.th_player(g, name, level)
    ch.leave()
    ch.put_at(g.at(300))
    return ch


def _typed(ch: Character, line: str) -> str:
    th.th_take_output(ch)
    th.th_type(ch, line)
    return re.sub(r"@.", "", th.th_output(ch))


def test_one_stands_in_a_place_listed_and_looked_at(world: GameWorld) -> None:
    house = _house(world)
    assert (house.number, house.ref, house.hatch) == (1, GridRef(S, 1), Hatch.CLOSED)
    assert standing_at(world, world.at(300)) == [house]
    ch = _player(world)
    assert "A small capsule house stands here." in _typed(ch, "look")
    seen = _typed(ch, "look house")
    assert "It is round and white." in seen and "Its hatch is closed." in seen
    assert "Its hatch is closed" in _typed(ch, "look hatch")  # (the hatch: the first standing there)
    assert "You can't take" in _typed(ch, "get house") or "You don't see" in _typed(ch, "get house")


def test_entering_through_the_hatch_and_leaving(world: GameWorld) -> None:
    house = _house(world)
    ch, other = _player(world), _player(world, "Onlooker")
    assert "Its hatch is closed." in _typed(ch, "enter house") and ch.location == world.at(300)
    assert "You open the hatch of a small capsule house." in _typed(ch, "open house")
    assert house.hatch is Hatch.OPEN and "opens the hatch of a small capsule house" in th.th_output(other)
    th.th_state_files(world)  # (its file, as the database has it)
    with open("structures/1.json", encoding="utf-8") as f:
        assert json.loads(f.read())["hatch"] == "open"  # (saved at once)
    th.th_take_output(other)
    assert "A hall" in _typed(ch, "enter house")
    assert ch.location == world.grid_tile(house.ref, C(0, 0, 0)) and isinstance(ch.location.place, Tile)
    assert "enters a small capsule house." in re.sub(r"@.", "", th.th_output(other))
    assert "A kitchen" in _typed(ch, "east")
    assert "Visitor comes out of a small capsule house." in _typed(ch, "leave") or ch.location == world.at(300)
    assert ch.location == world.at(300)


def test_walking_about_inside_with_doors_of_its_own(world: GameWorld) -> None:
    one, two = _house(world), _house(world)
    ch = _player(world, "Walker", AdminLevel.IMPLEMENTOR)
    _typed(ch, "goto #S1:1:0:0")
    assert "An attic" in _typed(ch, "up")  # the ladder, "#S:5:5:1", into this one
    assert ch.location == world.grid_tile(one.ref, C(5, 5, 1))
    _typed(ch, "down")
    _typed(ch, "close trapdoor")
    assert ExitFlag.CLOSED in nn(ch.exit(Direction.UP)).exit_info
    kitchen_two = nn(two.tile(C(1, 0, 0)))
    assert ExitFlag.CLOSED not in nn(kitchen_two.exit(Direction.UP)).exit_info  # (each its own door)
    assert nn(kitchen_two.exit(Direction.UP)).to_room == world.grid_tile(two.ref, C(5, 5, 1))
    assert nn(world.structure_prototypes[1].overrides[C(1, 0, 0)].exits[Direction.UP]).exit_info == ExitFlag.ISDOOR


def test_the_hatch_from_inside(world: GameWorld) -> None:
    house = _house(world)
    house.hatch = Hatch.OPEN
    ch = _player(world)
    _typed(ch, "enter house")
    hall = ch.location
    assert nn(ch.exit(Direction.OUTSIDE)) is house.hatch_exit and house.hatch_exit.to_room == world.at(300)
    _typed(ch, "close hatch")
    assert house.hatch is Hatch.CLOSED
    th.th_state_files(world)  # (its file, as the database has it)
    with open("structures/1.json", encoding="utf-8") as f:
        assert "hatch" not in json.loads(f.read())  # (closed, the default, isn't written)
    assert "closed" in _typed(ch, "out") and ch.location == hall
    _typed(ch, "east")
    _typed(ch, "leave")  # (from anywhere inside, the hatch closed or not)
    assert ch.location == world.at(300)
    assert "Only its owner, and those they authorize, may lock or unlock it." in _typed(ch, "lock house")


def test_its_zone_and_nesting(world: GameWorld) -> None:
    one = _house(world)
    two = _house(world, "#S1:0:0:0")  # standing in the first one's hall
    zone = nn(world.zone(zone_vnum(3)))
    assert nn(world.grid_tile(two.ref, C(1, 0, 0)).place).zone is zone is one.zone
    assert two.holders() == [one] and two.outermost() == world.at(300)
    assert one.would_hold_itself(world.grid_tile(two.ref, C(0, 0, 0)))
    assert one.would_hold_itself(world.grid_tile(one.ref, C(0, 0, 0)))
    assert not two.would_hold_itself(world.grid_tile(one.ref, C(1, 0, 0)))
    ch = _player(world)
    ch.leave()
    ch.put_at(world.grid_tile(one.ref, C(0, 0, 0)))
    assert "A small capsule house stands here." in _typed(ch, "look")


def test_where_you_come_out_when_where_it_stood_is_gone(world: GameWorld) -> None:
    one = _house(world)
    two = _house(world, "#S1:0:0:0")
    two.place_at(world.grid_tile(one.ref, C(9, 9, 9)))  # (a tile it hasn't)
    ch = _player(world)
    ch.leave()
    ch.put_at(world.grid_tile(two.ref, C(1, 0, 0)))
    _typed(ch, "leave")
    assert ch.location == world.at(300)  # where the one it stands in stands
    lost = _house(world)
    lost.place_at(world.place_named("#A9:0:0:0") or world.at(0))
    ch.leave()
    ch.put_at(world.grid_tile(lost.ref, C(0, 0, 0)))
    _typed(ch, "leave")
    assert ch.location == world.r_mortal_start_room


def test_goto_and_an_empty_tile_forgotten(world: GameWorld) -> None:
    house = _house(world)
    ch = _player(world, "Walker", AdminLevel.IMPLEMENTOR)
    assert "A hall" in _typed(ch, "goto #S1")  # its entrance
    assert ch.location == world.grid_tile(house.ref, C(0, 0, 0))
    _typed(ch, "goto 300")
    world.sweep_tiles()
    assert house.tiles == {} and world.structures[1] is house


def test_a_prototype_in_use_isnt_deleted(world: GameWorld) -> None:
    _house(world)
    boss = Account("Boss", superuser_level=AdminLevel.IMPLEMENTOR)
    with pytest.raises(Refused) as e:
        admin_writes.delete_prototype_document(world, boss, S, 1, "*")
    assert e.value.code == "in_use" and "#S1" in e.value.text


def _drop_in_kitchen(g: GameWorld, ch: Character) -> None:
    _typed(ch, "goto #S1:1:0:0")
    obj = nn(g.read_object(obj_vnum(317)))
    ch.inventory.add(obj)
    assert "You drop" in _typed(ch, f"drop {obj.name.split()[0]}")


def test_saved_with_what_lies_inside_and_back_after_a_reboot(world: GameWorld) -> None:
    house = _house(world)
    house.hatch = Hatch.OPEN
    ch = _player(world, "Walker", AdminLevel.IMPLEMENTOR)
    _drop_in_kitchen(world, ch)
    assert house.contents_changed
    save_changed_structures(world)
    assert not house.contents_changed
    th.th_state_files(world)  # (its file, as the database has it)
    with open("structures/1.json", encoding="utf-8") as f:
        saved = json.loads(f.read())
    assert list(saved["contents"]) == ["1:0:0"] and saved["standing"] == 300 and saved["hatch"] == "open"
    _typed(ch, "goto 300")
    th.th_stop(world)

    g = th.th_start_again(WHEN)
    again = g.structures[1]
    assert again.hatch is Hatch.OPEN and again.standing == g.at(300) and g.structures.next == 2
    kitchen = nn(again.tiles.get(C(1, 0, 0)))
    assert [o.item_number.value for o in kitchen.inventory if o.item_number is not None] == [317]
    assert not again.contents_changed
    th.th_stop(g)


def test_a_player_inside_comes_back_after_a_copyover(world: GameWorld, monkeypatch: pytest.MonkeyPatch) -> None:
    house = _house(world)
    ch = _player(world, "Walker", AdminLevel.IMPLEMENTOR)
    _drop_in_kitchen(world, ch)  # (and stays there)
    resume = str(place_to_return_to(ch))  # (where a copyover brings them back: bring_back())
    assert resume == "#S1:1:0:0"
    started: list[list[str]] = []

    def replace(exe: str, args: list[str]) -> None:
        started.append(args)

    monkeypatch.setattr(copyover.platform, "replace_process", replace)
    world.launch_dir = os.getcwd()
    with pytest.raises(SystemExit):  # (the exec, which "failed")
        copyover.finish_copyover(world)
    assert started
    th.th_stop(world)

    g = th.th_start_again(WHEN)
    assert len(list(nn(g.structures[1].tiles.get(C(1, 0, 0))).inventory)) == 1
    back = nn(th.th_existing_player(g, "Walker"))
    where = nn(g.place_named(resume))
    assert where.exists() and where == g.grid_tile(house.ref, C(1, 0, 0))
    back.load_room = where
    assert start_room(back) == where
    th.th_stop(g)


def test_its_file_with_a_special_layout_and_what_lay_where_it_has_no_tile(world: GameWorld) -> None:
    house = _house(world)
    house.special = copy_prototype(world.structure_prototypes[1])
    house.special.overrides[C(1, 0, 0)].name = "A bigger kitchen"
    house.owner, house.authorized = 7, {9, 8}
    text = structure_json.structure_dumps(house)
    saved = json.loads(text)
    assert (
        saved["owner"] == 7
        and saved["authorized"] == [8, 9]
        and saved["special"]["overrides"][0]["name"] == ("A bigger kitchen")
    )
    g = game_world_create()
    for n in (1, 2):
        world_json.prototype_loads(g, S, f"{n}.json", json.dumps(HOUSE | {"number": n}))
    back = structure_json.structure_loads(g, S, "1.json", text)
    assert nn(back.special).overrides[C(1, 0, 0)].name == "A bigger kitchen" and back.layout is back.special
    assert back.owner == 7 and back.authorized == {8, 9}

    # what lay on a tile its layout no longer has is put at its entrance
    obj = nn(world.read_object(obj_vnum(317)))
    obj.put_at(world.grid_tile(house.ref, C(5, 5, 1)))
    moved = json.loads(structure_json.structure_dumps(house))
    moved["special"] = None
    moved["number"] = 2
    world_json.prototype_loads(world, S, "3.json", json.dumps(HOUSE | {"number": 3, "overrides": []}))
    moved["prototype"] = 3
    again = structure_json.structure_loads(world, S, "2.json", json.dumps(moved))
    assert [o.item_number for o in nn(again.tiles.get(C(0, 0, 0))).inventory] == [obj_vnum(317)]
    assert again.contents_changed  # (to be saved so)


# ---- the same house built of rooms, played beside it ----

_ROOMS = {C(0, 0, 0): 387, C(1, 0, 0): 388, C(5, 5, 1): 389}


def _as_rooms(g: GameWorld) -> None:
    """The house as rooms 387-389 of zone 3 (room 300's, where it stands), its hall's way out a closed hatch to room
    300, as a Structure's is."""
    zone = nn(g.zone(zone_vnum(3)))
    for at, n in _ROOMS.items():
        room = Room(g)
        room.number, room.zone, room.sector_type = room_vnum(n), zone, Sector.INSIDE
        room.name = {C(0, 0, 0): "A hall", C(1, 0, 0): "A kitchen", C(5, 5, 1): "An attic"}[at]
        room.description = "A plain hall.\r\n" if at != C(5, 5, 1) else "Dusty.\r\n"
        g.put_room(room)
    hall, kitchen, attic = (nn(g.room(room_vnum(n))) for n in _ROOMS.values())
    hall.set_exit(Direction.EAST, Exit(to_room=g.at(388)))
    hall.set_exit(Direction.OUTSIDE, Exit(keyword="hatch", key=None, to_room=g.at(300),
                                         exit_info=ExitFlag.ISDOOR | ExitFlag.PICKPROOF | ExitFlag.CLOSED))  # fmt: skip
    kitchen.set_exit(Direction.WEST, Exit(to_room=g.at(387)))
    kitchen.set_exit(Direction.UP, Exit(keyword="trapdoor", exit_info=ExitFlag.ISDOOR, to_room=g.at(389)))
    attic.set_exit(Direction.DOWN, Exit(to_room=g.at(388)))


def _same_words(text: str) -> str:
    text = re.sub(r"#S1:(-?\d+):(-?\d+):(-?\d+)", r"<\1,\2,\3>", text)
    for at, n in _ROOMS.items():
        text = re.sub(rf"\b{n}\b", f"<{at.x},{at.y},{at.z}>", text)
    return re.sub(r"@.", "", text)


def _played(in_rooms: bool) -> str:
    g = th.th_boot_at(WHEN)
    try:
        save_prototype(g, world_json.prototype_loads(g, S, "1.json", json.dumps(HOUSE)))
        house = _house(g)
        _as_rooms(g)
        circle_srandom(g, 1234)
        ch = _player(g, "Rover")
        ch.leave()
        ch.put_at(g.at(387) if in_rooms else g.grid_tile(house.ref, C(0, 0, 0)))
        thing = nn(g.read_object(obj_vnum(nn(next(iter(g.object_prototypes.vnums())).value))))  # (one with no script)
        ch.inventory.add(thing)
        word = thing.name.split()[0]
        out: list[str] = []
        for line in ["look", "exits", "east", "look", "close trapdoor", "up", "open trapdoor", "up", "look", "down",
                     f"drop {word}", "look", f"get {word}", "inventory", "west", "look", "outside", "open hatch",
                     "close hatch"]:  # fmt: skip
            th.th_take_output(ch)
            th.th_type(ch, line)
            out.append(f"> {line}\n{th.th_output(ch)}")
        return _same_words("".join(out))
    finally:
        th.th_shutdown(g)


def test_a_player_is_shown_the_same_as_in_rooms() -> None:
    assert _played(in_rooms=False) == _played(in_rooms=True)

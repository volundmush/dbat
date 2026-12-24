"""deploy and pack with Structures (the migration's M6b, commands/objects.py): a capsule that a prototype names makes a
Structure (or Vehicle) of it where its player stands, theirs; pack sells one of a kind deploy makes, for its
prototype's price, to its owner alone, and it goes with whatever lies inside; a prototype's capsule and price in its
file and the database, and its capsule cleared when that object prototype is deleted; its tiles' resets, run once as
one is made."""

from __future__ import annotations

import json
import re
from collections.abc import Iterator

import pytest

from dbat.consts import AdminLevel, ItemType, Sector
from dbat.entities import Character, Object
from dbat.entities.areas import Coordinates
from dbat.entities.location import GridKind
from dbat.entities.structures import Structure
from dbat.harness import th
from dbat.storage import world_json
from dbat.storage.world import save_prototype
from dbat.storage.world_json import StructurePrototypeFile
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.vnum import obj_vnum, room_vnum

S, V = GridKind.STRUCTURE, GridKind.VEHICLE
HOUSE = {"format": 1, "number": 1, "name": "Small capsule house", "keywords": "house capsule",
         "short_description": "a small capsule house", "long_description": "A small capsule house stands here.",
         "shapes": [{"reach": {"east": 1}, "sector": "inside", "flags": ["house"], "name": "A room"}],
         "price": 65000}  # fmt: skip
BUGGY = {"format": 1, "number": 1, "name": "Buggy", "keywords": "buggy", "short_description": "a little buggy",
         "shapes": [{"sector": "inside", "name": "A seat"}], "controls": [0, 0, 0], "fuel": 20}  # fmt: skip


def _capsules(g: GameWorld) -> tuple[obj_vnum, obj_vnum]:
    """Two object prototypes of the test world, to be capsules."""
    first, second = obj_vnum(320), obj_vnum(321)
    assert g.obj_proto(first) is not None and g.obj_proto(second) is not None
    return first, second


@pytest.fixture
def world() -> Iterator[GameWorld]:
    g = th.th_boot_at(1_800_000_000)
    house, buggy = _capsules(g)
    save_prototype(g, world_json.prototype_loads(g, S, "1.json", json.dumps({**HOUSE, "capsule": house.value})))
    save_prototype(g, world_json.prototype_loads(g, V, "1.json", json.dumps({**BUGGY, "capsule": buggy.value})))
    yield g
    th.th_shutdown(g)


def _player(g: GameWorld, name: str) -> Character:
    ch = th.th_player(g, name, AdminLevel.MORTAL)
    ch.leave()
    ch.put_at(g.at(300))
    ch.rp = 10
    return ch


def _typed(ch: Character, line: str) -> str:
    th.th_take_output(ch)
    th.th_type(ch, line)
    return re.sub(r"@.", "", th.th_output(ch))


def _carry(ch: Character, vnum: obj_vnum) -> Object:
    obj = nn(ch.world.read_object(vnum))
    ch.inventory.add(obj)
    return obj


def _money_here(ch: Character) -> int:
    return sum(o.value[0] for o in ch.location.contents if o.type_flag == ItemType.MONEY)


def test_deploy_makes_a_structure_of_the_capsule_where_its_player_stands(world: GameWorld) -> None:
    g = world
    ch = _player(g, "Builder")
    capsule = _carry(ch, _capsules(g)[0])
    nn(g.room(room_vnum(300))).sector_type = Sector.FIELD
    seen = _typed(ch, "deploy")
    assert "a small capsule house is visible in its place!" in seen
    house = next(iter(g.structures.values()))
    assert house.standing == g.at(300) and house.owner == ch.idnum and house.prototype == 1
    assert capsule not in ch.inventory and capsule not in list(g.each_object())
    assert "A small capsule house stands here." in _typed(ch, "look")
    assert "You do not have any house type capsules to deploy." in _typed(ch, "deploy")


def test_deploy_keeps_its_rules(world: GameWorld) -> None:
    g = world
    ch = _player(g, "Builder")
    _carry(ch, _capsules(g)[0])
    ch.rp = 9
    assert "required to have (not spend) 10 RPP" in _typed(ch, "deploy")
    ch.rp = 10
    nn(g.room(room_vnum(300))).sector_type = Sector.INSIDE
    assert "can not deploy that in this kind of area" in _typed(ch, "deploy")
    assert not g.structures


def test_a_vehicle_deploys_from_its_capsule_too(world: GameWorld) -> None:
    g = world
    ch = _player(g, "Driver")
    _carry(ch, _capsules(g)[1])
    nn(g.room(room_vnum(300))).sector_type = Sector.FIELD
    assert "a little buggy is visible in its place!" in _typed(ch, "deploy")
    buggy = next(iter(g.vehicles.values()))
    assert buggy.owner == ch.idnum and buggy.fuel == 20


def test_pack_sells_it_to_its_owner_and_it_goes_with_what_lies_inside(world: GameWorld) -> None:
    g = world
    ch, other = _player(g, "Owner"), _player(g, "Other")
    _carry(ch, _capsules(g)[0])
    nn(g.room(room_vnum(300))).sector_type = Sector.FIELD
    _typed(ch, "deploy")
    house = next(iter(g.structures.values()))
    inside = nn(g.read_object(_capsules(g)[1]))
    inside.put_at(nn(house.tile(Coordinates(1, 0, 0))).location)
    guest = _player(g, "Guest")
    guest.leave()
    guest.put_at(nn(house.tile(Coordinates(0, 0, 0))).location)

    assert "This will sell off your house" in _typed(ch, "pack house")
    assert "You do not own this house." in _typed(other, "pack house yes")
    seen = _typed(ch, "pack house yes")
    assert "You push a hidden button on a small capsule house" in seen
    assert not g.structures and inside not in list(g.each_object())
    assert guest.location == g.at(300)  # (whoever was inside comes out)
    assert _money_here(ch) == 65000


def test_pack_refuses_one_no_capsule_makes(world: GameWorld) -> None:
    g = world
    ch = _player(g, "Owner")
    nn(g.structure_prototypes.get(1)).capsule = None
    from dbat.storage.structures import make_structure

    house = make_structure(g, S, 1, g.at(300), ch.idnum)
    assert isinstance(house, Structure)
    assert "That isn't something you can pack up!" in _typed(ch, "pack house yes")
    assert g.structures


def test_capsule_and_price_are_kept_and_a_deleted_capsule_is_cleared(world: GameWorld) -> None:
    g = world
    house_capsule = _capsules(g)[0]
    p = nn(g.structure_prototypes.get(1))
    document = world_json.prototype_document(p)
    assert document.capsule == house_capsule.value and document.price == 65000
    stored = g.world_store.get("structure_prototypes", 1)
    assert isinstance(stored, StructurePrototypeFile) and stored.capsule == house_capsule.value
    g.delete_object_prototype(house_capsule)
    assert p.capsule is None
    stored = g.world_store.get("structure_prototypes", 1)
    assert isinstance(stored, StructurePrototypeFile) and stored.capsule is None


def test_a_prototypes_tile_resets_run_once_as_one_is_made(world: GameWorld) -> None:
    g = world
    sink = obj_vnum(322)
    reset = {"do": "load_object", "obj": sink.value, "limit": 10000}
    document = {**HOUSE, "number": 2, "overrides": [{"at": [1, 0, 0], "resets": [reset]}]}
    p = world_json.prototype_loads(g, S, "2.json", json.dumps(document))
    g.structure_prototypes.next = 3
    save_prototype(g, p)
    stored = g.world_store.get("structure_prototypes", 2)
    assert isinstance(stored, StructurePrototypeFile) and stored.overrides[0].resets[0].do == "load_object"

    from dbat.storage.structures import make_structure

    made = [make_structure(g, S, 2, g.at(300)) for _ in range(2)]
    for house in made:
        assert isinstance(house, Structure)
        assert [o.item_number for o in nn(house.tile(Coordinates(1, 0, 0))).inventory] == [sink]
        assert not list(nn(house.tile(Coordinates(0, 0, 0))).inventory)
    again = make_structure(g, S, 2, g.at(300), number=9)  # (an undo's: put back, nothing put there)
    assert isinstance(again, Structure) and not list(nn(again.tile(Coordinates(1, 0, 0))).inventory)

    staff = th.th_player(g, "Staff", AdminLevel.IMPLEMENTOR)
    staff.leave()
    first = made[0]
    assert isinstance(first, Structure)
    staff.put_at(nn(first.tile(Coordinates(1, 0, 0))).location)
    seen = _typed(staff, "stat room")
    assert "Zone commands in this room:" in seen and "None!" not in seen.split("Zone commands in this room:")[1]

    g.delete_object_prototype(sink)
    assert not p.overrides[Coordinates(1, 0, 0)].resets
    stored = g.world_store.get("structure_prototypes", 2)
    assert isinstance(stored, StructurePrototypeFile) and not stored.overrides[0].resets

"""The entities' components (PYTHON_PORT.md §8.8): inventories, occupants, equipment, and leave()."""

from __future__ import annotations

from dbat.consts import VAL_CONTAINER_CAPACITY, ItemType, WearSlot
from dbat.dg.registry import register_character
from dbat.entities import Character, Object
from dbat.entities.game_world import game_world_create
from dbat.entities.objects import create_obj
from dbat.structs import GameWorld, player_special_data
from dbat.vnum import room_vnum


def _world() -> GameWorld:
    g = game_world_create()
    for n in (1, 2):
        r = g.rooms.emplace(room_vnum(n))
        r.number = room_vnum(n)
    return g


def _char(g: GameWorld, id_: int) -> Character:
    ch = Character(g)
    ch.id = id_
    ch.player_specials = player_special_data()
    register_character(g, ch)
    return ch


def _thing(g: GameWorld, weight: int) -> Object:
    obj = create_obj(g)
    obj.weight = weight
    return obj


def test_inventory_and_leave() -> None:
    g = _world()
    ch = _char(g, 1)
    sword, shield = _thing(g, 10), _thing(g, 20)
    ch.inventory.add(sword)
    ch.inventory.add(shield)
    assert list(ch.inventory) == [shield, sword]  # newest first
    assert ch.inventory.first() is shield and len(ch.inventory) == 2
    assert (ch.carry_weight, ch.carry_items, sword.carried_by) == (30, 2, ch)
    sword.leave()
    assert list(ch.inventory) == [shield] and sword.carried_by is None and ch.carry_weight == 20


def test_snapshot_iteration() -> None:
    g = _world()
    ch = _char(g, 1)
    things = [_thing(g, 1) for _ in range(3)]
    for t in things:
        ch.inventory.add(t)
    seen: list[Object] = []
    for t in ch.inventory:  # taking one out before its turn passes it over
        seen.append(t)
        if t is things[2]:
            things[1].leave()
    assert seen == [things[2], things[0]]


def test_containers_carry_weight() -> None:
    g = _world()
    ch = _char(g, 1)
    bag, coin = _thing(g, 2), _thing(g, 5)
    bag.type_flag, bag.value[VAL_CONTAINER_CAPACITY] = ItemType.CONTAINER, 50
    ch.inventory.add(bag)
    bag.inventory.add(coin)
    assert list(bag.inventory) == [coin] and coin.in_obj is bag
    assert (bag.weight, ch.carry_weight) == (7, 7)
    assert coin.room is None
    coin.leave()
    assert (bag.weight, ch.carry_weight, coin.in_obj) == (2, 2, None)


def test_rooms_and_occupants() -> None:
    g = _world()
    ch = _char(g, 1)
    here = g.rooms.find(room_vnum(1))
    assert here is not None
    here.occupants.add(ch)
    assert list(here.occupants) == [ch] and ch.room is here
    rock = _thing(g, 3)
    here.inventory.add(rock)
    assert list(here.inventory) == [rock] and rock.room is here
    ch.leave()
    assert list(here.occupants) == [] and ch.room is None


def test_equipment() -> None:
    g = _world()
    ch = _char(g, 1)
    here = g.rooms.find(room_vnum(1))
    assert here is not None
    here.occupants.add(ch)
    hat = _thing(g, 1)
    ch.equipment.equip(hat, WearSlot.NECK_1)
    assert ch.equipment[WearSlot.NECK_1] is hat and list(ch.equipment) == [hat] and len(ch.equipment) == 23
    assert hat.worn_by is ch and hat.room is here
    assert (
        ch.equipment.unequip(WearSlot.NECK_1) is hat and ch.equipment[WearSlot.NECK_1] is None and hat.worn_on is None
    )

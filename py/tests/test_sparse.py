"""The entities' sparse dicts (PYTHON_PORT.md §8.12): absence is the empty value, walks go by the keys' family whatever
order the keys came in, and copies share no container."""

from __future__ import annotations

from dbat.consts import BonusTrait, Direction, WearSlot
from dbat.entities import Character, Object, Room
from dbat.entities.characters import char_assign
from dbat.entities.game_world import game_world_create
from dbat.olc.genwld import copy_room_value
from dbat.sparse import set_or_drop
from dbat.structs import room_direction_data
from dbat.vnum import room_vnum


def test_an_empty_value_is_an_absence() -> None:
    d: dict[str, int] = {}
    set_or_drop(d, "a", 3, 0)
    set_or_drop(d, "b", 0, 0)
    assert d == {"a": 3}
    set_or_drop(d, "a", 0, 0)
    set_or_drop(d, "c", None, 0)
    assert d == {}


def test_equipment_is_walked_by_slot() -> None:
    g = game_world_create()
    ch = Character(g)
    things = {slot: Object(g) for slot in WearSlot}
    for slot in reversed(WearSlot):
        ch.worn[slot] = things[slot]
    assert list(ch.equipment) == list(things.values()) and len(ch.equipment) == len(WearSlot)
    del ch.worn[WearSlot.NECK_1]
    assert ch.equipment[WearSlot.NECK_1] is None and len(ch.equipment) == len(WearSlot) - 1


def test_a_walk_sees_what_changes_during_it() -> None:
    g = game_world_create()
    ch = Character(g)
    hat, shoes, late = Object(g), Object(g), Object(g)
    ch.worn[WearSlot.FEET], ch.worn[WearSlot.HEAD] = shoes, hat
    seen: list[Object] = []
    for obj in ch.equipment:
        seen.append(obj)
        if obj is hat:
            del ch.worn[WearSlot.FEET]  # (as a script that purges it would)
            ch.worn[WearSlot.EYE] = late
    assert seen == [hat, late]


def test_exits() -> None:
    g = game_world_create()
    room = Room(g)
    for d in reversed(Direction):
        room.set_exit(d, room_direction_data(to_room=room_vnum(d.id)))
    assert [e.to_room for d in Direction if (e := room.exit(d)) is not None] == [room_vnum(d.id) for d in Direction]
    copied = copy_room_value(room)
    assert copied.exits is not room.exits and copied.exit(Direction.UP) is not room.exit(Direction.UP)
    room.set_exit(Direction.UP, None)
    assert room.exit(Direction.UP) is None and Direction.UP not in room.exits
    assert copied.exit(Direction.UP) is not None


def test_bonuses() -> None:
    g = game_world_create()
    ch = Character(g)
    ch.set_bonus(BonusTrait.LONER, 2)
    ch.set_bonus(BonusTrait.SAGE, 1)
    assert ch.has_bonus(BonusTrait.LONER) and ch.bonus(BonusTrait.LONER) == 2 and not ch.has_bonus(BonusTrait.MUTE)
    ch.set_bonus(BonusTrait.LONER, 0)
    assert ch.bonuses == {BonusTrait.SAGE: 1}


def test_a_copy_shares_what_is_worn_but_not_the_dict() -> None:
    g = game_world_create()
    ch, to = Character(g), Character(g)
    hat = Object(g)
    ch.worn[WearSlot.HEAD] = hat
    ch.set_bonus(BonusTrait.SAGE, 1)
    char_assign(to, ch)
    assert to.worn is not ch.worn and to.worn == {WearSlot.HEAD: hat}
    assert to.bonuses is not ch.bonuses and to.bonuses == {BonusTrait.SAGE: 1}

"""The entities' sparse dicts (PYTHON_PORT.md §8.12): absence is the empty value, walks go by the keys' family whatever
order the keys came in, and copies share no container."""

from __future__ import annotations

from dbat.consts import BonusTrait, Condition, Direction, History, Limb, NewsBoard, Stat, WearSlot
from dbat.entities import Character, Object, Room
from dbat.entities.characters import char_assign
from dbat.entities.game_world import game_world_create
from dbat.olc.genwld import copy_room_value
from dbat.sparse import set_or_drop
from dbat.structs import player_special_data, room_direction_data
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


def _player() -> Character:
    ch = Character(game_world_create())
    ch.player_specials = player_special_data()
    return ch


def test_a_characters_values_are_absent_when_empty() -> None:
    ch = _player()
    assert ch.limb(Limb.LEFT_LEG) == 0 and ch.training(Stat.SPEED) == 0 and ch.condition(Condition.THIRST) == 0
    assert ch.last_read(NewsBoard.BUILDER) == 0
    ch.set_limb(Limb.LEFT_LEG, -5)  # (a limb can be worse than gone)
    ch.set_training(Stat.SPEED, 7)
    ch.set_condition(Condition.THIRST, -1)
    ch.set_last_read(NewsBoard.BUILDER, 99)
    assert ch.limb(Limb.LEFT_LEG) == -5 and ch.training(Stat.SPEED) == 7 and ch.condition(Condition.THIRST) == -1
    ch.set_limb(Limb.LEFT_LEG, 0)
    ch.set_training(Stat.SPEED, 0)
    ch.set_condition(Condition.THIRST, 0)
    ch.set_last_read(NewsBoard.BUILDER, 0)
    ps = ch.player_specials
    assert ps is not None and not (ch.limbs or ch.news_read or ps.training or ps.conditions)


def test_buoys() -> None:
    """Room 0 is one not launched; none is another state (-1 in the file)."""
    ch = _player()
    assert ch.buoy(2) == room_vnum(0)
    ch.set_buoy(2, room_vnum(45000))
    ch.set_buoy(3, None)
    assert ch.buoys == {2: room_vnum(45000), 3: None} and ch.buoy(3) is None
    ch.set_buoy(2, room_vnum(0))
    assert ch.buoys == {3: None}


def test_a_stat_is_a_field_of_the_abilities() -> None:
    ch = _player()
    for n, stat in enumerate(Stat, 10):
        stat.set_in(ch.real_abils, n)
    a = ch.real_abils
    assert [a.str, a.intel, a.wis, a.dex, a.con, a.cha] == [10, 11, 12, 13, 14, 15]
    assert [s.of(a) for s in Stat] == list(range(10, 16))


def test_an_empty_history_is_absent() -> None:
    ps = _player().player_specials
    assert ps is not None and ps.comm_hist.get(History.TELL) is None

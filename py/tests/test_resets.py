"""What a reset puts back in a room (entities/resets.py), and the old zone files' commands made into it."""

from __future__ import annotations

from collections.abc import Iterable
from types import SimpleNamespace
from typing import cast

from dbat.consts import Direction, SaveKind, ScriptType, WearSlot
from dbat.entities import Object, Room, Zone
from dbat.entities.game_world import game_world_create
from dbat.entities.resets import (
    AttachTrigger,
    DoorState,
    GiveObject,
    LoadMob,
    LoadObject,
    PutObject,
    RemoveObject,
    Reset,
    SetDoor,
    SetVariable,
    WearObject,
    each_reset,
)
from dbat.entities.room import Exit
from dbat.legacy.reset_commands import ResetCommand, give_commands, to_commands, to_resets
from dbat.net.session import GameSession
from dbat.olc.zedit import ZoneEditor
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.vnum import mob_vnum, obj_vnum, room_vnum, trig_vnum, vnum_range, zone_vnum

C = ResetCommand
ROOM = room_vnum(100)


def _made(*commands: ResetCommand) -> tuple[list[Reset], list[str]]:
    """Room 100's resets, and what couldn't be one."""
    told: list[str] = []
    made = to_resets(commands, lambda c, why: told.append(f"{c.command} {why}"))
    return made.get(ROOM, []), told


def _world() -> GameWorld:
    """Zone 1 with rooms 100 and 101, zone 2 with none; mobs 1 and 2, objects 10 to 12 (11 and 12 containers)."""
    g = game_world_create()
    for n in (1, 2):
        zone = g.zones.emplace(zone_vnum(n))
        zone.number, zone.numbers, zone.reset_mode = zone_vnum(n), vnum_range(n * 200 - 200, n * 200 - 1), 2
    for n in (100, 101):
        room = Room(g)
        room.number, room.zone, room.name = room_vnum(n), _zone(g, 1), f"Room {n}"
        g.put_room(room)
    for n in (1, 2):
        g.mob_prototypes.emplace(mob_vnum(n)).nr = mob_vnum(n)
    for n in (10, 11, 12):
        g.object_prototypes.emplace(obj_vnum(n)).item_number = obj_vnum(n)
    return g


def _zone(g: GameWorld, n: int) -> Zone:
    zone = g.zone(zone_vnum(n))
    assert zone is not None
    return zone


def _room(g: GameWorld, n: int = 100) -> Room:
    room = g.room(room_vnum(n))
    assert room is not None
    return room


# ---- the old commands ----


def test_a_mob_holds_what_it_wears_and_carries() -> None:
    resets, told = _made(
        C("M", False, 1, 5, 100, 2, 10),
        C("G", True, 10, 9, -1, -1, 20),
        C("E", True, 11, 9, WearSlot.NECK_1.id, -1, 30),
        C("M", False, 2, 1, 100),
    )
    assert told == []
    assert resets == [
        LoadMob(mob_vnum(1), 5, 2, 10,
                [GiveObject(obj_vnum(10), 9, 20), WearObject(obj_vnum(11), WearSlot.NECK_1, 9, 30)]),
        LoadMob(mob_vnum(2), 1),
    ]  # fmt: skip


def test_contents_are_held_by_their_container() -> None:
    resets, told = _made(
        C("O", False, 12, 9, 100),
        C("P", True, 11, 9, 12),  # in the 12
        C("P", True, 10, 9, 11),  # in the 11 that's in it
        C("P", True, 10, 9, 12),
    )
    assert told == []
    inner = PutObject(obj_vnum(11), 9, then=[PutObject(obj_vnum(10), 9)])
    assert resets == [LoadObject(obj_vnum(12), 9, then=[inner, PutObject(obj_vnum(10), 9)])]


def test_a_mob_that_follows_another_goes_with_it() -> None:
    resets, _ = _made(
        C("M", False, 1, 5, 100),
        C("M", True, 2, 9, 100),
        C("G", True, 10, 9),  # the second mob's
        C("M", True, 2, 9, 100),
    )
    assert resets == [
        LoadMob(mob_vnum(1), 5, then=[LoadMob(mob_vnum(2), 9, then=[GiveObject(obj_vnum(10), 9)]),
                                      LoadMob(mob_vnum(2), 9)])
    ]  # fmt: skip


def test_doors_always_run_and_end_what_came_before() -> None:
    resets, told = _made(C("M", False, 1, 5, 100), C("D", False, 100, 2, 1), C("G", True, 10, 9))
    assert resets == [LoadMob(mob_vnum(1), 5), SetDoor(Direction.SOUTH, DoorState.CLOSED)]
    assert told == ["G left out: no mob is loaded before it"]


def test_triggers_and_variables_go_to_what_they_follow_or_the_room() -> None:
    mob, obj, room = ScriptType.MOB.id, ScriptType.OBJECT.id, ScriptType.ROOM.id
    resets, told = _made(
        C("T", False, room, 7, 100),
        C("M", False, 1, 5, 100),
        C("T", True, mob, 8, 100),
        C("G", True, 10, 9),
        C("V", True, obj, 3, 100, sarg1="mood", sarg2="grim"),
    )
    assert told == []
    given = GiveObject(obj_vnum(10), 9, then=[SetVariable("mood", "grim", 3)])
    assert resets == [
        AttachTrigger(trig_vnum(7)),
        LoadMob(mob_vnum(1), 5, then=[AttachTrigger(trig_vnum(8)), given]),
    ]


def test_commands_that_could_never_work_are_told_and_left_out() -> None:
    resets, told = _made(
        C("P", True, 10, 9, 11), C("E", True, 10, 9, 1), C("X", False), C("O", False, 10, 9, -1), C("N"), C("*")
    )
    assert resets == []
    assert [line.split(":")[0] for line in told] == ["P left out", "E left out", "X left out", "O left out"]


def test_a_container_not_yet_loaded_gives_way_to_the_first_object() -> None:
    resets, told = _made(C("O", False, 12, 9, 100), C("P", True, 10, 9, 11), C("P", True, 11, 9, 12))
    assert resets == [LoadObject(obj_vnum(12), 9, then=[PutObject(obj_vnum(10), 9), PutObject(obj_vnum(11), 9)])]
    assert told == ["P goes in object 12: object 11 isn't loaded before it"]


def test_as_commands_and_back() -> None:
    resets: list[Reset] = [
        SetDoor(Direction.EAST, DoorState.LOCKED),
        RemoveObject(obj_vnum(10)),
        LoadObject(obj_vnum(12), 3, 1, 5, [PutObject(obj_vnum(11), 2, 6, [PutObject(obj_vnum(10))]),
                                           PutObject(obj_vnum(10))]),
        LoadMob(mob_vnum(1), 4, 2, 7, [SetVariable("a", "b", 2), WearObject(obj_vnum(10), WearSlot.NECK_1),
                                       GiveObject(obj_vnum(11)), LoadMob(mob_vnum(2))]),
        AttachTrigger(trig_vnum(9)),
    ]  # fmt: skip
    room = _room(_world())
    room.resets = resets
    again, told = _made(*to_commands(room))
    assert told == []
    assert again == resets


def test_two_zones_commands_for_one_room_are_both_kept() -> None:
    g = _world()
    give_commands(_zone(g, 1), [C("M", False, 1, 5, 100)], print)
    give_commands(_zone(g, 2), [C("M", False, 2, 5, 100)], print)
    assert _room(g).resets == [LoadMob(mob_vnum(1), 5), LoadMob(mob_vnum(2), 5)]


# ---- running them ----


def _here(room: Room) -> dict[str, list[int]]:
    """Who and what is in the room, and on them and in it, by number."""
    out: dict[str, list[int]] = {}

    def things(where: str, objs: Iterable[Object]) -> None:
        for obj in objs:
            out.setdefault(where, []).append(nn(obj.item_number).value)
            things(f"in {nn(obj.item_number).value}", obj.inventory)

    for ch in room.occupants:
        out.setdefault("mobs", []).append(ch.nr.value if ch.nr is not None else -1)
        things(f"on {ch.nr}", ch.inventory)
    things("floor", room.inventory)
    return {where: sorted(numbers) for where, numbers in out.items()}


def test_a_reset_loads_everything_up_to_its_limits() -> None:
    g = _world()
    _room(g).resets = [
        LoadMob(mob_vnum(1), 1, then=[GiveObject(obj_vnum(10), 9), LoadMob(mob_vnum(2), 9)]),
        LoadObject(obj_vnum(12), 9, 1, then=[PutObject(obj_vnum(11), 9, then=[PutObject(obj_vnum(10), 9)])]),
    ]
    _zone(g, 1).reset()
    once = {"mobs": [1, 2], "on 1": [10], "floor": [12], "in 12": [11], "in 11": [10]}
    assert _here(_room(g)) == once
    _zone(g, 1).reset()  # mob 1 is at its limit, so nothing of its; object 12 at the room's
    assert _here(_room(g)) == once


def test_what_does_not_load_brings_nothing_with_it() -> None:
    g = _world()
    _room(g).resets = [LoadObject(obj_vnum(12), 0, then=[PutObject(obj_vnum(10), 9), LoadMob(mob_vnum(1), 9)])]
    _zone(g, 1).reset()
    assert _here(_room(g)) == {}


def test_doors_and_removal() -> None:
    g = _world()
    room = _room(g)
    door = Exit()
    room.set_exit(Direction.NORTH, door)
    room.resets = [LoadObject(obj_vnum(10), 9), RemoveObject(obj_vnum(10)), SetDoor(Direction.NORTH, DoorState.LOCKED),
                   SetDoor(Direction.SOUTH, DoorState.OPEN)]  # fmt: skip  # (no door there: passed over)
    _zone(g, 1).reset()
    assert _here(room) == {}
    from dbat.consts import ExitFlag

    assert door.exit_info == ExitFlag.CLOSED | ExitFlag.LOCKED


def test_missing_things_are_passed_over() -> None:
    g = _world()
    _room(g).resets = [LoadMob(mob_vnum(99)), LoadObject(obj_vnum(99)), AttachTrigger(trig_vnum(99)),
                       SetVariable("a", "b"), LoadMob(mob_vnum(1))]  # fmt: skip
    _zone(g, 1).reset()
    assert _here(_room(g)) == {"mobs": [1]}


# ---- the world changing ----


def test_a_room_takes_its_resets_to_its_new_zone() -> None:
    g = _world()
    room = _room(g)
    room.resets = [LoadMob(mob_vnum(1))]
    g.save_list.clear()
    edited = room.copy()
    edited.zone = _zone(g, 2)
    g.put_room(edited)
    assert g.is_unsaved(zone_vnum(1), SaveKind.ZON) and g.is_unsaved(zone_vnum(2), SaveKind.ZON)
    _zone(g, 1).reset()
    assert _here(room) == {}
    _zone(g, 2).reset()
    assert _here(room) == {"mobs": [1]}


def test_the_room_editor_does_not_undo_changed_resets() -> None:
    g = _world()
    room = _room(g)
    edited = room.copy()
    room.resets = [LoadMob(mob_vnum(1))]  # zedit, meanwhile
    g.put_room(edited)
    assert room.resets == [LoadMob(mob_vnum(1))]


def test_a_deleted_prototype_is_dropped_from_every_reset() -> None:
    g = _world()
    _room(g).resets = [LoadMob(mob_vnum(1), then=[GiveObject(obj_vnum(10)), GiveObject(obj_vnum(11))]),
                       LoadObject(obj_vnum(12), then=[PutObject(obj_vnum(10))])]  # fmt: skip
    _room(g, 101).resets = [LoadMob(mob_vnum(2))]
    g.delete_object_prototype(obj_vnum(10))
    assert [r for room in (_room(g), _room(g, 101)) for r, _ in each_reset(room.resets)] == [
        LoadMob(mob_vnum(1), then=[GiveObject(obj_vnum(11))]), GiveObject(obj_vnum(11)), LoadObject(obj_vnum(12)),
        LoadMob(mob_vnum(2)),
    ]  # fmt: skip
    g.delete_mob_prototype(mob_vnum(1))
    assert _room(g).resets == [LoadObject(obj_vnum(12))]


def test_zedit_refuses_resets_its_commands_would_change() -> None:
    """A mob given something after another mob that follows it: as commands, the second would get it."""
    g = _world()
    room = nn(g.room(ROOM))
    editor = ZoneEditor(cast("GameSession", SimpleNamespace(world=g)))
    editor.zone, editor.room = _zone(g, 1), ROOM
    second = LoadMob(mob_vnum(2))
    room.resets = [LoadMob(mob_vnum(1), then=[GiveObject(obj_vnum(10)), second])]
    assert editor.setup()
    room.resets = [LoadMob(mob_vnum(1), then=[second, GiveObject(obj_vnum(10))])]
    assert not editor.setup()


def test_zedit_saves_both_zones_when_the_room_has_moved() -> None:
    g = _world()
    room = nn(g.room(ROOM))
    editor = ZoneEditor(cast("GameSession", SimpleNamespace(world=g)))
    editor.zone, editor.room = _zone(g, 1), ROOM
    assert editor.setup()
    room.move_to_zone(_zone(g, 2))
    editor.commands = [ResetCommand(command="M", arg1=1, arg2=1, arg3=100)]
    editor.edit.name = "Renamed"
    editor.settings_changed = True
    g.save_list.clear()
    editor.save()
    assert _zone(g, 1).name == "Renamed"
    assert room.resets == [LoadMob(mob_vnum(1))]
    assert g.is_unsaved(zone_vnum(1), SaveKind.ZON) and g.is_unsaved(zone_vnum(2), SaveKind.ZON)

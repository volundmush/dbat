"""dbat.structs, the records its structs moved to, and dbat.registry: every struct builds with the C++'s defaults,
no two share a mutable default, and the containers keep the C++'s orders."""

from __future__ import annotations

import dataclasses
from collections import deque
from typing import Any

import pytest

import dbat.entities as entities
import dbat.structs as structs
from dbat.consts import ExitFlag
from dbat.dg.scripts import ScriptData, ScriptMemory
from dbat.dg.triggers import Trigger, TriggerPrototype, TriggerTemplate
from dbat.entities.affect import Affect
from dbat.entities.character import AbilityScores, MobSpecials, PlayerSpecials, PlayerTimes
from dbat.entities.character.skills import SkillLevel
from dbat.entities.game_world import game_world_create
from dbat.entities.object import ObjectAffect, SpellbookSpell
from dbat.entities.room import Exit
from dbat.entities.shop import ShopBuyType
from dbat.harness.telnet_link import OutputBuffer, TelnetLink
from dbat.legacy.reset_commands import ResetCommand
from dbat.net.accounts import Account
from dbat.net.session import ChargenDraft, CommandQueue, GameSession, History, QueuedLine
from dbat.registry import IdList, IdTable, VnumTable
from dbat.storage.save_rooms import HouseRecords
from dbat.systems.aliases import Alias
from dbat.systems.transformations import TransformBonus
from dbat.vnum import obj_vnum, room_vnum

ALL = (
    [c for n in structs.__all__ if isinstance(c := getattr(structs, n), type)]
    + [getattr(entities, n) for n in entities.__all__]
    + [Exit, ResetCommand, ObjectAffect, SpellbookSpell, Affect, ShopBuyType, ScriptData, ScriptMemory, SkillLevel]
    + [
        PlayerSpecials,
        PlayerTimes,
        AbilityScores,
        MobSpecials,
        Alias,
        TransformBonus,
        Account,
        ChargenDraft,
        HouseRecords,
    ]
    + [TriggerTemplate, TriggerPrototype, Trigger]
    + [GameSession, CommandQueue, QueuedLine, History, OutputBuffer, TelnetLink]
)


def mutable(x: object) -> bool:
    """Whether x can be changed in place (a vnum or a Char, frozen dataclasses, can't: sharing one is fine)."""
    if isinstance(x, (list, dict, deque, IdList, IdTable, VnumTable)):
        return True
    return dataclasses.is_dataclass(x) and not isinstance(x, type) and not type(x).__dataclass_params__.frozen  # pyright: ignore[reportAttributeAccessIssue, reportUnknownMemberType]


@pytest.mark.parametrize("cls", ALL, ids=lambda c: c.__name__)
def test_builds_with_nothing_shared(cls: type) -> None:
    world = game_world_create()
    takes_world = cls.__name__ in entities.__all__
    make: Any = cls
    if cls is GameSession:
        a, b = make(world, TelnetLink()), make(world, TelnetLink())
    else:
        a, b = (make(world), make(world)) if takes_world else (make(), make())
    for f in (f for f in dataclasses.fields(a) if f.name != "world"):  # one world, shared on purpose
        if f.name in ("accounts", "world_store"):  # (unset until what makes the world sets them)
            continue
        x: object = getattr(a, f.name)
        if mutable(x):
            assert x is not getattr(b, f.name), f"{cls.__name__}.{f.name} is shared"
        if isinstance(x, list):
            elements: list[object] = x  # pyright: ignore[reportUnknownVariableType]
            inner = [e for e in elements if mutable(e)]
            assert len({id(e) for e in inner}) == len(inner), f"{cls.__name__}.{f.name}'s elements are shared"


def test_defaults_are_the_cplusplus() -> None:
    exit_ = Exit()
    assert exit_.key == obj_vnum(0) and not exit_.to_room and not exit_.failroom
    assert type(exit_.exit_info) is ExitFlag and not exit_.exit_info
    obj = entities.Object(game_world_create())
    assert obj.value == [0] * 16 and obj.affected == []
    assert Account().password == ""


def test_game_world_create() -> None:
    g = game_world_create()
    assert g.top_of_socialt == -1 and g.exp_multiplier == 1.0 and not g.SHADOW_DRAGON1
    assert g.rooms.empty() and g.characters.empty()
    assert g.ban_list == [] and g.bboards == [] and g.assemblies == []


def test_vnum_table_order() -> None:
    world = game_world_create()
    t = VnumTable[room_vnum, entities.Room](lambda: entities.Room(world))
    for n in (3001, 5, 900):
        t.emplace(room_vnum(n)).number = room_vnum(n)
    assert [r.number for r in t.all()] == [room_vnum(5), room_vnum(900), room_vnum(3001)]
    assert t.place(room_vnum(900)) == 1 and t.place(room_vnum(1)) == -1
    assert t.before(room_vnum(900)) is t.find(room_vnum(5)) and t.after(room_vnum(3001)) is None
    assert t.vnums_in(room_vnum(6), room_vnum(3001)) == [room_vnum(900), room_vnum(3001)]
    seen: list[room_vnum] = []
    for r in t.all():  # erasing one before its turn passes over it, as the C++'s snapshot does
        seen.append(r.number)
        if r.number == room_vnum(5):
            t.take(room_vnum(900))
    assert seen == [room_vnum(5), room_vnum(3001)]


def test_id_table_and_list_newest_first() -> None:
    t = IdTable[str]()
    assert t.add(1, "a") and t.add(2, "b") and not t.add(2, "c") and not t.add(0, "z")
    assert t.ids() == [2, 1] and t.newest() == "b"
    assert t.remove(2, "b") and not t.remove(1, "x")
    members = IdList()
    for i in (1, 2, 3):
        members.add(i)
    assert members.ids() == [3, 2, 1] and members.after(2) == 1 and members.newest() == 3
    members.place_after(1, 3)
    assert members.ids() == [3, 1, 2]

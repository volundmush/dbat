"""ObjectPrototype and MobPrototype (PORT_HISTORY.md §8.8): a prototype holds only the template part, spawn() makes an
entity of the template's fields and a fresh one's others, and the copies between them go by kind."""

from __future__ import annotations

import dataclasses

from dbat.entities import Character, MobPrototype, MobTemplate, Object, ObjectPrototype, ObjectTemplate
from dbat.entities.game_world import game_world_create
from dbat.entities.location import NOWHERE
from dbat.races import Race
from dbat.vnum import mob_vnum, obj_vnum


def _names(cls: type) -> set[str]:
    return {f.name for f in dataclasses.fields(cls)}


def test_the_split() -> None:
    # a prototype has the template and its index part, nothing a live entity has of its own
    assert _names(ObjectPrototype) - _names(ObjectTemplate) == {"number", "func"}
    assert _names(MobPrototype) - _names(MobTemplate) == {"number", "func"}
    assert _names(ObjectTemplate) < _names(Object) and _names(MobTemplate) < _names(Character)
    assert "in_room" not in _names(ObjectPrototype) and "carried_by" not in _names(ObjectPrototype)
    assert "in_room" not in _names(MobPrototype) and "player_specials" not in _names(MobPrototype)


def test_object_spawn() -> None:
    g = game_world_create()
    proto = g.object_prototypes.emplace(obj_vnum(70))
    proto.item_number = obj_vnum(70)
    proto.name, proto.short_description, proto.weight = "sword", "a sword", 12
    proto.value[0] = 5
    obj = proto.spawn()
    assert isinstance(obj, Object) and obj.world is g and g.objects.find(obj.id) is obj
    assert (obj.name, obj.short_description, obj.weight, obj.value[0]) == ("sword", "a sword", 12, 5)
    assert obj.value is not proto.value  # its own copy
    assert (
        obj.location.vnum is None and obj.worn_on is None and obj.carried_by is None
    )  # nowhere, as clear_object() leaves it
    assert proto.number == 1 and proto.vnum == obj_vnum(70)


def test_mob_spawn() -> None:
    g = game_world_create()
    proto = g.mob_prototypes.emplace(mob_vnum(310))
    proto.nr = mob_vnum(310)
    proto.short_descr, proto.race, proto.gold, proto.max_hit = "a critter", Race.NAMEK, 40, 500
    mob = proto.spawn()
    assert isinstance(mob, Character) and mob.world is g and g.characters.find(mob.id) is mob
    assert (mob.short_descr, mob.race, mob.gold, mob.max_hit) == ("a critter", Race.NAMEK, 40, 500)
    assert mob.player_specials is None and mob.location.vnum is None and mob.pfilepos == -1
    assert proto.number == 1 and proto.vnum == mob_vnum(310)


def test_copies_go_by_kind() -> None:
    g = game_world_create()
    proto = g.object_prototypes.emplace(obj_vnum(70))
    proto.item_number, proto.name = obj_vnum(70), "sword"
    work = Object(g)
    work.location = NOWHERE
    work.foob = 9  # a live field the editor's copy happens to have
    work.from_prototype(proto)  # from a prototype: a fresh object's own fields
    assert work.name == "sword" and work.foob == 0 and work.worn_on is None
    work.name = "blade"
    proto.copy_template(work)  # into a prototype: the template part
    assert proto.name == "blade"

    mproto = g.mob_prototypes.emplace(mob_vnum(310))
    mproto.nr, mproto.short_descr, mproto.name = mob_vnum(310), "a critter", "critter"
    mproto.long_descr, mproto.description = "A critter is here.", "It's small."
    mwork = Character(g)
    mproto.check_strings()
    mwork.from_prototype(mproto)
    assert mwork.short_descr == "a critter" and mwork.location.vnum is None

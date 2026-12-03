"""Objects' affects and spells, lists of what's there, and guilds' sets of what they teach."""

from __future__ import annotations

import copy

from dbat.consts import AffFlag, Apply
from dbat.entities import Character, Guild, Object
from dbat.skills import Skill
from dbat.structs import GameWorld
from dbat.systems.shop import _same_obj  # pyright: ignore[reportPrivateUsage]


def test_places_are_kept_and_blanks_at_the_end_go() -> None:
    obj = Object(GameWorld())
    obj.set_affect(2, Apply.STRENGTH, 3)
    assert [a.location for a in obj.affected] == [Apply.NONE, Apply.NONE, Apply.STRENGTH]
    obj.set_affect(0, Apply.SKILL, 1, Skill.PUNCH.id)
    obj.set_affect(0, Apply.SKILL, 2)
    assert obj.affect_at(0).specific == Skill.PUNCH.id
    obj.set_affect(2, Apply.NONE, 0)
    assert len(obj.affected) == 1 and obj.affect_at(5).is_blank() and len(obj.affected) == 1
    obj.set_affect(0, Apply.NONE, 0)
    assert len(obj.affected) == 1  # its specific is still there
    obj.set_affect(0, Apply.NONE, 0, 0)
    assert obj.affected == []


def test_spells() -> None:
    obj = Object(GameWorld())
    obj.set_spell(1, 5, 2)
    assert (obj.spell_at(0).spellname, obj.spell_at(1).spellname, len(obj.spellbook)) == (0, 5, 2)
    obj.set_spell(1, 0, 0)
    assert obj.spellbook == []


def test_bits_are_set_without_affects() -> None:
    g = GameWorld()
    ch, obj = Character(g), Object(g)
    obj.bitvector = AffFlag.INVISIBLE
    ch.modify_object_affects(obj, True)
    assert AffFlag.INVISIBLE in ch.affected_by
    ch.modify_object_affects(obj, False)
    assert AffFlag.INVISIBLE not in ch.affected_by


def test_shops_compare_by_place() -> None:
    g = GameWorld()
    a, b = Object(g), Object(g)
    assert _same_obj(a, b)
    a.set_affect(1, Apply.STRENGTH, 1)
    assert not _same_obj(a, b) and not _same_obj(b, a)
    b.set_affect(1, Apply.STRENGTH, 1)
    assert _same_obj(a, b)
    b.set_affect(0, Apply.STRENGTH, 1)
    assert not _same_obj(a, b)


def test_copies_share_nothing() -> None:
    g = GameWorld()
    a, b = Object(g), Object(g)
    a.set_affect(0, Apply.STRENGTH, 1)
    a.set_spell(0, 5, 2)
    b.copy_template(a)
    b.set_affect(0, Apply.STRENGTH, 9)
    b.set_spell(0, 6, 2)
    assert a.affect_at(0).modifier == 1 and a.spell_at(0).spellname == 5


def test_guilds() -> None:
    guild = Guild(GameWorld())
    guild.set_teaches(Skill.PUNCH, True)
    guild.set_teaches_feat(3, True)
    other = copy.copy(guild.skills)
    guild.set_teaches(Skill.PUNCH, False)
    guild.set_teaches(Skill.PUNCH, False)
    assert other == {Skill.PUNCH} and not guild.teaches(Skill.PUNCH) and guild.teaches_feat(3)

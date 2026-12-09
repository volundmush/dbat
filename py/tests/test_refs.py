"""References by id (dbat.entities.refs): None for nobody, and for one that has gone."""

from __future__ import annotations

import dataclasses

from dbat.entities import Character, Object
from dbat.entities.character import PlayerSpecials
from dbat.entities.refs import Ref
from dbat.structs import GameWorld


def _char(g: GameWorld, id_: int) -> Character:
    ch = Character(g)
    ch.id = id_
    g.characters.add(id_, ch)
    return ch


def test_every_reference_has_its_field_and_starts_as_nobody() -> None:
    for cls, count in ((Character, 16), (Object, 5)):
        names = [n for n, v in vars(cls).items() if isinstance(v, Ref)]
        fields = {f.name: f.default for f in dataclasses.fields(cls)}
        assert len(names) == count
        assert all(fields[f"{n}_uid"] is None for n in names)
        assert {f.removesuffix("_uid") for f in fields if f.endswith("_uid")} == set(names)


def test_set_read_and_clear() -> None:
    g = GameWorld()
    a, b = _char(g, 5), _char(g, 6)
    assert a.fighting is None
    a.fighting = b
    assert a.fighting is b and a.fighting_uid == 6 and a.master is None
    g.characters.remove(6, b)
    assert a.fighting is None and a.fighting_uid == 6  # a gone one's id stays, as it did
    a.fighting = None
    assert a.fighting_uid is None
    obj = Object(g)
    obj.id = 9
    g.objects.add(9, obj)
    a.sits = obj
    obj.sitting = a
    assert a.sits is obj and obj.sitting is a


def test_one_with_no_id_is_nobody() -> None:
    g = GameWorld()
    a = _char(g, 5)
    a.fighting = Character(g)
    assert a.fighting_uid is None


def test_carrying() -> None:
    g = GameWorld()
    a, b = _char(g, 5), _char(g, 6)
    a.player_specials = PlayerSpecials()
    assert a.carried_character() is None
    a.set_carried_character(b)
    assert a.carried_character() is b
    a.set_carried_character(None)
    assert a.player_specials.carrying_uid is None

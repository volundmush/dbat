"""Houses and the objects in the game in the admin panel (net/admin_content.py). A change made there and the same change
made in hsedit or iedit give the same house file and the same game, and both are in the history; who may; what hsedit
refuses is refused; houses made, deleted and undone; an object in the game neither made nor deleted, nor its prototype
or triggers changed; each waits for its editor; and the routes."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any, cast

import httpx
import pytest
from admin_serving import AdminSite, admin_site_fixture, bearer_for

from dbat.consts import AdminLevel, ExtraFlag, RoomFlag
from dbat.entities import Character, Object
from dbat.entities.flags import has_flag
from dbat.harness import th
from dbat.net import admin_kinds, admin_writes
from dbat.net.account_service import Refused
from dbat.net.accounts import Account
from dbat.net.admin_kinds import kinds
from dbat.olc.oedit import ObjectEditor
from dbat.storage import etc_json
from dbat.storage.content_json import LiveObjectDocument, live_object_document
from dbat.storage.game_json import HouseDocument, house_document
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.vnum import room_vnum

_FIXTURES = (admin_site_fixture,)

BOSS = Account("Boss", superuser_level=AdminLevel.IMPLEMENTOR)
BUILDER = Account("Probe", slots=["Builder", "Empty", "Empty"], superuser_level=AdminLevel.BUILDER)

HOUSES = kinds()["house"]
LIVE = kinds()["live_object"]


@pytest.fixture
def world() -> Iterator[GameWorld]:
    g = th.th_boot_at(1_800_000_000)
    yield g
    th.th_shutdown(g)


def _refused(code: str, work: Any, *args: Any) -> str:
    with pytest.raises(Refused) as e:
        work(*args)
    assert e.value.code == code, e.value.text
    return e.value.text


def _mason(g: GameWorld, where: int = 300) -> Character:
    ch = th.th_player(g, "Mason", AdminLevel.IMPLEMENTOR)
    ch.leave()
    ch.put_at(g.at(where))
    th.th_take_output(ch)
    return ch


def _type(ch: Character, *lines: str) -> str:
    th.th_take_output(ch)
    for line in lines:
        th.th_type(ch, line)
    return th.th_output(ch)


def _house(g: GameWorld, owner: int, **changes: object) -> HouseDocument:
    return HouseDocument.model_validate(
        {"room": 300, "owner": owner, "direction": "north", "type": "clan", "built_on": 1_800_000_000} | changes
    )


def _house_control(g: GameWorld) -> str:
    """The house control file, as the database has it."""
    return etc_json.house_control_text(cast("etc_json.HouseControlDocument", g.world_store.all("house_control")[0]))


def _thing(g: GameWorld) -> Object:
    return next(o for o in g.each_object() if o.short_description == "thing number 35")


def test_a_house_saves_as_hsedit_does() -> None:
    g = th.th_boot_at(1_800_000_000)
    ch = _mason(g)
    _type(ch, "hsedit 300", "1", "2", str(ch.idnum), "3", "1", "4", "2", "q", "y")
    by_editor = (_house_control(g), house_document(nn(g.house(room_vnum(300)))))
    assert [(c.kind, c.key) for c in g.changes.history()] == [("house", "house:300")]
    owner = ch.idnum
    th.th_shutdown(g)

    g = th.th_boot_at(1_800_000_000)
    _mason(g)
    made = nn(admin_kinds.create(g, BOSS, HOUSES, _house(g, owner)))
    assert (made.kind, made.key, made.action) == ("house", "house:300", "create")
    assert (_house_control(g), house_document(nn(g.house(room_vnum(300))))) == by_editor
    assert has_flag(nn(g.room(room_vnum(300))), RoomFlag.HOUSE)
    th.th_shutdown(g)


def test_houses(world: GameWorld) -> None:
    g = world
    owner = _mason(g).idnum
    assert "no exit up" in _refused(
        "bad_document", admin_kinds.create, g, BOSS, HOUSES, _house(g, owner, direction="up")
    )
    assert "no player 999" in _refused("bad_document", admin_kinds.create, g, BOSS, HOUSES, _house(g, 999))
    _refused("bad_document", admin_kinds.create, g, BOSS, HOUSES, _house(g, owner, guests=[owner]))
    _refused("bad_document", admin_kinds.create, g, BOSS, HOUSES, _house(g, owner, room=99999))
    _refused("not_allowed", admin_kinds.create, g, BUILDER, HOUSES, _house(g, owner))
    admin_kinds.create(g, BOSS, HOUSES, _house(g, owner, built_on=0))
    assert nn(g.house(room_vnum(300))).built_on == g.now()  # (a new one's, as hsedit's)
    _refused("exists", admin_kinds.create, g, BOSS, HOUSES, _house(g, owner))
    changed = nn(admin_kinds.put(g, BOSS, HOUSES, 300, _house(g, owner, type="unowned", flags=["free"]), "*"))
    assert nn(g.house(room_vnum(300))).mode.name == "UNOWNED"
    admin_writes.undo(g, BOSS, changed.id)
    assert nn(g.house(room_vnum(300))).mode.name == "CLAN"
    gone = nn(admin_kinds.delete(g, BOSS, HOUSES, 300, "*"))
    assert g.house(room_vnum(300)) is None and not has_flag(nn(g.room(room_vnum(300))), RoomFlag.HOUSE)
    admin_writes.undo(g, BOSS, gone.id)
    assert g.house(room_vnum(300)) is not None

    ch = _mason(g)
    _type(ch, "hsedit 300")
    _refused("being_edited", admin_kinds.put, g, BOSS, HOUSES, 300, _house(g, owner), "*")
    _type(ch, "q")


def test_an_object_saves_as_iedit_does() -> None:
    g = th.th_boot_at(1_800_000_000)
    ch = _mason(g, 311)
    _type(ch, "iedit 1.thing")
    assert isinstance(ch.desc.olc if ch.desc else None, ObjectEditor)
    _type(ch, "8", "7", "q", "y")
    by_editor = live_object_document(_thing(g))
    assert by_editor.weight == 7 and "unique_save" in by_editor.flags
    thing = _thing(g)
    assert [(c.kind, c.key) for c in g.changes.history()] == [("live_object", f"#I{thing.id}")]
    th.th_shutdown(g)

    g = th.th_boot_at(1_800_000_000)
    _mason(g, 311)
    thing = _thing(g)
    where, ident = thing.location, thing.id
    document = live_object_document(thing).model_copy(update={"weight": 7})
    changed = nn(admin_kinds.put(g, BOSS, LIVE, ident, document, "*"))
    assert (changed.kind, changed.key) == ("live_object", f"#I{ident}")
    assert g.objects.find(ident) is thing and thing.location == where  # (the same object, where it was)
    assert has_flag(thing, ExtraFlag.UNIQUE_SAVE) and live_object_document(thing) == by_editor
    th.th_shutdown(g)


def test_objects_in_the_game(world: GameWorld) -> None:
    g = world
    _mason(g, 311)
    thing = _thing(g)
    document = live_object_document(thing)
    assert _refused("not_allowed", admin_kinds.put, g, BUILDER, LIVE, thing.id, document, "*") == (
        "Objects in the game are edited by Implementors and above.")  # fmt: skip
    _refused("bad_document", admin_kinds.put, g, BOSS, LIVE, thing.id, document.model_copy(update={"number": 301}), "*")
    _refused(
        "bad_document", admin_kinds.put, g, BOSS, LIVE, thing.id, document.model_copy(update={"triggers": [1]}), "*"
    )
    _refused("cannot_delete", admin_kinds.delete, g, BOSS, LIVE, thing.id, "*")
    _refused("bad_document", admin_kinds.create, g, BOSS, LIVE, document)
    _refused("no_such_thing", admin_kinds.put, g, BOSS, LIVE, 1, document, "*")
    changed = nn(
        admin_kinds.put(g, BOSS, LIVE, thing.id, document.model_copy(update={"short_description": "a rod"}), "*")
    )
    assert thing.short_description == "a rod"
    admin_writes.undo(g, BOSS, changed.id)
    assert thing.short_description == "thing number 35"
    assert str(thing.location) in [row.model_dump()["where"] for row in LIVE.listing(g, BOSS, "thing35", None, 10)]


def test_the_routes(admin_site: AdminSite) -> None:
    def client(c: httpx.Client) -> None:
        boss = bearer_for(c, "Boss")
        assert c.get("/admin/houses", headers=boss).json() == []
        props = c.get("/admin/houses/schema", headers=boss).json()["properties"]
        assert "north" in props["direction"]["anyOf"][0]["enum"] and props["room"]["readOnly"]
        found = c.get("/admin/live_objects", headers=boss, params={"q": "thing35"}).json()
        assert found[0]["prototype"] == 345
        r = c.get(f"/admin/live_objects/{found[0]['number']}", headers=boss)
        assert r.status_code == 200 and LiveObjectDocument.model_validate(r.json()).number == 345
        props = c.get("/admin/live_objects/schema", headers=boss).json()["properties"]
        assert props["number"]["readOnly"] and props["triggers"]["readOnly"]

    admin_site.run(client)

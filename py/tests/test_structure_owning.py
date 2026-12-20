"""Owning Structures and Vehicles (systems/structures.py, commands/other/property.py): the hatch locked and unlocked by
its owner and those they authorize, with no key, from either side; property and authorize; the staff's structure and
vehicle commands, and stat on one; and the admin panel's structures and vehicles, changed, made, destroyed, recorded
and undone."""

from __future__ import annotations

import json
import os
import re
from collections.abc import Iterator

import httpx
import pytest
from admin_serving import AdminSite, admin_site_fixture, bearer_for
from jsonschema import Draft7Validator

from dbat.consts import AdminLevel
from dbat.entities import Character
from dbat.entities.areas import Coordinates
from dbat.entities.location import GridKind
from dbat.entities.structures import Hatch, Structure
from dbat.harness import th
from dbat.net import admin_schema, admin_writes
from dbat.net.account_service import Refused
from dbat.net.accounts import Account
from dbat.storage import world_json
from dbat.storage.history import document_of
from dbat.storage.structure_json import StructureDocument, panel_document
from dbat.storage.structures import make_structure
from dbat.storage.world import save_prototype
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.vnum import obj_vnum

_FIXTURES = (admin_site_fixture,)

C = Coordinates
GOD = Account("God", superuser_level=AdminLevel.GREATER_GOD)
LESSER = Account("Lesser", superuser_level=AdminLevel.GOD)
S, V = GridKind.STRUCTURE, GridKind.VEHICLE
HOUSE = {
    "format": 1,
    "number": 1,
    "name": "Capsule house, small",
    "keywords": "house capsule",
    "short_description": "a small capsule house",
    "shapes": [{"reach": {"east": 1}, "sector": "inside", "name": "A hall"}],
}
SHIP = {"format": 1, "number": 1, "name": "Ship", "keywords": "ship", "short_description": "a little ship",
        "shapes": [{"sector": "inside", "name": "A cockpit"}], "controls": [0, 0, 0], "fuel": 50}  # fmt: skip
NOT_YOURS = "Only its owner, and those they authorize, may lock or unlock it."


@pytest.fixture
def world() -> Iterator[GameWorld]:
    g = th.th_boot_at(1_800_000_000)
    save_prototype(g, world_json.prototype_loads(g, S, "1.json", json.dumps(HOUSE)))
    save_prototype(g, world_json.prototype_loads(g, V, "1.json", json.dumps(SHIP)))
    yield g
    th.th_shutdown(g)


def _player(g: GameWorld, name: str, level: AdminLevel = AdminLevel.MORTAL) -> Character:
    ch = th.th_player(g, name, level)
    ch.leave()
    ch.put_at(g.at(300))
    return ch


def _typed(ch: Character, line: str) -> str:
    th.th_take_output(ch)
    th.th_type(ch, line)
    return re.sub(r"@.", "", th.th_output(ch))


def _house(g: GameWorld, owner: Character | None = None) -> Structure:
    made = make_structure(g, S, 1, g.at(300), None if owner is None else owner.idnum)
    assert isinstance(made, Structure)
    return made


def test_its_owner_locks_and_unlocks_it_with_no_key(world: GameWorld) -> None:
    owner, stranger = _player(world, "Owner"), _player(world, "Stranger")
    house = _house(world, owner)
    assert NOT_YOURS in _typed(stranger, "lock house") and house.hatch is Hatch.CLOSED
    assert "You lock the hatch of a small capsule house." in _typed(owner, "lock house")
    assert house.hatch is Hatch.LOCKED
    assert "It seems to be locked." in _typed(stranger, "open house")
    assert NOT_YOURS in _typed(stranger, "unlock house")
    assert "Its hatch is closed." in _typed(stranger, "enter house")
    _typed(owner, "unlock house")
    _typed(owner, "open house")
    _typed(owner, "enter house")
    _typed(owner, "close hatch")
    assert "You lock the hatch" in _typed(owner, "lock hatch")  # from inside, no key
    assert house.hatch is Hatch.LOCKED
    th.th_state_files(world)  # (its file, as the database has it)
    with open("structures/1.json", encoding="utf-8") as f:
        assert json.loads(f.read())["hatch"] == "locked"
    assert "Owner comes out" not in _typed(owner, "leave") and owner.location == world.at(300)  # (locked or not)
    assert "can't be picked" in _typed(stranger, "pick house")


def test_authorize_and_property(world: GameWorld) -> None:
    owner, friend = _player(world, "Owner"), _player(world, "Friend")
    house = _house(world, owner)
    assert "You own nothing" in _typed(friend, "property")
    assert "#S1  a small capsule house (yours), in " in _typed(owner, "property")
    assert "You must be inside something you own." in _typed(owner, "authorize friend")
    house.hatch = Hatch.OPEN
    _typed(owner, "enter house")
    assert "Friend may lock and unlock it now." in _typed(owner, "authorize friend")
    assert house.authorized == {friend.idnum}
    th.th_state_files(world)  # (its file, as the database has it)
    with open("structures/1.json", encoding="utf-8") as f:
        assert json.loads(f.read())["authorized"] == [friend.idnum]
    assert "Those you authorize: Friend." in _typed(owner, "authorize")
    assert "There is no player by that name." in _typed(owner, "authorize nobodyatall")
    assert "(Owner's)" in _typed(friend, "property")
    _typed(friend, "close house")
    assert "You lock" in _typed(friend, "lock house")
    _typed(owner, "authorize friend")
    assert house.authorized == set() and NOT_YOURS in _typed(friend, "unlock house")


def test_staff_make_move_special_owner_and_list(world: GameWorld) -> None:
    imm, owner = _player(world, "Keeper", AdminLevel.IMPLEMENTOR), _player(world, "Owner")
    assert "Structure #S1 made: a small capsule house, owned by Owner." in _typed(imm, "structure make 1 owner")
    house = world.structures[1]
    assert house.owner == owner.idnum and house.standing == world.at(300)
    assert "Vehicle #V1 made" in _typed(imm, "vehicle make 1") and world.vehicles[1].fuel == 50
    assert "There is no structure prototype 9." in _typed(imm, "structure make 9")
    assert "There is no vehicle #S1" in _typed(imm, "vehicle move #S1 301")

    assert "moved to" in _typed(imm, "structure move #S1 301") and house.standing == world.at(301)
    assert "It can't stand inside itself." in _typed(imm, "structure move #S1 #S1:0:0:0")
    assert "moved to" in _typed(imm, "vehicle move #V1 #S1:1:0:0")  # (a vehicle parked in the house)
    assert world.vehicles[1].zone is house.zone
    assert "It can't stand inside itself." in _typed(imm, "structure move #S1 #V1:0:0:0")

    assert "a layout of its own now" in _typed(imm, "structure special #S1")
    assert house.special is not None and house.layout is house.special
    assert "already" in _typed(imm, "structure special #S1")
    assert "owned by nobody" in _typed(imm, "structure owner #S1 nobody") and house.owner is None
    listed = _typed(imm, "structure list")
    assert "#S1  a small capsule house (prototype 1), owned by nobody, in " in listed

    stat = _typed(imm, "stat #S1")
    assert "Structure #S1: a small capsule house" in stat and "special layout" in stat and "Hatch: closed" in stat
    assert "Fuel: 50 of 50" in _typed(imm, "stat #v1")


def test_staff_destroy_one(world: GameWorld) -> None:
    imm, visitor = _player(world, "Keeper", AdminLevel.IMPLEMENTOR), _player(world, "Visitor")
    house = _house(world)
    inner = make_structure(world, V, 1, world.grid_tile(house.ref, C(1, 0, 0)))
    assert isinstance(inner, Structure)
    visitor.leave()
    visitor.put_at(world.grid_tile(house.ref, C(0, 0, 0)))
    thing = nn(world.read_object(obj_vnum(317)))
    thing.put_at(world.grid_tile(house.ref, C(1, 0, 0)))
    asked = _typed(imm, "structure destroy #S1")
    assert "holds 1 people, who will come out, and 1 things" in asked and 1 in world.structures
    assert "Structure #S1 destroyed." in _typed(imm, "structure destroy #S1 confirm")
    assert 1 not in world.structures and not _written(world, "structures/1.json")
    assert visitor.location == world.at(300) and "The walls around you vanish!" in th.th_output(visitor)
    assert inner.standing == world.at(300)  # what stood inside, moved out
    assert thing.location != world.grid_tile(house.ref, C(1, 0, 0))
    again = make_structure(world, S, 1, world.at(300))
    assert isinstance(again, Structure) and again.number == 2  # (a number is never used again)


def test_mortals_have_no_staff_commands(world: GameWorld) -> None:
    ch = _player(world, "Plain")
    _typed(ch, "structure make 1")
    _typed(ch, "vehicle make 1")
    assert not world.structures and not world.vehicles


# ---- the admin panel ----


def _refused(code: str, work: object, *args: object) -> str:
    assert callable(work)
    with pytest.raises(Refused) as e:
        work(*args)
    assert e.value.code == code, e.value.text
    return e.value.text


def _tag(g: GameWorld, n: int) -> str:
    return admin_writes.etag(nn(document_of(g, "structure", n)))


def test_the_panel_changes_one(world: GameWorld) -> None:
    g = world
    owner, friend = _player(g, "Owner"), _player(g, "Friend")
    house = _house(g, owner)
    friend.leave()
    friend.put_at(nn(house.tile(C(1, 0, 0))).location)  # (on a tile its new prototype won't have)
    document = panel_document(house)
    assert (document.owner, document.authorized, document.standing, document.hatch) == ("owner", [], 300, "closed")
    smaller = HOUSE | {"number": 2, "shapes": [{"sector": "inside", "name": "A hall"}]}
    save_prototype(g, world_json.prototype_loads(g, S, "2.json", json.dumps(smaller)))
    changed = document.model_copy(
        update={"owner": "friend", "authorized": ["Owner"], "standing": 301, "prototype": 2, "hatch": "locked"}
    )
    admin_writes.put_instance(g, GOD, S, 1, changed, _tag(g, 1))
    assert (house.owner, house.authorized, house.prototype) == (friend.idnum, {owner.idnum}, 2)
    assert house.standing == g.at(301) and house.hatch is Hatch.LOCKED
    assert friend.location == nn(house.entrance()).location  # (moved off the tile that's gone)
    th.th_state_files(world)  # (its file, as the database has it)
    with open("structures/1.json", encoding="utf-8") as f:
        saved = json.loads(f.read())
    assert (saved["owner"], saved["standing"], saved["prototype"]) == (friend.idnum, 301, 2)
    change = g.changes.history("structure", "#S1")[0]
    assert (change.kind, change.action, change.account) == ("structure", "change", "God")
    admin_writes.undo(g, GOD, change.id)
    assert (house.owner, house.prototype, house.standing) == (owner.idnum, 1, g.at(300))


def test_the_panel_refuses(world: GameWorld) -> None:
    g = world
    house = _house(g)
    document = panel_document(house)
    _refused("not_allowed", admin_writes.put_instance, g, LESSER, S, 1, document, "*")
    _refused("no_such_structure", admin_writes.put_instance, g, GOD, S, 9, document, "*")
    _refused("no_such_structure", admin_writes.put_instance, g, GOD, V, 1, document, "*")
    _refused("changed", admin_writes.put_instance, g, GOD, S, 1, document, '"stale"')
    _refused("bad_document", admin_writes.put_instance, g, GOD, S, 1, document.model_copy(update={"number": 2}), "*")
    for update, says in (
        ({"owner": "nobody-at-all"}, "no player"),
        ({"prototype": 7}, "prototype 7"),
        ({"standing": "#S1:0:0:0"}, "inside itself"),
        ({"standing": 999999}, "no place"),
        ({"fuel": -1}, "below 0"),
    ):
        text = _refused(
            "bad_document", admin_writes.put_instance, g, GOD, S, 1, document.model_copy(update=update), "*"
        )
        assert says in text, text
    assert house.owner is None and house.standing == g.at(300)  # (nothing refused changed it)
    bad = StructureDocument(number=0, prototype=7, standing=300)
    _refused("bad_document", admin_writes.create_instance, g, GOD, S, bad)
    assert g.structures.next == 2  # (nor used a number up)


def test_the_panel_makes_and_destroys_one(world: GameWorld) -> None:
    g = world
    ch = _player(g, "Visitor")
    number, _ = admin_writes.create_instance(
        g, GOD, V, StructureDocument(number=0, prototype=1, standing=300, owner="visitor", hatch="open")
    )
    ship = g.vehicles[number]
    assert number == 1 and ship.owner == ch.idnum and ship.fuel == 50 and ship.hatch is Hatch.OPEN
    assert _written(world, "vehicles/1.json")
    _typed(ch, "enter ship")
    assert ch.location.grid == ship.ref
    tag = admin_writes.etag(nn(document_of(g, "vehicle", 1)))
    admin_writes.delete_instance(g, GOD, V, 1, tag)
    assert 1 not in g.vehicles and ch.location == g.at(300) and not _written(world, "vehicles/1.json")
    deleted = g.changes.history("vehicle", "#V1")[0]
    admin_writes.undo(g, GOD, deleted.id)  # (made again, with its number: empty)
    assert g.vehicles[1].owner == ch.idnum and g.vehicles.next == 2 and _written(world, "vehicles/1.json")
    made, _ = admin_writes.create_instance(g, GOD, V, StructureDocument(number=5, prototype=1, standing=300))
    assert made == 2


def test_the_schema_takes_the_document(world: GameWorld) -> None:
    document = panel_document(_house(world)).model_dump()
    s = admin_schema.schema(world, "structures")
    Draft7Validator.check_schema(s)
    assert list(Draft7Validator(s).iter_errors(document)) == []  # pyright: ignore[reportUnknownMemberType]
    assert s["title"] == "Structure"


def _is_refused(answer: httpx.Response, status: int, error: str) -> None:
    assert (answer.status_code, answer.json()["error"]) == (status, error), answer.text


def test_structures_through_the_panel(admin_site: AdminSite) -> None:
    g = admin_site.served.g
    world_json.prototype_loads(g, S, "1.json", json.dumps(HOUSE))
    g.structure_prototypes.next = 2

    def client(c: httpx.Client) -> None:
        boss, probe = bearer_for(c, "Boss"), bearer_for(c, "Probe")
        made = c.post("/admin/structures", headers=boss, json={"number": 0, "prototype": 1, "standing": 300})
        assert made.status_code == 201 and made.headers["location"].endswith("/api/v1/admin/structures/1"), made.text
        listed = c.get("/admin/structures", headers=probe).json()
        assert [(s["number"], s["short"], s["standing"], s["owner"], s["editable"]) for s in listed] == [
            (1, "a small capsule house", "#R300", "", False)
        ]
        assert c.get("/admin/vehicles", headers=boss).json() == []
        read = c.get("/admin/structures/1", headers=boss)
        put = c.put("/admin/structures/1", headers=boss | {"If-Match": read.headers["etag"]},
                    json=read.json() | {"hatch": "open"})  # fmt: skip
        assert put.status_code == 200 and put.json()["hatch"] == "open", put.text
        _is_refused(c.put("/admin/structures/1", headers=probe | {"If-Match": "*"}, json=read.json()),
                    403, "not_allowed")  # fmt: skip
        _is_refused(c.get("/admin/vehicles/1", headers=boss), 404, "no_such_structure")
        gone = c.delete("/admin/structures/1", headers=boss | {"If-Match": put.headers["etag"]})
        assert gone.status_code == 204
        history = c.get("/admin/history", headers=boss, params={"kind": "structure", "key": "#S1"}).json()
        assert [h["action"] for h in history] == ["delete", "change", "create"]
        assert c.get("/admin/vehicles/schema", headers=probe).status_code == 200

    admin_site.run(client)
    assert not g.structures and g.structures.next == 2


def _written(g: GameWorld, path: str) -> bool:
    """Whether its file is written out, as the database has it."""
    th.th_state_files(g)
    return os.path.exists(path)

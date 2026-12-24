"""The prototypes of Structures and Vehicles (entities/structures.py): their files, read and written as an Area's are
with what they look like from outside (and a Vehicle's controls and fuel), loaded at boot from their folders, each kind
numbered on its own; exits to a tile of the one they're in ("#S:1:0:0"); and the admin panel's structure_prototypes and
vehicle_prototypes, put, made, deleted, recorded and undone."""

from __future__ import annotations

import json
import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from admin_serving import AdminSite, admin_site_fixture, bearer_for
from jsonschema import Draft7Validator

from dbat.consts import AdminLevel, Direction, Sector
from dbat.entities.areas import Coordinates
from dbat.entities.game_world import game_world_create
from dbat.entities.location import GridKind, GridRef
from dbat.harness import th
from dbat.load_error import LoadError
from dbat.net import admin_schema, admin_writes
from dbat.net.account_service import Refused
from dbat.net.accounts import Account
from dbat.net.admin_schema import DocumentKind
from dbat.net.admin_writes import etag
from dbat.storage import world_json
from dbat.storage.history import document_of
from dbat.storage.world import load_prototype_files, prototype_folder
from dbat.storage.world_json import StructurePrototypeFile, VehiclePrototypeFile
from dbat.structs import GameWorld
from dbat.util.asserts import nn

_FIXTURES = (admin_site_fixture,)

C = Coordinates
S, V = GridKind.STRUCTURE, GridKind.VEHICLE
BOSS = Account("Boss", superuser_level=AdminLevel.IMPLEMENTOR)
GOD = Account("God", superuser_level=AdminLevel.GREATER_GOD)
LESSER = Account("Lesser", superuser_level=AdminLevel.GOD)

# A small house: a hall at (0, 0, 0), where it's entered, and a kitchen east of it whose way up is a ladder to an attic
# at (5, 5, 1), which isn't next to it
HOUSE: dict[str, Any] = {
    "format": 1,
    "number": 2,
    "name": "Capsule house, small",
    "keywords": "house capsule",
    "short_description": "a small capsule house",
    "long_description": "A small capsule house stands here.",
    "outside_description": "It is round and white.\n",
    "shapes": [{"reach": {"east": 1}, "sector": "inside", "name": "A hall"}],
    "overrides": [
        {"at": [1, 0, 0], "name": "A kitchen", "exits": {"up": {"to": "#S:5:5:1", "keyword": "ladder"}}},
        {"at": [5, 5, 1], "name": "An attic", "sector": "inside", "exits": {"down": {"to": "#S:1:0:0"}}},
    ],
}
# A ship: a cockpit at (0, 1, 0) north of its hatch, where it's entered
SHIP: dict[str, Any] = {
    "format": 1,
    "number": 2,
    "name": "Capsule Corp ship",
    "keywords": "ship",
    "shapes": [{"reach": {"north": 1}, "sector": "inside", "name": "A narrow cabin"}],
    "controls": [0, 1, 0],
    "fuel": 300,
}


def _world() -> GameWorld:
    return game_world_create()


# ---- the files ----


def test_a_structure_prototypes_file_is_read_and_written_back() -> None:
    g = _world()
    p = world_json.prototype_loads(g, S, "2.json", json.dumps(HOUSE))
    assert g.structure_prototypes[2] is p and not g.vehicle_prototypes and p.kind is S and p.key == "#SP2"
    assert (p.keywords, p.short_description, p.long_description) == HOUSE_LOOKS
    assert p.outside_description == "It is round and white.\r\n"
    assert p.has_tile(C(0, 0, 0)) and p.has_tile(C(5, 5, 1)) and not p.has_tile(C(2, 0, 0))
    ladder = nn(p.overrides[C(1, 0, 0)].exits[Direction.UP])
    assert (
        ladder.to_room.grid == GridRef(S, None)
        and ladder.to_room.at == C(5, 5, 1)
        and str(ladder.to_room) == "#S:5:5:1"
    )
    assert not ladder.to_room.exists()  # (only a Structure made from it says which)
    assert json.loads(world_json.prototype_dumps(p)) == HOUSE


HOUSE_LOOKS = ("house capsule", "a small capsule house", "A small capsule house stands here.")


def test_a_vehicle_prototypes_file_has_its_controls_and_fuel() -> None:
    g = _world()
    p = world_json.prototype_loads(g, V, "2.json", json.dumps(SHIP))
    assert g.vehicle_prototypes[2] is p and 2 not in g.structure_prototypes and p.key == "#VP2"
    assert (p.controls, p.fuel, p.look(C(0, 1, 0)).sector) == (C(0, 1, 0), 300, Sector.INSIDE)  # type: ignore[union-attr]
    assert json.loads(world_json.prototype_dumps(p)) == SHIP
    assert isinstance(world_json.prototype_document(p), VehiclePrototypeFile)


def test_each_kind_reads_only_its_own_files() -> None:
    with pytest.raises(LoadError, match="controls"):  # (a structure prototype has none)
        world_json.prototype_loads(_world(), S, "2.json", json.dumps(SHIP))
    world_json.prototype_loads(_world(), V, "2.json", json.dumps(SHIP | {"controls": None}))  # (one without)
    with pytest.raises(LoadError, match="no number"):  # a vehicle's exit to "#S:..."
        world_json.prototype_loads(_world(), V, "2.json", json.dumps(HOUSE))
    g = _world()
    world_json.prototype_loads(g, S, "2.json", json.dumps(HOUSE))
    with pytest.raises(LoadError, match="defined twice"):
        world_json.prototype_loads(g, S, "2.json", json.dumps(HOUSE))


def test_only_a_grid_has_exits_to_the_one_theyre_in() -> None:
    g = _world()
    area = {"format": 1, "number": 2, "name": "A", "sector": "field",
            "overrides": [{"at": [0, 0, 0], "exits": {"up": {"to": "#S:0:0:1"}}}]}  # fmt: skip
    with pytest.raises(LoadError, match="no number: only a Grid's exits"):  # (an Area's are to "#A:x:y:z")
        world_json.area_loads(g, "2.json", json.dumps(area))
    zone = {"format": 1, "number": 3, "name": "Z", "builders": "", "lowest": 300, "highest": 399, "lifespan": 30,
            "reset_mode": 2, "rooms": [{"number": 300, "name": "R", "description": "", "sector": "inside",
                                        "exits": {"north": {"to": "#S:0:0:0"}}}]}  # fmt: skip
    with pytest.raises(LoadError, match="no number"):
        world_json.loads(g, "3.json", json.dumps(zone))
    assert g.place_named("#S") is None and g.place_named("#S:0:0:0") is not None
    assert g.find_location("#S:0:0:0") is None


# ---- their folders ----


def _folder(tmp_path: Path, kind: GridKind, files: dict[str, Any]) -> str:
    folder = tmp_path / prototype_folder(kind)
    folder.mkdir(parents=True)
    for name, content in files.items():
        (folder / name).write_text(json.dumps(content), encoding="utf-8")
    return f"{folder}/"


def test_each_kind_is_loaded_from_its_folder_with_its_next_number(tmp_path: Path) -> None:
    g = _world()
    load_prototype_files(g, S, _folder(tmp_path, S, {"2.json": HOUSE, "index.json": {"next": 7}}))
    load_prototype_files(g, V, _folder(tmp_path, V, {"2.json": SHIP, "5.json": SHIP | {"number": 5}}))
    assert list(g.structure_prototypes) == [2] and g.structure_prototypes.next == 7
    assert list(g.vehicle_prototypes) == [2, 5] and g.vehicle_prototypes.next == 6  # (no index: after the highest)
    load_prototype_files(g, S, str(tmp_path / "nowhere") + "/")  # a world without them has none


def test_a_prototypes_number_and_its_files_name_must_agree(tmp_path: Path) -> None:
    with pytest.raises(LoadError, match="its name and its number must agree"):
        load_prototype_files(_world(), S, _folder(tmp_path, S, {"3.json": HOUSE}))


# ---- in the admin panel ----


@pytest.fixture
def world() -> Iterator[GameWorld]:
    g = th.th_boot_at(1_800_000_000)
    world_json.prototype_loads(g, S, "2.json", json.dumps(HOUSE))
    world_json.prototype_loads(g, V, "2.json", json.dumps(SHIP))
    g.structure_prototypes.next = g.vehicle_prototypes.next = 3
    yield g
    th.th_shutdown(g)


def _house(g: GameWorld) -> StructurePrototypeFile:
    return world_json.prototype_document(g.structure_prototypes[2])


def _tag(g: GameWorld, kind: GridKind, n: int) -> str:
    return etag(nn(document_of(g, "vehicle_prototype" if kind is V else "structure_prototype", n)))


def _refused(code: str, work: Any, *args: Any) -> str:
    with pytest.raises(Refused) as e:
        work(*args)
    assert e.value.code == code, e.value.text
    return e.value.text


def test_a_prototype_is_changed_made_and_deleted(world: GameWorld) -> None:
    g = world
    live = g.structure_prototypes[2]
    changed = _house(g).model_copy(update={"name": "Capsule house, small (2)"})
    admin_writes.put_prototype_document(g, GOD, S, 2, changed, _tag(g, S, 2))
    assert g.structure_prototypes[2] is live and live.name == "Capsule house, small (2)"  # (what's made from it sees)
    th.th_world_files(g)
    with open("world/structure_prototypes/2.json", encoding="utf-8") as f:
        assert json.loads(f.read())["name"] == "Capsule house, small (2)"

    number, _ = admin_writes.create_prototype_document(g, GOD, V, VehiclePrototypeFile.model_validate(SHIP))
    assert number == 3 and g.vehicle_prototypes[3].fuel == 300 and g.vehicle_prototypes.next == 4
    th.th_world_files(g)
    with open("world/vehicle_prototypes/index.json", encoding="utf-8") as f:
        assert json.loads(f.read()) == {"next": 4}
    admin_writes.delete_prototype_document(g, GOD, V, 3, _tag(g, V, 3))
    th.th_world_files(g)
    assert 3 not in g.vehicle_prototypes and not os.path.exists("world/vehicle_prototypes/3.json")
    made, _ = admin_writes.create_prototype_document(g, GOD, V, VehiclePrototypeFile.model_validate(SHIP))
    assert made == 4  # (a number is never used again)


def test_whats_refused(world: GameWorld) -> None:
    g = world
    house = _house(g)
    assert "Admin or above" in _refused("not_allowed", admin_writes.put_prototype_document, g, LESSER, S, 2, house, "*")
    _refused("not_allowed", admin_writes.create_prototype_document, g, LESSER, S, house)
    _refused("no_such_prototype", admin_writes.put_prototype_document, g, GOD, V, 9, house, "*")
    _refused("bad_document", admin_writes.put_prototype_document, g, GOD, S, 2, house.model_copy(update={"number": 5}),
             "*")  # fmt: skip
    _refused("changed", admin_writes.put_prototype_document, g, GOD, S, 2, house, '"stale"')
    _refused("if_match_needed", admin_writes.put_prototype_document, g, GOD, S, 2, house, None)
    lost = house.model_copy(update={"destination": (3, 3, 3)})
    assert "where it is entered" in _refused(
        "bad_document", admin_writes.put_prototype_document, g, GOD, S, 2, lost, "*"
    )
    no_capsule = house.model_copy(update={"capsule": 99999})
    assert "no object 99999" in _refused(
        "bad_document", admin_writes.put_prototype_document, g, GOD, S, 2, no_capsule, "*"
    )
    ship = VehiclePrototypeFile.model_validate(SHIP | {"controls": [0, 9, 0]})
    assert "Controls" in _refused("bad_document", admin_writes.create_prototype_document, g, GOD, V, ship)
    _refused("bad_document", admin_writes.create_prototype_document, g, GOD, V, house)  # a structure's document
    assert g.vehicle_prototypes.next == 3  # (nothing refused used a number up)


def test_a_prototypes_changes_are_recorded_and_undone(world: GameWorld) -> None:
    g = world
    admin_writes.put_prototype_document(g, BOSS, S, 2, _house(g).model_copy(update={"keywords": "hut"}), "*")
    change = g.changes.history("prototype", "#SP2")[0]
    assert (change.kind, change.key, change.action, change.account) == ("prototype", "#SP2", "change", "Boss")
    _refused("not_allowed", admin_writes.undo, g, LESSER, change.id)
    nn(admin_writes.undo(g, BOSS, change.id))
    assert g.structure_prototypes[2].keywords == "house capsule"
    admin_writes.delete_prototype_document(g, BOSS, V, 2, "*")
    deleted = g.changes.history("prototype", "#VP2")[0]
    admin_writes.undo(g, BOSS, deleted.id)
    assert g.vehicle_prototypes[2].controls == C(0, 1, 0)


def test_the_schemas_take_the_documents(world: GameWorld) -> None:
    kinds: tuple[tuple[DocumentKind, dict[str, Any]], ...] = (
        ("structure_prototypes", HOUSE),
        ("vehicle_prototypes", SHIP),
    )
    for kind, document in kinds:
        s = admin_schema.schema(world, kind)
        Draft7Validator.check_schema(s)
        assert list(Draft7Validator(s).iter_errors(document)) == []  # pyright: ignore[reportUnknownMemberType]
        assert s["title"] == ("Vehicle prototype" if kind == "vehicle_prototypes" else "Structure prototype")
    assert "controls" in admin_schema.schema(world, "vehicle_prototypes")["properties"]
    assert "controls" not in admin_schema.schema(world, "structure_prototypes")["properties"]


def is_refused(answer: httpx.Response, status: int, error: str) -> None:
    assert (answer.status_code, answer.json()["error"]) == (status, error), answer.text


def test_prototypes_through_the_panel(admin_site: AdminSite) -> None:
    g = admin_site.served.g
    world_json.prototype_loads(g, S, "2.json", json.dumps(HOUSE))
    g.structure_prototypes.next = 3

    def client(c: httpx.Client) -> None:
        boss, probe = bearer_for(c, "Boss"), bearer_for(c, "Probe")
        assert c.get("/admin/me", headers=boss).json()["edits_prototypes"] is True
        assert c.get("/admin/me", headers=probe).json()["edits_prototypes"] is False
        listed = c.get("/admin/structure_prototypes", headers=probe).json()
        assert [(p["number"], p["keywords"], p["editable"]) for p in listed] == [(2, "house capsule", False)]
        assert c.get("/admin/vehicle_prototypes", headers=boss).json() == []
        read = c.get("/admin/structure_prototypes/2", headers=boss)
        assert read.json()["overrides"][0]["exits"]["up"]["to"] == "#S:5:5:1"
        put = c.put("/admin/structure_prototypes/2", headers=boss | {"If-Match": read.headers["etag"]},
                    json=read.json() | {"keywords": "hut"})  # fmt: skip
        assert put.status_code == 200 and put.json()["keywords"] == "hut", put.text
        is_refused(c.put("/admin/structure_prototypes/2", headers=probe | {"If-Match": "*"}, json=read.json()),
                   403, "not_allowed")  # fmt: skip
        is_refused(c.put("/admin/structure_prototypes/2", headers=boss | {"If-Match": "*"},
                         json=read.json() | {"fuel": 3}), 422, "malformed")  # fmt: skip
        is_refused(c.get("/admin/vehicle_prototypes/2", headers=boss), 404, "no_such_prototype")
        made = c.post("/admin/vehicle_prototypes", headers=boss, json=SHIP)
        assert made.status_code == 201 and made.headers["location"].endswith("/api/v1/admin/vehicle_prototypes/1")
        gone = c.delete("/admin/vehicle_prototypes/1", headers=boss | {"If-Match": made.headers["etag"]})
        assert gone.status_code == 204
        history = c.get("/admin/history", headers=boss, params={"kind": "prototype", "key": "#VP1"}).json()
        assert [h["action"] for h in history] == ["delete", "create"]
        assert c.post(f"/admin/history/{history[0]['id']}/undo", headers=boss).status_code == 200
        assert c.get("/admin/vehicle_prototypes/1", headers=boss).json()["fuel"] == 300
        assert c.get("/admin/vehicle_prototypes/schema", headers=probe).status_code == 200

    admin_site.run(client)
    assert g.structure_prototypes[2].keywords == "hut" and g.vehicle_prototypes[1].controls == C(0, 1, 0)

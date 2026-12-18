"""Writing in the admin panel (net/admin_writes.py, net/admin.py): rooms, zones and Areas put, made and deleted, as
the telnet editors put them (the same files for the same edit), saved and recorded; refused when another has it open,
when it has changed since it was read, or when the account may not; and undone. The telnet editors' saves are recorded
too."""

from __future__ import annotations

import json
import os
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from admin_serving import AdminSite, admin_site_fixture, bearer_for

from dbat.consts import AdminLevel, ConnectionState, Direction
from dbat.entities import Character
from dbat.entities.areas import Coordinates
from dbat.harness import th
from dbat.net import admin_writes
from dbat.net.account_service import Refused
from dbat.net.accounts import Account
from dbat.net.admin_writes import etag
from dbat.storage import world_json
from dbat.storage.history import document_of
from dbat.storage.world_json import AreaFile, RoomDocument, ZoneSettings, room_document, zone_document
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.vnum import room_vnum, trig_vnum, zone_vnum

_FIXTURES = (admin_site_fixture,)

BOSS = Account("Boss", superuser_level=AdminLevel.IMPLEMENTOR)
BUILDER = Account("Probe", slots=["Builder", "Empty", "Empty"], superuser_level=AdminLevel.BUILDER)  # of zone 4

# An Area of zone 4: a round wood, and a rock at (1, 1, 0), its destination
AREA: dict[str, Any] = {
    "format": 1,
    "number": 2,
    "name": "The Test Plains",
    "zone": 4,
    "destination": [1, 1, 0],
    "shapes": [{"kind": "round", "centre": [0, 1, 0], "reach": {"north": 3, "east": 2}, "sector": "forest"}],
    "overrides": [{"at": [1, 1, 0], "name": "A rock", "exits": {"north": None}}],
}


def _boot() -> GameWorld:
    g = th.th_boot_at(1_800_000_000)
    world_json.area_loads(g, "areas/2.json", json.dumps(AREA))
    g.next_area = 3
    nn(g.zone(zone_vnum(4))).builders = "Builder"
    return g


@pytest.fixture
def world() -> Iterator[GameWorld]:
    g = _boot()
    yield g
    th.th_shutdown(g)


def _file(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


def _zone_file(n: int) -> str:
    return _file(f"world/zones/{n}.json")


def _builder(g: GameWorld, name: str = "Mason") -> Character:
    ch = th.th_player(g, name, AdminLevel.IMPLEMENTOR)
    ch.leave()
    ch.put_at(g.at(300))
    th.th_take_output(ch)
    return ch


def _typed(ch: Character, *lines: str) -> str:
    th.th_take_output(ch)
    for line in lines:
        th.th_type(ch, line)
    return th.th_output(ch)


def _refused(code: str, work: Any, *args: Any) -> str:
    with pytest.raises(Refused) as e:
        work(*args)
    assert e.value.code == code, e.value.text
    return e.value.text


def _room(g: GameWorld, n: int) -> RoomDocument:
    return room_document(nn(g.room(room_vnum(n))))


def _tag(g: GameWorld, kind: Any, n: int) -> str:
    return etag(nn(document_of(g, kind, n)))


# ---- the same as the editors ----


def _edited_in_telnet(*lines: str) -> tuple[dict[str, str], Any, list[Any]]:
    """In a world of its own: the lines typed by a builder, then the zone and Area files, a document of each thing,
    and the history."""
    g = _boot()
    try:
        _typed(_builder(g), *lines)
        files = {name: _zone_file(n) for name, n in (("3", 3), ("4", 4))}
        if os.path.exists("world/areas/2.json"):
            files["#A2"] = _file("world/areas/2.json")
        documents = {"room": _room(g, 304), "zone": zone_document(nn(g.zone(zone_vnum(3)))),
                     "area": world_json.area_document(g.areas[2])}  # fmt: skip
        return files, documents, g.changes.history()
    finally:
        th.th_shutdown(g)


def test_a_room_put_as_redit_puts_it() -> None:
    files, documents, changes = _edited_in_telnet("redit 304", "1", "A quieter square", "4", "3", "q", "y")
    (change,) = changes
    assert (change.account, change.kind, change.key, change.action) == (
        "Test",
        "room",
        "#R304",
        "change",
    )  # (the account)
    assert json.loads(change.before)["name"] != "A quieter square" == json.loads(change.after)["name"]
    g = _boot()
    try:
        someone = th.th_player(g, "Sitter", AdminLevel.MORTAL)
        someone.leave()
        someone.put_at(g.at(304))
        triggers = list(nn(g.room(room_vnum(304))).proto_script)
        admin_writes.put_room(g, BOSS, 304, documents["room"], _tag(g, "room", 304))
        assert _zone_file(3) == files["3"]
        room = nn(g.room(room_vnum(304)))
        assert room.name == "A quieter square" and someone.location == g.at(304)
        assert room.proto_script == triggers and room.resets
        (made,) = g.changes.history("room", "#R304")
        assert (made.account, made.action, made.before, made.after) == ("Boss", "change", change.before, change.after)
    finally:
        th.th_shutdown(g)


def test_a_zone_put_as_zedit_puts_it() -> None:
    files, documents, changes = _edited_in_telnet("zedit 304", "a", "Renamed", "l", "45", "q", "y")
    assert [(c.kind, c.key, c.action) for c in changes] == [("zone", "3", "change")]  # (the room's resets as they were)
    g = _boot()
    try:
        admin_writes.put_zone(g, BOSS, 3, documents["zone"], _tag(g, "zone", 3))
        assert _zone_file(3) == files["3"]
        assert nn(g.zone(zone_vnum(3))).lifespan == 45
    finally:
        th.th_shutdown(g)


def test_an_area_put_as_areaedit_puts_it() -> None:
    files, documents, changes = _edited_in_telnet("areaedit 2", "1", "The Wide Plains", "q", "y")
    assert [(c.kind, c.key, c.action) for c in changes] == [("area", "#A2", "change")]
    g = _boot()
    try:
        admin_writes.put_area(g, BOSS, 2, documents["area"], _tag(g, "area", 2))
        assert _file("world/areas/2.json") == files["#A2"]
    finally:
        th.th_shutdown(g)


def test_a_document_put_back_as_it_is_changes_nothing(world: GameWorld) -> None:
    g = world
    before = world_json.dumps(nn(g.zone(zone_vnum(3))))
    for n in (300, 304, 310):
        assert admin_writes.put_room(g, BOSS, n, _room(g, n), _tag(g, "room", n)) is None
    assert admin_writes.put_zone(g, BOSS, 3, zone_document(nn(g.zone(zone_vnum(3)))), _tag(g, "zone", 3)) is None
    assert _zone_file(3) == before and g.changes.history() == []


# ---- making and deleting ----


def _a_mob(g: GameWorld) -> int:
    return min(v.value for v, _ in g.mob_prototypes.visit())


def test_a_room_made_given_resets_and_deleted(world: GameWorld) -> None:
    g = world
    new = RoomDocument(number=450, zone=4, name="A shed", description="Small.\n", sector="inside",
                       exits={"south": world_json.ExitFile(to=409)}, triggers=[300],
                       resets=[world_json.MobFile(do="load_mob", mob=_a_mob(g))])  # fmt: skip
    made = nn(admin_writes.create_room(g, BUILDER, new))
    assert (made.action, made.before, made.account) == ("create", None, "Probe")
    room = nn(g.room(room_vnum(450)))
    assert room.name == "A shed" and room.zone is g.zone(zone_vnum(4)) and len(room.resets) == 1
    assert room.proto_script == [trig_vnum(300)]
    assert '"number": 450' in _zone_file(4)
    _refused("exists", admin_writes.create_room, g, BUILDER, new)

    # an exit to it, then it deleted: who is in it goes to the Void, and the exit with nothing to show goes
    to = _room(g, 409)
    to = to.model_copy(update={"exits": to.exits | {"north": world_json.ExitFile(to=450)}})
    admin_writes.put_room(g, BUILDER, 409, to, _tag(g, "room", 409))
    someone = th.th_player(g, "Sitter", AdminLevel.MORTAL)
    someone.leave()
    someone.put_at(g.at(450))
    gone = nn(admin_writes.delete_room(g, BUILDER, 450, _tag(g, "room", 450)))
    assert (gone.action, gone.after) == ("delete", None)
    assert g.room(room_vnum(450)) is None and someone.location == g.at(0)
    assert Direction.NORTH not in nn(g.room(room_vnum(409))).exits
    assert '"number": 450' not in _zone_file(4) and '"to": 450' not in _zone_file(4)
    _refused("cannot_delete", admin_writes.delete_room, g, BOSS, 300, _tag(g, "room", 300))  # where mortals start


def test_a_zone_made(world: GameWorld) -> None:
    g = world
    nn(g.zone(zone_vnum(4))).top = 699  # (leaving room for it)
    new = ZoneSettings(format=1, number=7, name="Seven", builders="Builder", lowest=700, highest=799, lifespan=10,
                       reset_mode=1)  # fmt: skip
    _refused("not_allowed", admin_writes.create_zone, g, BUILDER, new)
    _refused("bad_document", admin_writes.create_zone, g, BOSS, new.model_copy(update={"flags": ["no_such"]}))
    assert g.zone(zone_vnum(7)) is None
    admin_writes.create_zone(g, BOSS, new)
    zone = nn(g.zone(zone_vnum(7)))
    assert (zone.name, zone.lifespan, zone.reset_mode) == ("Seven", 10, 1) and g.room(room_vnum(700)) is not None
    assert json.loads(_zone_file(7))["name"] == "Seven"
    assert [(c.kind, c.key, c.action) for c in g.changes.history()] == [
        ("zone", "7", "create"),
        ("room", "#R700", "create"),
    ]
    _refused("exists", admin_writes.create_zone, g, BOSS, new)


def test_an_area_made_changed_and_deleted(world: GameWorld) -> None:
    g = world
    number, made = admin_writes.create_area(
        g, BUILDER, AreaFile(format=1, number=99, name="Lake", zone=4, sector="water")
    )
    assert number == 3 and nn(made).key == "#A3" and g.next_area == 4
    assert json.loads(_file("world/areas/3.json"))["name"] == "Lake"
    assert json.loads(_file("world/areas/index.json")) == {"next": 4}
    _refused("not_allowed", admin_writes.create_area, g, BUILDER, AreaFile(format=1, number=0, name="X", zone=3))
    assert g.next_area == 4

    # someone on a tile the change takes away goes to the destination
    walker = th.th_player(g, "Walker", AdminLevel.MORTAL)
    walker.leave()
    walker.put_at(g.tile_at(2, Coordinates(0, 2, 0)))
    smaller = AreaFile.model_validate_json(json.dumps(AREA | {"shapes": []}))
    admin_writes.put_area(g, BUILDER, 2, smaller, _tag(g, "area", 2))
    assert walker.location == g.tile_at(2, Coordinates(1, 1, 0))

    # deleted: who is on it goes to the Void, and its file goes
    admin_writes.delete_area(g, BUILDER, 2, _tag(g, "area", 2))
    assert 2 not in g.areas and walker.location == g.at(0) and not os.path.exists("world/areas/2.json")
    assert [c.action for c in g.changes.history("area", "#A2")] == ["delete", "change"]


# ---- refusals ----


def test_what_is_refused(world: GameWorld) -> None:
    g = world
    room = _room(g, 304)
    tag = _tag(g, "room", 304)
    _refused("not_allowed", admin_writes.put_room, g, BUILDER, 304, room, tag)  # zone 3 isn't the builder's
    mine = _room(g, 409)
    _refused("not_allowed", admin_writes.put_room, g, BUILDER, 409, mine.model_copy(update={"zone": 3}),
             _tag(g, "room", 409))  # fmt: skip
    _refused("if_match_needed", admin_writes.put_room, g, BOSS, 304, room, None)
    _refused("changed", admin_writes.put_room, g, BOSS, 304, room, '"stale"')
    _refused("bad_document", admin_writes.put_room, g, BOSS, 304, room.model_copy(update={"number": 305}), tag)
    assert "sector" in _refused("bad_document", admin_writes.put_room, g, BOSS, 304,
                                room.model_copy(update={"sector": "lavaa"}), tag)  # fmt: skip
    assert "trigger 98765" in _refused("bad_document", admin_writes.put_room, g, BOSS, 304,
                                       room.model_copy(update={"triggers": [98765]}), tag)  # fmt: skip
    upside_down = zone_document(nn(g.zone(zone_vnum(3)))).model_copy(update={"lowest": 900})
    _refused("bad_document", admin_writes.put_zone, g, BOSS, 3, upside_down, _tag(g, "zone", 3))
    _refused("no_such_room", admin_writes.put_room, g, BOSS, 98765, room, tag)

    # open in a telnet editor
    ch = _builder(g)
    _typed(ch, "redit 304")
    assert nn(ch.desc).state == ConnectionState.REDIT
    assert "Mason" in _refused("being_edited", admin_writes.put_room, g, BOSS, 304, room, tag)
    _typed(ch, "q")
    _typed(ch, "zedit 304")
    _refused("being_edited", admin_writes.put_room, g, BOSS, 304, room, tag)  # its resets
    _refused("being_edited", admin_writes.put_zone, g, BOSS, 3, zone_document(nn(g.zone(zone_vnum(3)))),
             _tag(g, "zone", 3))  # fmt: skip
    _typed(ch, "q")
    _typed(ch, "areaedit 2")
    _refused("being_edited", admin_writes.delete_area, g, BOSS, 2, _tag(g, "area", 2))
    _typed(ch, "q")
    assert g.changes.history() == []


# ---- undoing ----


def test_undoing(world: GameWorld) -> None:
    g = world
    renamed = _room(g, 304).model_copy(update={"name": "Renamed"})
    first = nn(admin_writes.put_room(g, BOSS, 304, renamed, _tag(g, "room", 304)))
    undone = nn(admin_writes.undo(g, BOSS, first.id))
    assert (undone.action, undone.before, undone.after) == ("undo", first.after, first.before)
    assert nn(g.room(room_vnum(304))).name != "Renamed"
    _refused("changed_since", admin_writes.undo, g, BOSS, first.id)  # it isn't as that change left it now
    again = nn(admin_writes.undo(g, BOSS, undone.id))  # the undo undone
    assert nn(g.room(room_vnum(304))).name == "Renamed"
    _refused("not_allowed", admin_writes.undo, g, BUILDER, again.id)  # (zone 3's)

    # what was made, deleted; what was deleted, made again, as it was
    shed = RoomDocument(number=451, zone=4, name="A shed", description="Small.\n", sector="inside")
    made = nn(admin_writes.create_room(g, BUILDER, shed))
    admin_writes.undo(g, BUILDER, made.id)
    assert g.room(room_vnum(451)) is None
    gone = nn(admin_writes.delete_area(g, BOSS, 2, _tag(g, "area", 2)))
    admin_writes.undo(g, BOSS, gone.id)
    assert world_json.area_document(g.areas[2]) == AreaFile.model_validate_json(nn(gone.before))
    assert os.path.exists("world/areas/2.json")

    nn(g.zone(zone_vnum(4))).top = 699
    new_zone = ZoneSettings(format=1, number=7, name="Seven", builders="", lowest=700, highest=799, lifespan=10,
                            reset_mode=1)  # fmt: skip
    zone_made = nn(admin_writes.create_zone(g, BOSS, new_zone))
    _refused("cannot_undo", admin_writes.undo, g, BOSS, zone_made.id)
    _refused("no_such_change", admin_writes.undo, g, BOSS, 999)


# ---- over the web port ----


def is_refused(answer: httpx.Response, status: int, error: str) -> None:
    assert (answer.status_code, answer.json()["error"]) == (status, error), answer.text


def test_writing_through_the_panel(admin_site: AdminSite) -> None:
    g = admin_site.served.g
    world_json.area_loads(g, "areas/2.json", json.dumps(AREA))
    g.next_area = 3

    def client(c: httpx.Client) -> None:
        probe = bearer_for(c, "Probe")
        read = c.get("/admin/rooms/409", headers=probe)
        tag, room = read.headers["etag"], read.json()
        changed = c.put("/admin/rooms/409", headers=probe | {"If-Match": tag}, json=room | {"name": "Renamed"})
        assert changed.status_code == 200 and changed.json()["name"] == "Renamed"
        assert changed.headers["etag"] != tag
        is_refused(c.put("/admin/rooms/409", headers=probe | {"If-Match": tag}, json=room), 412, "changed")
        is_refused(c.put("/admin/rooms/409", headers=probe, json=room), 428, "if_match_needed")
        is_refused(c.put("/admin/rooms/409", headers=probe | {"If-Match": "*"}, json=room | {"sector": "x"}),
                   422, "bad_document")  # fmt: skip
        is_refused(c.put("/admin/rooms/409", headers=probe | {"If-Match": "*"}, json=room | {"extra": 1}),
                   422, "malformed")  # fmt: skip
        is_refused(c.put("/admin/zones/3", headers=probe | {"If-Match": "*"}, json=c.get("/admin/zones/3",
                   headers=probe).json()), 403, "not_allowed")  # fmt: skip

        made = c.post("/admin/rooms", headers=probe, json={"number": 452, "zone": 4, "name": "A shed",
                                                           "description": "Small.\n", "sector": "inside"})  # fmt: skip
        assert made.status_code == 201 and made.headers["location"].endswith("/api/v1/admin/rooms/452")
        deleted = c.delete("/admin/rooms/452", headers=probe | {"If-Match": made.headers["etag"]})
        assert deleted.status_code == 204 and c.get("/admin/rooms/452", headers=probe).status_code == 404

        two = c.get("/admin/areas/2", headers=probe)
        moved = two.json() | {"destination": [0, 1, 0]}
        put = c.put("/admin/areas/2", headers=probe | {"If-Match": two.headers["etag"]}, json=moved)
        assert put.status_code == 200 and put.json()["destination"] == [0, 1, 0], put.text
        area = c.post("/admin/areas", headers=probe, json={"format": 1, "number": 0, "name": "Lake", "zone": 4})
        assert area.status_code == 201 and area.json()["number"] == 3

        history = c.get("/admin/history", headers=probe, params={"kind": "room", "key": "#R452"}).json()
        assert [h["action"] for h in history] == ["delete", "create"]
        back = c.post(f"/admin/history/{history[0]['id']}/undo", headers=probe)
        assert back.status_code == 200 and back.json()["action"] == "undo"
        assert c.get("/admin/rooms/452", headers=probe).json()["name"] == "A shed"
        is_refused(c.post(f"/admin/history/{history[0]['id']}/undo", headers=probe), 409, "changed_since")
        is_refused(c.post("/admin/history/9999/undo", headers=probe), 404, "no_such_change")
        is_refused(c.post("/admin/rooms", headers=bearer_for(c, "Player"), json=made.json()), 403, "not_staff")

    admin_site.run(client)
    assert nn(g.room(room_vnum(409))).name == "Renamed"

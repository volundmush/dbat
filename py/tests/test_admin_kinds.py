"""The admin panel's kinds beyond the places (net/admin_kinds.py): what each shares (the If-Match and editor checks,
put, make, delete, the history and its undo, the routes), with a kind of triggers made only for this test; and the
telnet editors of the world's content recording their changes in the history."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from admin_serving import AdminSite, admin_site_fixture, bearer_for
from pydantic import BaseModel

from dbat.consts import AdminLevel
from dbat.dg.triggers import TriggerPrototype
from dbat.entities import Character
from dbat.harness import th
from dbat.net import admin_kinds, admin_writes, staff
from dbat.net.account_service import Refused
from dbat.net.accounts import Account
from dbat.net.admin_kinds import KINDS, PanelKind
from dbat.net.admin_writes import etag
from dbat.storage import content_json, history
from dbat.storage.content_json import TriggerPrototypeFile, trigger_document
from dbat.storage.history import document_of
from dbat.storage.world import save_triggers
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.vnum import mob_vnum, trig_vnum

_FIXTURES = (admin_site_fixture,)

BOSS = Account("Boss", superuser_level=AdminLevel.IMPLEMENTOR)
BUILDER = Account("Probe", slots=["Builder", "Empty", "Empty"], superuser_level=AdminLevel.BUILDER)


class TriggerListed(BaseModel):
    number: int
    name: str


class _TestTriggers(PanelKind[int]):
    """Triggers, as a kind of the panel's, for this test: only an Admin may edit them; one is open in an editor if
    `open` names it."""

    thing = "trigger"
    route = "test_triggers"
    singular = "trigger"
    model = TriggerPrototypeFile
    listed = TriggerListed
    open: int | None = None

    def may_edit(self, g: GameWorld, account: Account, number: int) -> None:
        if staff.level_of(account) < staff.ANY_ZONE:
            raise Refused("not_allowed", "Only an Admin may edit these triggers.")

    def editing(self, g: GameWorld, number: int) -> str | None:
        return "Mason" if number == self.open else None

    def write(self, g: GameWorld, account: Account, number: int, document: BaseModel, new: bool) -> None:
        assert isinstance(document, TriggerPrototypeFile)
        trig = g.trigger_prototypes.find(trig_vnum(document.number)) or TriggerPrototype(
            vnum=trig_vnum(document.number)
        )
        content_json.read_trigger(trig, document)
        g.trigger_prototypes.insert(trig.vnum, trig)
        save_triggers(nn(g.zone_holding(document.number)))

    def remove(self, g: GameWorld, account: Account, number: int) -> None:
        g.trigger_prototypes.take(trig_vnum(number))
        save_triggers(nn(g.zone_holding(number)))

    def listing(self, g: GameWorld, account: Account, q: str | None, zone: int | None, limit: int) -> list[BaseModel]:
        listed: list[BaseModel] = [TriggerListed(number=v.value, name=t.name) for v, t in g.trigger_prototypes.visit()]
        return listed[:limit]


@pytest.fixture
def kind() -> Iterator[_TestTriggers]:
    real = admin_kinds.kinds()["trigger"]
    admin_kinds.register(_TestTriggers)
    yield nn(KINDS["trigger"])  # pyright: ignore[reportReturnType]
    KINDS["trigger"] = real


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


def _doc(g: GameWorld, n: int) -> TriggerPrototypeFile:
    return trigger_document(nn(g.trigger_prototypes.find(trig_vnum(n))))


def _tag(g: GameWorld, n: int) -> str:
    return etag(nn(document_of(g, "trigger", n)))


def test_put_make_delete_and_undo(world: GameWorld, kind: _TestTriggers) -> None:
    g = world
    doc = _doc(g, 300).model_copy(update={"name": "renamed"})
    _refused("if_match_needed", admin_kinds.put, g, BOSS, kind, 300, doc, None)
    _refused("changed", admin_kinds.put, g, BOSS, kind, 300, doc, '"stale"')
    _refused("not_allowed", admin_kinds.put, g, BUILDER, kind, 300, doc, _tag(g, 300))
    _refused("bad_document", admin_kinds.put, g, BOSS, kind, 301, doc, _tag(g, 301))
    assert _refused("no_such_thing", admin_kinds.put, g, BOSS, kind, 399, doc, "*") == "There is no trigger 399."
    kind.open = 300
    assert "Mason has it open" in _refused("being_edited", admin_kinds.put, g, BOSS, kind, 300, doc, _tag(g, 300))
    kind.open = None
    changed = nn(admin_kinds.put(g, BOSS, kind, 300, doc, _tag(g, 300)))
    assert (changed.kind, changed.key, changed.action, changed.account) == ("trigger", "#T300", "change", "Boss")
    assert nn(g.trigger_prototypes.find(trig_vnum(300))).name == "renamed"
    th.th_world_files(g)
    assert '"name": "renamed"' in Path("world/triggers/3.json").read_text(encoding="utf-8")

    made = nn(admin_kinds.create(g, BOSS, kind, doc.model_copy(update={"number": 398, "name": "new"})))
    assert (made.key, made.action) == ("#T398", "create")
    _refused("exists", admin_kinds.create, g, BOSS, kind, doc.model_copy(update={"number": 398}))
    gone = nn(admin_kinds.delete(g, BOSS, kind, 398, _tag(g, 398)))
    assert (gone.action, gone.after) == ("delete", None)
    assert g.trigger_prototypes.find(trig_vnum(398)) is None

    again = nn(admin_writes.undo(g, BOSS, gone.id))  # made again
    assert (again.action, nn(g.trigger_prototypes.find(trig_vnum(398))).name) == ("undo", "new")
    admin_writes.undo(g, BOSS, again.id)  # deleted again
    assert g.trigger_prototypes.find(trig_vnum(398)) is None
    admin_writes.undo(g, BOSS, changed.id)  # its old name back
    assert nn(g.trigger_prototypes.find(trig_vnum(300))).name != "renamed"


def test_the_routes(admin_site: AdminSite, kind: _TestTriggers) -> None:
    def client(c: httpx.Client) -> None:
        boss = bearer_for(c, "Boss")
        listed = c.get("/admin/test_triggers?limit=2", headers=boss).json()
        assert len(listed) == 2 and set(listed[0]) == {"number", "name"}
        schema = c.get("/admin/test_triggers/schema", headers=boss).json()
        assert schema["$schema"] == "http://json-schema.org/draft-07/schema#" and "script" in schema["properties"]
        r = c.get("/admin/test_triggers/300", headers=boss)
        assert r.status_code == 200 and r.json()["number"] == 300
        body = r.json() | {"name": "over the wire"}
        put = c.put("/admin/test_triggers/300", json=body, headers=boss | {"If-Match": r.headers["ETag"]})
        assert put.status_code == 200 and put.json()["name"] == "over the wire" and put.headers["ETag"]
        bad = c.put("/admin/test_triggers/300", json=body | {"wings": 1}, headers=boss | {"If-Match": "*"})
        assert bad.status_code == 422  # (FastAPI checks the body as the kind's model)
        made = c.post("/admin/test_triggers", json=body | {"number": 397}, headers=boss)
        assert made.status_code == 201 and made.headers["Location"].endswith("/admin/test_triggers/397")
        gone = c.delete("/admin/test_triggers/397", headers=boss | {"If-Match": made.headers["ETag"]})
        assert gone.status_code == 204
        missing = c.get("/admin/test_triggers/397", headers=boss)
        assert (missing.status_code, missing.json()["error"]) == (404, "no_such_thing")
        assert c.put("/admin/test_triggers/300", json=body, headers=bearer_for(c, "Probe") | {"If-Match": "*"}
                     ).status_code == 403  # fmt: skip
        history = c.get("/admin/history?kind=trigger", headers=boss).json()
        assert [h["action"] for h in history] == ["delete", "create", "change"]

    admin_site.run(client)


def _mason(g: GameWorld) -> Character:
    ch = th.th_player(g, "Mason", AdminLevel.IMPLEMENTOR)
    ch.leave()
    ch.put_at(g.at(300))
    th.th_take_output(ch)
    return ch


def _type(ch: Character, *lines: str) -> str:
    th.th_take_output(ch)
    for line in lines:
        th.th_type(ch, line)
    return th.th_output(ch)


def test_the_telnet_editors_record_their_changes(world: GameWorld) -> None:
    g = world
    ch = _mason(g)
    alignment = nn(g.mob_proto(mob_vnum(300))).alignment
    _type(ch, "medit 300", "7", str(alignment + 10), "q", "y")
    change = g.changes.history("mob")[0]
    assert (change.key, change.action, change.account) == ("#M300", "change", history.who(ch))
    assert '"alignment"' in nn(change.after) and nn(g.mob_proto(mob_vnum(300))).alignment == alignment + 10

    _type(ch, "medit 300", "x", "y")  # deleted
    deleted = g.changes.history("mob")[0]
    assert (deleted.key, deleted.action) == ("#M300", "delete")

    _type(ch, "trigedit 300", "1", "a new name", "q", "y")
    change = g.changes.history("trigger")[0]
    assert (change.key, change.action) == ("#T300", "change") and '"a new name"' in nn(change.after)

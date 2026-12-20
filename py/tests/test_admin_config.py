"""The game's configuration and its text pages in the admin panel (net/admin_game.py). A change made there and the same
change made in cedit or tedit give the same file and the same game, and both are in the history; who may; what cedit
refuses is refused; neither is made or deleted; each waits for its editor; and the routes."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from admin_serving import AdminSite, admin_site_fixture, bearer_for

from dbat.consts import INFO_FILE, MOTD_FILE, AdminLevel
from dbat.entities import Character
from dbat.harness import th
from dbat.net import admin_kinds, admin_writes
from dbat.net.account_service import Refused
from dbat.net.accounts import Account
from dbat.net.admin_kinds import kinds
from dbat.storage.game_json import ConfigDocument, TextDocument, config_document, text_document
from dbat.structs import GameWorld
from dbat.util.asserts import nn

_FIXTURES = (admin_site_fixture,)

BOSS = Account("Boss", superuser_level=AdminLevel.IMPLEMENTOR)
GREATER = Account("Greta", superuser_level=AdminLevel.GREATER_GOD)

CONFIG = kinds()["config"]
TEXTS = kinds()["text"]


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


def _config(g: GameWorld, **changes: object) -> Any:
    return ConfigDocument.model_validate(config_document(g).model_dump() | changes)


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


def _files(g: GameWorld) -> tuple[str, ...]:
    th.th_world_files(g)  # (the database's, as dbat.export writes them)
    return tuple(Path(p).read_text(encoding="latin-1") for p in (g.config_info.CONFFILE, INFO_FILE))


def test_a_change_saves_as_the_editors_do() -> None:
    g = th.th_boot_at(1_800_000_000)
    ch = _mason(g)
    _type(ch, "cedit", "g", "a", "q", "q", "y")
    _type(ch, "tedit info", "More.", "/s")
    by_editor = (_files(g), config_document(g), g.info)
    assert [(c.kind, c.key) for c in g.changes.history()] == [("text", "text:info"), ("config", "config")]
    th.th_shutdown(g)

    g = th.th_boot_at(1_800_000_000)
    was = g.config_info.play.pk_allowed
    admin_kinds.put(g, BOSS, CONFIG, "game", _config(g, pk_allowed=not was), "*")
    admin_kinds.put(g, BOSS, TEXTS, "info", TextDocument(text="Fixture info.\nMore.\n"), "*")
    assert (_files(g), config_document(g), g.info) == by_editor
    th.th_shutdown(g)


def test_who_may(world: GameWorld) -> None:
    g = world
    assert _refused("not_allowed", admin_kinds.put, g, GREATER, CONFIG, "game", _config(g), "*") == (
        "The game's configuration is edited by Implementors and above.")  # fmt: skip
    admin_kinds.put(g, GREATER, TEXTS, "info", TextDocument(text="Info.\n"), "*")
    assert _refused("not_allowed", admin_kinds.put, g, GREATER, TEXTS, "motd", TextDocument(), "*") == (
        "The motd page is edited by Implementors and above.")  # fmt: skip


def test_config(world: GameWorld) -> None:
    g = world
    assert "no room 99999" in _refused(
        "bad_document", admin_kinds.put, g, BOSS, CONFIG, "game", _config(g, mortal_start_room=99999), "*")  # fmt: skip
    _refused("bad_document", admin_kinds.put, g, BOSS, CONFIG, "game", _config(g, method="method_9"), "*")
    _refused("bad_document", admin_kinds.put, g, BOSS, CONFIG, "game", _config(g, ok="two\nlines"), "*")
    _refused("bad_document", admin_kinds.put, g, BOSS, CONFIG, "game", _config(g, MENU="a ~ in it"), "*")
    _refused("exists", admin_kinds.create, g, BOSS, CONFIG, _config(g))
    _refused("cannot_delete", admin_kinds.delete, g, BOSS, CONFIG, "game", "*")

    changed = nn(admin_kinds.put(g, BOSS, CONFIG, "game", _config(g, ok="Done.", MENU="Pick one:\n1) Play"), "*"))
    assert (changed.kind, changed.key) == ("config", "config")
    assert g.config_info.play.OK == "Done.\r\n" and g.config_info.operation.MENU == "Pick one:\r\n1) Play"
    th.th_world_files(g)
    saved = Path(g.config_info.CONFFILE).read_text(encoding="latin-1")
    assert "ok = Done.\n" in saved and "MENU = \nPick one:\n1) Play~\n" in saved
    admin_writes.undo(g, BOSS, changed.id)
    assert g.config_info.play.OK != "Done.\r\n"

    ch = _mason(g)
    _type(ch, "cedit")
    assert "Mason has it open" in _refused("being_edited", admin_kinds.put, g, BOSS, CONFIG, "game", _config(g), "*")
    _type(ch, "q", "n")


def test_texts(world: GameWorld) -> None:
    g = world
    assert [t.model_dump()["name"] for t in TEXTS.listing(g, BOSS, None, None, 100)] == [  # (not the news)
        "credits", "motd", "imotd", "help", "info", "background", "handbook", "update", "ihelp"]  # fmt: skip
    _refused("no_such_thing", admin_kinds.put, g, BOSS, TEXTS, "donottouch", TextDocument(), "*")
    _refused("bad_document", admin_kinds.put, g, BOSS, TEXTS, "motd", TextDocument(text="x" * 24001), "*")
    _refused("cannot_delete", admin_kinds.delete, g, BOSS, TEXTS, "motd", "*")
    changed = nn(admin_kinds.put(g, BOSS, TEXTS, "motd", TextDocument(text="Welcome!\r\n"), "*"))
    th.th_world_files(g)
    assert g.motd == "Welcome!\n" and Path(MOTD_FILE).read_text(encoding="latin-1") == "Welcome!\n"
    admin_writes.undo(g, BOSS, changed.id)
    assert nn(text_document(g, "motd")).text == "Fixture motd.\n"

    ch = _mason(g)
    _type(ch, "tedit motd")
    _refused("being_edited", admin_kinds.put, g, BOSS, TEXTS, "motd", TextDocument(), "*")
    admin_kinds.put(g, BOSS, TEXTS, "info", TextDocument(text="Info.\n"), "*")  # (another page)
    _type(ch, "/a")


def test_the_routes(admin_site: AdminSite) -> None:
    def client(c: httpx.Client) -> None:
        boss = bearer_for(c, "Boss")
        assert c.get("/admin/config", headers=boss).json() == [{"key": "game", "editable": True}]
        r = c.get("/admin/config/game", headers=boss)
        assert r.status_code == 200 and r.json()["method"] == "method_1"
        put = c.put(
            "/admin/config/game", json=r.json() | {"ok": "Fine."}, headers=boss | {"If-Match": r.headers["ETag"]}
        )
        assert put.status_code == 200 and put.json()["ok"] == "Fine."
        props = c.get("/admin/config/schema", headers=boss).json()["properties"]
        assert "method_2" in props["method"]["enum"] and props["MENU"]["format"] == "textarea"
        assert "data_dir" in props["DFLT_DIR"]["description"]
        assert c.get("/admin/texts", headers=boss).json()[0]["name"] == "credits"
        r = c.get("/admin/texts/motd", headers=boss)
        assert r.json() == {"text": "Fixture motd.\n"}
        history = c.get("/admin/history", headers=boss, params={"kind": "config"}).json()
        assert [(h["key"], h["action"]) for h in history] == [("config", "change")]

    admin_site.run(client)

"""The game's tables in the admin panel (net/admin_game.py): help entries, socials and assemblies. A change made there
and the same change made in hedit, aedit or assedit give the same file, and both are in the history; who may; what the
editors refuse is refused; making, deleting and undoing; help and the socials left alone while their editor is open;
a help entry known by its first keyword, a second with the same one by "~2"; and the routes, by name."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from admin_serving import AdminSite, admin_site_fixture, bearer_for

from dbat.consts import ASSEMBLIES_FILE, HLP_PREFIX, SOCMESS_FILE_NEW, AdminLevel
from dbat.entities import Character
from dbat.harness import th
from dbat.net import admin_kinds, admin_writes
from dbat.net.account_service import Refused
from dbat.net.accounts import Account
from dbat.net.admin_kinds import kinds
from dbat.storage.game_json import (
    AssemblyDocument,
    ComponentFile,
    HelpDocument,
    SocialDocument,
    help_document,
    social_document,
)
from dbat.storage.game_keys import help_entries, help_entry, socials_keyed
from dbat.storage.history import document_of
from dbat.structs import GameWorld, HelpEntry
from dbat.util.asserts import nn
from dbat.vnum import obj_vnum

_FIXTURES = (admin_site_fixture,)

BOSS = Account("Boss", superuser_level=AdminLevel.IMPLEMENTOR)
BUILDER = Account("Probe", slots=["Builder", "Empty", "Empty"], superuser_level=AdminLevel.BUILDER)
IMMORTAL = Account("Immy", superuser_level=AdminLevel.IMMORTAL)

HELP = kinds()["help"]
SOCIALS = kinds()["social"]
ASSEMBLIES = kinds()["assembly"]
HELP_FILE = f"{HLP_PREFIX}help.hlp"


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


def _help(g: GameWorld, key: str = "fixture") -> HelpDocument:
    return help_document(nn(help_entry(g, key)))


def _social(g: GameWorld, key: str = "nod") -> SocialDocument:
    return social_document(socials_keyed(g)[key])


def _assembly(g: GameWorld) -> AssemblyDocument:
    return AssemblyDocument.model_validate(nn(document_of(g, "assembly", 300)).model_dump())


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
    return tuple(Path(p).read_text(encoding="latin-1") for p in (HELP_FILE, SOCMESS_FILE_NEW, ASSEMBLIES_FILE))


def test_a_change_saves_as_the_editors_do() -> None:
    g = th.th_boot_at(1_800_000_000)
    ch = _mason(g)
    _type(ch, "hedit fixture", "y", "3", "5", "q", "y")
    _type(ch, "aedit nod", "y", "4", "3", "q", "y")
    _type(ch, "assedit 300", "t", "2", "q")
    by_editor = (_files(g), _help(g), _social(g), _assembly(g))
    assert [(c.kind, c.key) for c in g.changes.history()][:3] == [
        ("assembly", "#O300"), ("social", "social:nod"), ("help", "help:fixture")]  # fmt: skip
    th.th_shutdown(g)

    g = th.th_boot_at(1_800_000_000)
    admin_kinds.put(g, BOSS, HELP, "fixture", _help(g).model_copy(update={"min_level": 5}), "*")
    admin_kinds.put(g, BOSS, SOCIALS, "nod", _social(g).model_copy(update={"min_level_char": 3}), "*")
    admin_kinds.put(g, BOSS, ASSEMBLIES, 300, _assembly(g).model_copy(update={"type": "bake"}), "*")
    assert (_files(g), _help(g), _social(g), _assembly(g)) == by_editor
    th.th_shutdown(g)


def test_who_may(world: GameWorld) -> None:
    g = world
    admin_kinds.put(g, IMMORTAL, HELP, "fixture", _help(g).model_copy(update={"min_level": 1}), "*")
    assert _refused("not_allowed", admin_kinds.put, g, IMMORTAL, SOCIALS, "nod", _social(g), "*") == (
        "Socials are edited by Builders and above.")  # fmt: skip
    admin_kinds.put(g, BUILDER, SOCIALS, "nod", _social(g).model_copy(update={"min_level_char": 1}), "*")
    _refused("not_allowed", admin_kinds.put, g, BUILDER, ASSEMBLIES, 300, _assembly(g), "*")


def test_help(world: GameWorld) -> None:
    g = world
    made = nn(admin_kinds.create(g, BOSS, HELP, HelpDocument(keywords='DRAGONS "GREAT WYRMS"', text="Big.\n")))
    assert (made.kind, made.key, made.action) == ("help", "help:dragons", "create")  # (a keyword's in lowercase)
    assert {h.keywords for h in g.help_table} >= {"dragons", "great wyrms"}  # (read back: each keyword finds it)
    th.th_world_files(g)
    assert 'DRAGONS "GREAT WYRMS"' in Path(HELP_FILE).read_text(encoding="latin-1")
    assert _help(g, "dragons") == HelpDocument(keywords='DRAGONS "GREAT WYRMS"', text="Big.\n")
    assert _refused("bad_document", admin_kinds.put, g, BOSS, HELP, "dragons",
                    HelpDocument(keywords="WYRMS", text=""), "*").startswith("A help entry's number can't")  # fmt: skip
    _refused("exists", admin_kinds.create, g, BOSS, HELP, HelpDocument(keywords="DRAGONS"))
    _refused("bad_document", admin_kinds.create, g, BOSS, HELP, HelpDocument(keywords="<<X<< here"))
    assert "level line" in _refused("bad_document", admin_kinds.create, g, BOSS, HELP,
                                    HelpDocument(keywords="HASH", text="one\n#5\n"))  # fmt: skip
    _refused("bad_document", admin_kinds.create, g, BOSS, HELP, HelpDocument(keywords="$END"))
    admin_kinds.create(g, BOSS, HELP, HelpDocument(keywords="UNENDED", text="No newline at the end."))
    assert _help(g, "unended").text == "No newline at the end.\n"  # (ended, so the file reads back)
    gone = nn(admin_kinds.delete(g, BOSS, HELP, "dragons", "*"))
    assert help_entry(g, "dragons") is None and "great wyrms" not in {h.keywords for h in g.help_table}
    admin_writes.undo(g, BOSS, gone.id)
    assert _help(g, "dragons").text == "Big.\n"

    # two entries with the same first keyword: the second is "fixture~2"
    g.help_table.append(HelpEntry(keywords="fixture", entry="fixture again\r\nThe second.\r\n"))
    assert list(help_entries(g)) == ["dragons", "fixture", "unended", "fixture~2"]
    admin_kinds.put(g, BOSS, HELP, "fixture~2", _help(g, "fixture~2").model_copy(update={"text": "Changed.\n"}), "*")
    assert _help(g, "fixture~2").text == "Changed.\n" and _help(g, "fixture").text != "Changed.\n"


def test_help_and_socials_wait_for_their_editors(world: GameWorld) -> None:
    g = world
    ch = _mason(g)
    _type(ch, "hedit fixture")
    assert "Mason has it open" in _refused("being_edited", admin_kinds.put, g, BOSS, HELP, "fixture", _help(g), "*")
    assert "Mason has it open" in _refused(
        "being_edited", admin_kinds.create, g, BOSS, HELP, HelpDocument(keywords="OTHER"))  # (any entry)  # fmt: skip
    _type(ch, "q")
    _type(ch, "aedit nod")
    _refused("being_edited", admin_kinds.put, g, BOSS, SOCIALS, "nod", _social(g), "*")
    _type(ch, "q")


def test_socials(world: GameWorld) -> None:
    g = world
    assert _refused("exists", admin_kinds.create, g, BOSS, SOCIALS, _social(g)) == "There is a social nod already."
    assert "command already exists" in _refused(
        "exists", admin_kinds.create, g, BOSS, SOCIALS, _social(g).model_copy(update={"command": "look"}))  # fmt: skip
    _refused("bad_document", admin_kinds.create, g, BOSS, SOCIALS,
             _social(g).model_copy(update={"command": "two words"}))  # fmt: skip
    assert "one line" in _refused("bad_document", admin_kinds.put, g, BOSS, SOCIALS, "nod",
                                  _social(g).model_copy(update={"char_no_arg": "two\nlines"}), "*")  # fmt: skip
    made = nn(
        admin_kinds.create(
            g,
            BOSS,
            SOCIALS,
            _social(g).model_copy(update={"command": "grin", "sort_as": "grin", "char_no_arg": "You grin."}),
        )
    )
    assert made.key == "social:grin"
    match = g.commands.match("grin")
    assert match is not None and match.name == "grin"  # (the command table made again)
    th.th_world_files(g)
    assert "grin" in Path(SOCMESS_FILE_NEW).read_text(encoding="latin-1")
    gone = nn(admin_kinds.delete(g, BOSS, SOCIALS, "grin", "*"))
    after = g.commands.match("grin")
    assert "grin" not in socials_keyed(g) and (after is None or after.name != "grin")
    admin_writes.undo(g, BOSS, gone.id)
    assert socials_keyed(g)["grin"].char_no_arg == "You grin."


def test_assemblies(world: GameWorld) -> None:
    g = world
    a = _assembly(g)
    assert _refused("bad_document", admin_kinds.put, g, BOSS, ASSEMBLIES, 300,
                    a.model_copy(update={"components": [ComponentFile(object=999)]}), "*") == (
        "Components.0: there is no object 999.")  # fmt: skip
    _refused("bad_document", admin_kinds.create, g, BOSS, ASSEMBLIES, a.model_copy(update={"product": 99999}))
    made = nn(admin_kinds.create(g, BOSS, ASSEMBLIES, a.model_copy(update={"product": 311})))
    assert made.key == "#O311" and nn(g.assembly(obj_vnum(311))).components[0].lVnum == obj_vnum(301)
    gone = nn(admin_kinds.delete(g, BOSS, ASSEMBLIES, 311, "*"))
    assert g.assembly(obj_vnum(311)) is None
    admin_writes.undo(g, BOSS, gone.id)
    assert g.assembly(obj_vnum(311)) is not None


def test_the_routes(admin_site: AdminSite) -> None:
    def client(c: httpx.Client) -> None:
        boss = bearer_for(c, "Boss")
        assert c.get("/admin/help", headers=boss).json() == [
            {"key": "fixture", "keywords": nn(help_entry(admin_site.served.g, "fixture")).entry.partition("\r\n")[0],
             "min_level": 0, "editable": True}]  # fmt: skip
        r = c.get("/admin/help/fixture", headers=boss)
        assert r.status_code == 200 and "keywords" in r.json()
        put = c.put(
            "/admin/help/fixture", json=r.json() | {"min_level": 2}, headers=boss | {"If-Match": r.headers["ETag"]}
        )
        assert put.status_code == 200 and put.json()["min_level"] == 2
        missing = c.get("/admin/help/no%20such", headers=boss)
        assert (missing.status_code, missing.json()["error"]) == (404, "no_such_thing")
        assert [s["command"] for s in c.get("/admin/socials", headers=boss).json()] == ["nod"]
        props = c.get("/admin/socials/schema", headers=boss).json()["properties"]
        assert "sleeping" in props["min_char_position"]["enum"]
        assert c.get("/admin/assemblies", headers=boss).json()[0]["number"] == 300
        props = c.get("/admin/assemblies/schema", headers=boss).json()["properties"]
        assert "brew" in props["type"]["enum"] and props["product"]["readOnly"]
        history = c.get("/admin/history", headers=boss, params={"kind": "help"}).json()
        assert [(h["key"], h["action"]) for h in history] == [("help:fixture", "change")]

    admin_site.run(client)

"""Who may use the admin panel (net/staff.py, net/admin.py): an account's superuser_level, set once from its characters
and then only by an Implementor, and the zones it may edit. The game goes on by its characters' own levels."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest
from admin_serving import AdminSite, admin_site_fixture, bearer_for, make_account, make_character

from dbat.consts import AdminLevel
from dbat.database.accounts import SqlAccounts
from dbat.database.changes import SqlChanges
from dbat.database.engine import open_database
from dbat.entities import Zone
from dbat.entities.game_world import game_world_create
from dbat.harness import th
from dbat.net import staff
from dbat.net.account_service import Refused
from dbat.net.accounts import Account
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.vnum import zone_vnum

_FIXTURES = (admin_site_fixture,)


@pytest.fixture
def world(tmp_path: Path) -> Iterator[GameWorld]:
    """The fixture world, with its accounts and history in a database of its own."""
    g = th.th_boot_at(1_800_000_000)
    engine = open_database(str(tmp_path / "dbat.sqlite3"))
    g.accounts, g.changes = SqlAccounts(engine), SqlChanges(engine)
    yield g
    engine.dispose()
    th.th_shutdown(g)


def test_a_level_is_set_once_from_the_characters(world: GameWorld) -> None:
    g = world
    make_character(g, "Mortalone", AdminLevel.MORTAL)
    make_character(g, "Buildy", AdminLevel.BUILDER)
    make_character(g, "Godly", AdminLevel.GREATER_GOD)
    for name, characters in (("Plain", ("Mortalone",)), ("Mixed", ("Mortalone", "Godly", "Buildy")),
                             ("Nobody", ()), ("Gone", ("Nosuchone",))):  # fmt: skip
        make_account(nn(g.accounts), name, *characters)  # pyright: ignore[reportArgumentType]
    assert staff.fill_superuser_levels(g) == 4
    levels = {name: nn(g.accounts.find(name)).superuser_level for name in ("Plain", "Mixed", "Nobody", "Gone")}
    assert levels == {"Plain": AdminLevel.MORTAL, "Mixed": AdminLevel.GREATER_GOD, "Nobody": AdminLevel.MORTAL,
                      "Gone": AdminLevel.MORTAL}  # fmt: skip
    # set by staff since, it stays; and the game's own levels are as they were
    g.accounts.set_superuser_level(nn(g.accounts.find("Mixed")), AdminLevel.BUILDER)
    make_character(g, "Mortalone", AdminLevel.IMPLEMENTOR)
    assert staff.fill_superuser_levels(g) == 0
    assert nn(g.accounts.find("Mixed")).superuser_level == AdminLevel.BUILDER
    assert nn(g.accounts.find("Plain")).superuser_level == AdminLevel.MORTAL
    assert g.player_table[g.player_index("Godly")].admlevel == AdminLevel.GREATER_GOD


def test_the_zones_an_account_may_edit() -> None:
    zone = Zone(game_world_create(), number=zone_vnum(4), builders="Someone Buildy")

    def account(level: AdminLevel | None, *characters: str) -> Account:
        return Account("Test", slots=[*characters, *["Empty"] * (5 - len(characters))], superuser_level=level)

    assert staff.may_edit_zone(account(AdminLevel.GREATER_GOD), zone)
    assert staff.may_edit_zone(account(AdminLevel.BUILDER, "Other", "buildy"), zone)
    assert not staff.may_edit_zone(account(AdminLevel.BUILDER, "Other"), zone)
    assert not staff.may_edit_zone(account(AdminLevel.IMMORTAL, "Buildy"), zone)  # below a builder
    assert not staff.may_edit_zone(account(None, "Buildy"), zone)  # not set yet: a mortal
    with pytest.raises(Refused, match="Only staff"):
        staff.must_be_staff(account(AdminLevel.IMMORTAL))


def test_only_an_implementor_changes_a_level_and_it_is_recorded(world: GameWorld) -> None:
    g = world
    for name in ("Boss", "Helper", "Newbie"):
        make_account(nn(g.accounts), name)  # pyright: ignore[reportArgumentType]
    boss, helper = nn(g.accounts.find("Boss")), nn(g.accounts.find("Helper"))
    g.accounts.set_superuser_level(boss, AdminLevel.IMPLEMENTOR)
    g.accounts.set_superuser_level(helper, AdminLevel.GREATER_GOD)

    def refused(by: Account, name: str, level: int) -> str:
        with pytest.raises(Refused) as e:
            staff.set_level(g, by, name, level)
        return e.value.code

    assert refused(helper, "Newbie", 2) == "not_allowed"
    assert refused(boss, "Newbie", 7) == "bad_level"
    assert refused(boss, "Nosuch", 2) == "no_such_account"
    account, change = staff.set_level(g, boss, "newbie", 2)
    assert account.superuser_level == AdminLevel.BUILDER == nn(g.accounts.find("Newbie")).superuser_level
    assert change is not None and (change.account, change.kind, change.key, change.action) == (
        "Boss", "account", "Newbie", "change")  # fmt: skip
    assert json.loads(nn(change.before)) == {"superuser_level": None}
    assert json.loads(nn(change.after)) == {"superuser_level": 2}
    assert g.changes.history("account", "Newbie") == [change] == [nn(g.changes.find(change.id))]
    assert g.changes.history("room") == []


# ---- over the web port ----


def test_the_panel_knows_who_is_staff(admin_site: AdminSite) -> None:
    g = admin_site.served.g

    def client(c: httpx.Client) -> None:
        answer = c.get("/admin/me", headers=bearer_for(c, "Player"))
        assert (answer.status_code, answer.json()["error"]) == (403, "not_staff")
        assert c.get("/admin/me").status_code == 401
        me = c.get("/admin/me", headers=bearer_for(c, "Probe")).json()
        assert me["name"] == "Probe" and me["level"] == {"level": 2, "name": "1st C. Enforcer"}
        assert [z["number"] for z in me["zones"]] == [4]
        boss = bearer_for(c, "Boss")
        assert len(c.get("/admin/me", headers=boss).json()["zones"]) == len(g.zones)
        made = c.put("/admin/accounts/player/level", headers=boss, json={"level": 2})
        assert made.json() == {"name": "Player", "level": {"level": 2, "name": "1st C. Enforcer"}}
        answer = c.put("/admin/accounts/player/level", headers=bearer_for(c, "Probe"), json={"level": 0})
        assert (answer.status_code, answer.json()["error"]) == (403, "not_allowed")
        answer = c.put("/admin/accounts/nosuch/level", headers=boss, json={"level": 0})
        assert (answer.status_code, answer.json()["error"]) == (404, "no_such_account")

    admin_site.run(client)
    assert [c.key for c in g.changes.history("account")] == ["Player"]

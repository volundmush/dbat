"""The admin panel served on a web port, for its tests: the fixture world with accounts of each sort in a database of
its own (admin_site), and how to log in as one."""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx
import pytest
from serving import Served

from dbat.consts import AdminLevel
from dbat.database.accounts import SqlAccounts
from dbat.database.changes import SqlChanges
from dbat.database.engine import open_database
from dbat.net import rest, staff, web
from dbat.net.accounts import Account
from dbat.net.rest import RestApi
from dbat.net.web import WebServer
from dbat.net.web_port import GameSide, WebOptions
from dbat.structs import GameWorld, PlayerIndexEntry
from dbat.util.asserts import nn
from dbat.vnum import zone_vnum

__all__ = ["PASSWORD", "AdminSite", "admin_site_fixture", "bearer_for", "make_account", "make_character"]

PASSWORD = "Pa55$word1"


def make_character(g: GameWorld, name: str, level: AdminLevel) -> None:
    """One in the player index, of that admin level."""
    at = g.player_index(name)
    if at < 0:
        g.player_table.append(PlayerIndexEntry(name=name.lower(), id=90000 + len(g.player_table)))
        g.top_of_p_table = len(g.player_table) - 1
        at = g.top_of_p_table
    g.player_table[at].admlevel = level


def make_account(store: SqlAccounts, name: str, *characters: str) -> Account:
    made = nn(store.create(name, "x<AT>example.com", store.passwords.kept(PASSWORD)))
    made.slots[: len(characters)] = list(characters)
    store.save(made)
    return made


def bearer_for(c: httpx.Client, name: str) -> dict[str, str]:
    tokens: dict[str, Any] = c.post("/auth/login", json={"name": name, "password": PASSWORD}).json()
    return {"Authorization": f"Bearer {tokens['access_token']}"}


@dataclass(slots=True)
class AdminSite:
    """The served world with its accounts in a database, and the web port's address once it's listening."""

    served: Served
    server: WebServer
    accounts: SqlAccounts

    def run(self, client: Callable[[httpx.Client], None]) -> None:
        def wait_then_ask() -> None:
            for _ in range(100):
                if self.server.port:
                    break
                time.sleep(0.05)
            with httpx.Client(base_url=f"http://127.0.0.1:{self.server.port}{rest.API}", trust_env=False) as c:
                client(c)

        self.served.run(wait_then_ask)


@pytest.fixture(name="admin_site")
def admin_site_fixture(served: Served, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[AdminSite]:
    """Accounts: Probe (a Builder of zone 4, by its character Builder), Boss (an Implementor) and Player."""
    g = served.g
    engine = open_database(str(tmp_path / "dbat.sqlite3"))
    accounts = SqlAccounts(engine)
    g.accounts, g.changes = accounts, SqlChanges(engine)
    make_account(accounts, "Probe", "Builder")
    make_account(accounts, "Boss")
    make_account(accounts, "Player")
    make_character(g, "Builder", AdminLevel.BUILDER)
    nn(g.zone(zone_vnum(4))).builders = "Builder"
    staff.fill_superuser_levels(g)
    accounts.set_superuser_level(nn(accounts.find("Boss")), AdminLevel.IMPLEMENTOR)

    def api(game: GameSide) -> RestApi:
        return RestApi(game, clock=time.time)

    monkeypatch.setattr(web, "RestApi", api)
    server = WebServer(WebOptions(0))
    served.driver.web = server
    yield AdminSite(served, server, accounts)
    engine.dispose()

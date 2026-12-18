"""The REST API (net/rest.py, PORT_HISTORY.md §9.2 S5): the real driver and web port, with the accounts in a database,
and a client over real sockets."""

from __future__ import annotations

import secrets
import sqlite3
import threading
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx
import pytest
from serving import Served, TelnetClient

from dbat.consts import Ban
from dbat.database.accounts import SqlAccounts
from dbat.database.engine import open_database
from dbat.net import rest, web
from dbat.net.accounts import Account
from dbat.net.rest import ACCESS_TIME, ACCOUNT_GUESSES, GUESS_TIME, GUESSES, REFRESH_TIME, Attempts, RestApi
from dbat.net.web import WebServer
from dbat.net.web_port import GameSide, WebOptions
from dbat.structs import BanEntry

PASSWORD = "Pa55$word1"


@dataclass
class Site:
    """The served game with its API, whose clock the test moves"""

    served: Served
    database: Path
    late: float = 0.0  # how far on the API's clock is
    trusted: str | None = None  # its trusted_proxies

    def serve(self, client: Callable[[httpx.Client], None]) -> None:
        server = WebServer(WebOptions(0, trusted_proxies=self.trusted))
        self.served.driver.web = server

        def run() -> None:
            for _ in range(100):
                if server.port:
                    break
                time.sleep(0.05)
            with httpx.Client(base_url=f"http://127.0.0.1:{server.port}/api/v1", trust_env=False) as c:
                client(c)

        self.served.run(run)

    def rows(self, table: str) -> list[Any]:
        with sqlite3.connect(self.database) as db:
            return db.execute(f"select * from {table}").fetchall()


@pytest.fixture
def site(served: Served, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Site]:
    """With the account Probe: Builder in its first slot, one there isn't in its second"""
    accounts = SqlAccounts(open_database(str(tmp_path / "dbat.sqlite3")))
    made = accounts.create("Probe", "tester<AT>example.com", accounts.passwords.kept(PASSWORD))
    assert made is not None
    made.slots[:2] = ["Builder", "Nobody"]
    made.total, made.rpp, made.level = 4, 7, 0
    accounts.save(made)
    served.g.accounts = accounts
    it = Site(served, tmp_path / "dbat.sqlite3")

    def api(game: GameSide) -> RestApi:
        return RestApi(game, clock=lambda: time.time() + it.late)

    monkeypatch.setattr(web, "RestApi", api)
    yield it
    accounts.close()


def log_in(c: httpx.Client, name: str = "Probe", password: str = PASSWORD) -> httpx.Response:
    return c.post("/auth/login", json={"name": name, "password": password})


def bearer(tokens: dict[str, Any]) -> dict[str, str]:
    return {"Authorization": f"Bearer {tokens['access_token']}"}


def _refresh(c: httpx.Client, tokens: dict[str, Any]) -> httpx.Response:
    return c.post("/auth/refresh", json={"refresh_token": tokens["refresh_token"]})


def is_refused(answer: httpx.Response, status: int, error: str) -> None:
    assert (answer.status_code, answer.json()["error"]) == (status, error), answer.text


def test_registering_logging_in_and_the_characters(site: Site) -> None:
    def client(c: httpx.Client) -> None:
        new = {"name": "newone", "email": "new@example.com", "password": "Se$cret1"}
        made = c.post("/accounts", json=new)
        assert made.status_code == 201
        assert made.json() == {"name": "Newone", "email": "new@example.com", "slots": 3, "rpp": 0}
        is_refused(c.post("/accounts", json=new | {"name": "NEWONE"}), 409, "name_taken")
        is_refused(log_in(c, "newone", "se$cret1"), 401, "wrong_password")
        assert log_in(c, "newone", "Se$cret1").status_code == 200

        answer = log_in(c, "PROBE")
        assert answer.headers["cache-control"] == "no-store"
        tokens = answer.json()
        assert (tokens["token_type"], tokens["expires_in"]) == ("Bearer", ACCESS_TIME)
        me = c.get("/accounts/me", headers=bearer(tokens))
        assert me.json() == {"name": "Probe", "email": "tester@example.com", "slots": 4, "rpp": 7}
        slots = c.get("/accounts/me/characters", headers=bearer(tokens)).json()
        assert [s["slot"] for s in slots] == [1, 2, 3, 4]
        builder = slots[0]
        assert builder["name"] == "Builder" and builder["id"] > 0 and builder["level"] >= 1
        assert (builder["missing"], builder["locked_out"], builder["in_game"]) == (False, False, False)
        assert slots[1]["name"] == "Nobody" and slots[1]["missing"] and slots[1]["id"] is None
        assert slots[2]["name"] is None and not slots[2]["missing"]

    site.serve(client)
    # all of it answered in the game's sleep, without waking it
    assert "Waking up to process signal." in site.served.log() and "New connection" not in site.served.log()
    assert "se$cret1" not in site.served.log().lower() and PASSWORD not in site.served.log()


def test_an_account_made_over_rest_is_good_over_telnet(site: Site) -> None:
    def client(c: httpx.Client) -> None:
        telnet = TelnetClient(site.served.port)
        telnet.read(3, "Enter Username")  # (and so the game is awake)
        new = {"name": "Newone", "email": "new@example.com", "password": "Se$cret1"}
        assert c.post("/accounts", json=new).status_code == 201
        telnet.say("newone", 3, "Password")
        assert "Make your choice" in telnet.say("Se$cret1", 3, "Make your choice")
        telnet.close()
        player = TelnetClient(site.served.port)
        player.read(3, "Enter Username")
        for line in ("Probe", PASSWORD, "1", "", "1"):
            player.say(line, 0.6)
        tokens = log_in(c).json()
        assert c.get("/accounts/me/characters", headers=bearer(tokens)).json()[0]["in_game"]
        player.close()

    site.serve(client)


def test_what_is_refused(site: Site) -> None:
    good = {"name": "Newone", "email": "new@example.com", "password": "Secret1"}

    def client(c: httpx.Client) -> None:
        for change, error in (({"name": "Ab"}, "bad_name"), ({"name": "Abcdefghijk"}, "bad_name"),
                              ({"name": "New1a"}, "bad_name"), ({"name": "bcdf"}, "bad_name"),
                              ({"name": "index"}, "bad_name"), ({"email": "new@example"}, "bad_email"),
                              ({"email": "a\nb@example.com"}, "bad_email"), ({"password": ""}, "bad_password"),
                              ({"password": "two words"}, "bad_password"), ({"password": "*star"}, "bad_password"),
                              ({"password": "päss"}, "bad_password"), ({"password": "x" * 31}, "bad_password"),
                              ({"password": ["hush"]}, "malformed"), ({"name": "x" * 200}, "malformed")):  # fmt: skip
            answer = c.post("/accounts", json=good | change)
            is_refused(answer, 422, error)
            assert "hush" not in answer.text
        assert c.post("/accounts", content=b"x" * 20_000).status_code == 413
        is_refused(c.get("/accounts/me"), 401, "unauthorized")
        is_refused(c.get("/accounts/me", headers={"Authorization": "Bearer nonsense"}), 401, "unauthorized")
        assert c.get("/accounts/me").headers["www-authenticate"] == "Bearer"
        assert not site.served.g.accounts.exists("Newone")

    site.serve(client)


def test_tokens_end(site: Site) -> None:
    accounts = site.served.g.accounts

    def client(c: httpx.Client) -> None:
        first = log_in(c).json()
        kept = site.rows("refresh_tokens")
        assert len(kept) == 1 and first["refresh_token"] not in kept[0]
        second = _refresh(c, first).json()
        is_refused(_refresh(c, first), 401, "unauthorized")  # good for one exchange
        assert c.get("/accounts/me", headers=bearer(second)).status_code == 200

        site.late = ACCESS_TIME + 1
        is_refused(c.get("/accounts/me", headers=bearer(second)), 401, "unauthorized")
        third = _refresh(c, second).json()
        assert c.get("/accounts/me", headers=bearer(third)).status_code == 200
        site.late += REFRESH_TIME + 1
        is_refused(_refresh(c, third), 401, "unauthorized")

        out = log_in(c).json()
        ended = c.post("/auth/logout", json={"refresh_token": out["refresh_token"]})
        assert ended.status_code == 204 and not ended.content
        is_refused(_refresh(c, out), 401, "unauthorized")

        # a new password ends them both
        last = log_in(c).json()
        probe = accounts.find("Probe")
        assert probe is not None
        accounts.set_password(probe, accounts.passwords.kept("Another1"))
        is_refused(c.get("/accounts/me", headers=bearer(last)), 401, "unauthorized")
        is_refused(_refresh(c, last), 401, "unauthorized")

    site.serve(client)


def test_a_token_is_not_the_next_accounts_of_that_name(site: Site) -> None:
    def client(c: httpx.Client) -> None:
        old = log_in(c).json()
        accounts = site.served.g.accounts
        accounts.delete("Probe")
        accounts.create("Probe", "other<AT>example.com", accounts.passwords.kept(PASSWORD))
        is_refused(c.get("/accounts/me", headers=bearer(old)), 401, "unauthorized")
        is_refused(_refresh(c, old), 401, "unauthorized")

    site.serve(client)


def test_guessing_is_limited(site: Site) -> None:
    def client(c: httpx.Client) -> None:
        unknown, wrong = log_in(c, "Whoever", "guess"), log_in(c, "Probe", "guess")
        assert (unknown.status_code, unknown.content) == (wrong.status_code, wrong.content)
        assert log_in(c).status_code == 200  # a right one doesn't count
        for _ in range(GUESSES - 2):
            is_refused(log_in(c, "Probe", "guess"), 401, "wrong_password")
        refused = log_in(c)
        is_refused(refused, 429, "too_many_attempts")
        assert 0 < int(refused.headers["retry-after"]) <= GUESS_TIME
        site.late = GUESS_TIME + 1
        assert log_in(c).status_code == 200

    site.serve(client)
    log = site.served.log()
    assert "Probe BAD PASSWORD from [127.0.0.1]" in log and "Whoever" not in log


def test_an_accounts_guesses_are_counted_apart_from_an_addresss(site: Site, monkeypatch: pytest.MonkeyPatch) -> None:
    """So that nobody can keep a player out with a few wrong passwords, nor many addresses go on guessing."""

    def somewhere_else(address: str) -> str:
        return secrets.token_hex(4)

    monkeypatch.setattr(rest, "_network", somewhere_else)

    def client(c: httpx.Client) -> None:
        assert ACCOUNT_GUESSES > 2 * GUESSES
        for n in range(ACCOUNT_GUESSES - 1):
            is_refused(log_in(c, "Probe", "guess"), 401, "wrong_password")
            if n == 2 * GUESSES:
                assert log_in(c).status_code == 200
        is_refused(log_in(c, "PROBE", "guess"), 401, "wrong_password")
        is_refused(log_in(c), 429, "too_many_attempts")

    site.serve(client)


def test_the_greeting(site: Site) -> None:
    def client(c: httpx.Client) -> None:
        shown = c.get("/greeting").json()
        assert "Welcome to Dragonball Advent Truth" in shown["text"] and "\r" not in shown["text"]
        assert shown["text"].endswith("@CEnter Username:@n\n")
        assert shown["address"] == "127.0.0.1"  # it trusts no one to say otherwise
        ban = BanEntry()
        ban.site, ban.type = "127.0.0.1", Ban.ALL
        site.served.g.ban_list.append(ban)
        is_refused(c.get("/greeting"), 403, "banned")
        is_refused(c.get("/accounts/available?name=Newone"), 403, "banned")

    site.serve(client)


def test_whether_a_name_is_free(site: Site) -> None:
    def ask(c: httpx.Client, name: str) -> httpx.Response:
        return c.get("/accounts/available", params={"name": name})

    def client(c: httpx.Client) -> None:
        assert ask(c, "newone").json() == {"available": True}
        assert ask(c, "pROBE").json() == {"available": False}
        for name in ("", "ab", "two words", "index", "x1x1"):
            is_refused(ask(c, name), 422, "bad_name")
        site.served.g.circle_restrict = 101
        is_refused(ask(c, "Newone"), 403, "locked")
        assert ask(c, "Probe").json() == {"available": False}  # (staff may log in still)
        asked = [ask(c, "Newone") for _ in range(rest.NAMES)]
        is_refused(asked[-1], 429, "too_many_attempts")

    site.serve(client)


def test_many_guesses_at_once_are_counted_too(site: Site) -> None:
    def client(c: httpx.Client) -> None:
        got: list[int] = []
        threads = [threading.Thread(target=lambda: got.append(log_in(c, "Probe", "guess").status_code))
                   for _ in range(GUESSES * 2)]  # fmt: skip
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        assert sorted(got) == [401] * GUESSES + [429] * GUESSES

    site.serve(client)


def test_attempts() -> None:
    a = Attempts(2)
    a.begin(("here", "me"), 0)
    a.begin(("there", "me"), 10)
    with pytest.raises(Exception) as refused:  # (by the account, wherever it's from)
        a.begin(("elsewhere", "me"), 20)
    assert getattr(refused.value, "seconds", None) == GUESS_TIME - 20
    a.begin(("elsewhere", "you"), 20)  # (the refused one didn't count)
    a.forget(("there", "me"), 10)
    a.begin(("there", "me"), 30)
    a.begin(("there",), GUESS_TIME * 3)
    assert list(getattr(a, "_made")) == ["there"]  # noqa: B009 (the rest are forgotten)


def test_bans_and_the_wizlock(site: Site) -> None:
    g = site.served.g
    ban = BanEntry()
    ban.site, ban.type = "127.0.0.1", Ban.ALL
    new = {"name": "Newone", "email": "new@example.com", "password": "Secret1"}

    def client(c: httpx.Client) -> None:
        tokens = log_in(c).json()
        for shut, undo, error in ((lambda: g.ban_list.append(ban), lambda: g.ban_list.remove(ban), "banned"),
                                  (lambda: setattr(g, "circle_restrict", 101),
                                   lambda: setattr(g, "circle_restrict", 0), "locked")):  # fmt: skip
            shut()
            is_refused(c.post("/accounts", json=new), 403, error)
            is_refused(log_in(c), 403, error)
            is_refused(log_in(c, "Probe", "guess"), 401, "wrong_password")  # it tells no one the password was right
            is_refused(c.get("/accounts/me", headers=bearer(tokens)), 403, error)
            is_refused(_refresh(c, tokens), 403, error)
            undo()
        assert _refresh(c, tokens).status_code == 200  # none of that used it up
        g.circle_restrict = 101
        probe = g.accounts.find("Probe")
        assert probe is not None
        probe.level = 1
        g.accounts.save(probe)
        assert log_in(c).status_code == 200  # staff

    site.serve(client)


def test_registrations_are_limited(site: Site) -> None:
    def client(c: httpx.Client) -> None:
        for n in range(rest.REGISTRATIONS + 1):
            new = {"name": "Newa" + "abcdefghijkl"[n], "email": "n@example.com", "password": "Secret1"}
            assert c.post("/accounts", json=new).status_code == (201 if n < rest.REGISTRATIONS else 429)

    site.serve(client)


def test_the_description(site: Site) -> None:
    def client(c: httpx.Client) -> None:
        api = c.get("/openapi.json").json()
        assert {p for p in api["paths"] if p.startswith("/api") and not p.startswith("/api/v1/admin/")} == {
            f"/api/v1{p}"
            for p in ("/greeting", "/accounts", "/accounts/available", "/accounts/me",
                      "/accounts/me/characters", "/sessions", "/auth/login",
                      "/auth/refresh", "/auth/logout")
        }  # fmt: skip
        assert "HTTPBearer" in api["components"]["securitySchemes"]
        assert "/api/v1/admin/me" in api["paths"]  # (the admin panel's: test_admin_*.py)

    site.serve(client)


def test_a_question_that_fails_and_a_game_that_is_going(site: Site, monkeypatch: pytest.MonkeyPatch) -> None:
    def client(c: httpx.Client) -> None:
        tokens = log_in(c).json()

        def broken(name: str) -> Account | None:
            raise ValueError("broken")

        with monkeypatch.context() as m:
            m.setattr(SqlAccounts, "find", lambda self, name: broken(name))  # pyright: ignore
            assert c.get("/accounts/me", headers=bearer(tokens)).status_code == 500
        assert c.get("/accounts/me", headers=bearer(tokens)).status_code == 200  # the game goes on
        site.served.driver._turning_away = "The game is restarting."  # pyright: ignore[reportPrivateUsage]
        is_refused(c.get("/accounts/me", headers=bearer(tokens)), 503, "closed")
        site.served.driver._turning_away = ""  # pyright: ignore[reportPrivateUsage]

    site.serve(client)

"""Play tickets (net/tickets.py, PORT_HISTORY.md §6.3): given over REST, and used in a dbat.v1 client's hello."""

from __future__ import annotations

import os
import pty
import re
import select
import subprocess
import sys
import time
from typing import Any

import httpx
import pytest
from serving import TelnetClient
from test_rest import PASSWORD, Site, bearer, is_refused, log_in, site

from dbat.consts import Ban, PlayerFlag
from dbat.entities import Character
from dbat.entities.flags import set_flag
from dbat.harness.web_client import WebClient
from dbat.net import account_service, login
from dbat.net import protocol as p
from dbat.net.session import GameSession
from dbat.net.tickets import TICKET_TIME, PlayTickets
from dbat.net.web import WebServer
from dbat.structs import BanEntry

__all__ = ["site"]


def _port(c: httpx.Client) -> int:
    assert c.base_url.port is not None
    return c.base_url.port


def _builder(c: httpx.Client, tokens: dict[str, Any]) -> int:
    return c.get("/accounts/me/characters", headers=bearer(tokens)).json()[0]["id"]


def _ticket(c: httpx.Client, tokens: dict[str, Any], character: int | None) -> str:
    answer = c.post("/sessions", json={"character": character}, headers=bearer(tokens))
    assert answer.status_code == 201, answer.text
    assert answer.headers["cache-control"] == "no-store" and answer.json()["expires_in"] == TICKET_TIME
    return answer.json()["ticket"]


def _had(client: WebClient) -> str:
    return "".join(m.text for m in client.had if isinstance(m, p.Text))


def _refused(client: WebClient, why: str) -> None:
    bye = client.bye()
    assert bye.d.reason == "refused" and why in (bye.text or ""), bye
    assert not any(isinstance(m, p.Welcome | p.Text) for m in client.had)


def test_a_ticket_is_good_once_and_not_for_long() -> None:
    tickets = PlayTickets()
    token = tickets.give("Probe", "kept", 7, 100)
    assert tickets.use("another", 100) is None
    found = tickets.use(token, 100 + TICKET_TIME - 1)
    assert found is not None and (found.account, found.character) == ("Probe", 7)
    assert tickets.use(token, 100) is None
    assert tickets.use(tickets.give("Probe", "kept", None, 100), 100 + TICKET_TIME) is None


def test_straight_into_the_game(site: Site) -> None:
    def client(c: httpx.Client) -> None:
        tokens = log_in(c).json()
        ticket = _ticket(c, tokens, _builder(c, tokens))
        player = WebClient(_port(c), ticket=ticket)
        player.say("say by ticket", "by ticket")
        assert [type(m) for m in player.had[:2]] == [p.Welcome, p.Display]
        said = _had(player)
        assert "Enter Username" not in said and "Make your choice" not in said and "User Menu" not in said
        assert c.get("/accounts/me/characters", headers=bearer(tokens)).json()[0]["in_game"]
        _refused(WebClient(_port(c), ticket=ticket), "has been used")
        player.say("say still here", "still here")

    site.serve(client)
    assert "Play ticket from [127.0.0.1] refused" in site.served.log()


def test_to_the_accounts_menu(site: Site) -> None:
    def client(c: httpx.Client) -> None:
        player = WebClient(_port(c), ticket=_ticket(c, log_in(c).json(), None))
        assert "Enter Username" not in player.text("Make your choice")
        player.put(p.Command(d=p.CommandData(line="Q")))
        assert player.bye().d.reason == "quit"

    site.serve(client)


def test_a_character_in_the_game_is_taken_over(site: Site) -> None:
    def client(c: httpx.Client) -> None:
        telnet = TelnetClient(site.served.port)
        telnet.read(3, "Enter Username")
        for line in ("Probe", PASSWORD, "1", "", "1"):
            telnet.say(line, 0.6)
        tokens = log_in(c).json()
        body = site.served.g.characters.find(_builder(c, tokens))
        assert body is not None
        player = WebClient(_port(c), ticket=_ticket(c, tokens, body.id))
        player.text("You take over your own body")
        assert "usurped" in telnet.read(3, "knows its password")
        telnet.close()
        player.say("say mine", "mine")
        assert site.served.g.characters.find(body.id) is body
        # and one left with no connection
        player.ws.close()
        time.sleep(0.5)
        again = WebClient(_port(c), ticket=_ticket(c, tokens, body.id))
        again.text("Reconnecting")
        assert site.served.g.characters.find(body.id) is body

    site.serve(client)


def test_what_gets_no_ticket(site: Site, monkeypatch: pytest.MonkeyPatch) -> None:
    def client(c: httpx.Client) -> None:
        tokens = log_in(c).json()
        builder = _builder(c, tokens)
        is_refused(c.post("/sessions", json={"character": builder}), 401, "unauthorized")
        is_refused(c.post("/sessions", json={}, headers=bearer(tokens)), 422, "malformed")
        c.post("/accounts", json={"name": "Newone", "email": "new@example.com", "password": "Secret1"})
        other = log_in(c, "Newone", "Secret1").json()
        for who, character in ((other, builder), (tokens, 999_999)):
            answer = c.post("/sessions", json={"character": character}, headers=bearer(who))
            is_refused(answer, 404, "no_such_character")
        late = _ticket(c, tokens, builder)
        monkeypatch.setattr(account_service, "locked_out", lambda name, g: name == "Builder")  # pyright: ignore
        answer = c.post("/sessions", json={"character": builder}, headers=bearer(tokens))
        is_refused(answer, 403, "locked_out")
        _refused(WebClient(_port(c), ticket=late), "locked out")  # locked out since it was given

    site.serve(client)


def test_what_ends_a_ticket(site: Site, monkeypatch: pytest.MonkeyPatch) -> None:
    g = site.served.g
    load_player = login.load_player

    def not_cleared(name: str, ch: Character) -> int:  # (an implementor is, for any site)
        found = load_player(name, ch)
        set_flag(ch, PlayerFlag.SITEOK, False)
        return found

    monkeypatch.setattr(login, "load_player", not_cleared)

    def client(c: httpx.Client) -> None:
        tokens = log_in(c).json()
        builder = _builder(c, tokens)
        port = _port(c)
        _refused(WebClient(port, ticket="nonsense"), "has expired")

        ticket = _ticket(c, tokens, builder)
        g.pinned_time += TICKET_TIME
        _refused(WebClient(port, ticket=ticket), "has expired")

        ban = BanEntry()
        ban.site, ban.type = "127.0.0.1", Ban.SELECT
        ticket = _ticket(c, tokens, builder)
        g.ban_list.append(ban)
        _refused(WebClient(port, ticket=ticket), "not been cleared")
        g.ban_list.remove(ban)

        ticket = _ticket(c, tokens, builder)
        g.circle_restrict = 100
        _refused(WebClient(port, ticket=ticket), "temporarily restricted")
        g.circle_restrict = 0

        ticket = _ticket(c, tokens, builder)
        probe = g.accounts.find("Probe")
        assert probe is not None
        g.accounts.set_password(probe, g.accounts.passwords.kept("Another1"))
        _refused(WebClient(port, ticket=ticket), "has expired")
        assert g.characters.find(builder) is None
        # none of them left anything behind: the menus are as they were
        assert "Enter Username" in TelnetClient(site.served.port).read(3, "Enter Username")

    site.serve(client)


def test_the_accounts_other_sessions_close_without_undoing_it(site: Site, monkeypatch: pytest.MonkeyPatch) -> None:
    """One that closes after the ticket's has come in saves the account as it is by then"""
    g = site.served.g
    enter_game = login._enter_game  # pyright: ignore[reportPrivateUsage]

    def rewarded(d: GameSession) -> None:
        enter_game(d)
        d.account.rpp += 5  # (as for a record number of players)
        d.save_account()
        for k in g.each_connection():
            if k is not d:
                k.save_account()  # (as a character does, when its session closes)

    monkeypatch.setattr(login, "_enter_game", rewarded)

    def client(c: httpx.Client) -> None:
        other = WebClient(_port(c))
        other.text("Enter Username")
        other.say("Probe")
        other.say(PASSWORD, "Make your choice")
        tokens = log_in(c).json()
        before = c.get("/accounts/me", headers=bearer(tokens)).json()["rpp"]
        player = WebClient(_port(c), ticket=_ticket(c, tokens, _builder(c, tokens)))
        other.bye()
        player.say("say alone", "alone")
        assert [d.account.user for d in g.each_connection()] == ["Probe"]
        assert c.get("/accounts/me", headers=bearer(tokens)).json()["rpp"] >= before + 5

    site.serve(client)


def _cut_off(site: Site) -> None:
    """The WebSockets there lost, with no bye"""
    driver = site.served.driver
    web, events = driver.web, driver._events  # pyright: ignore[reportPrivateUsage]
    assert isinstance(web, WebServer) and events is not None
    for client in list(web._clients):  # pyright: ignore[reportPrivateUsage]
        events.call_soon_threadsafe(client.cancel)


def test_the_terminal_client_with_a_user(site: Site) -> None:
    """harness/play.py --user: the password isn't shown, and the character chosen is in the game, and
    still there after a lost connection"""
    mine, theirs = pty.openpty()
    shown: list[str] = []

    def client(c: httpx.Client) -> None:
        command = [sys.executable, "-m", "dbat.harness.play", "--user", "Probe", f"ws://127.0.0.1:{_port(c)}/play"]
        player = subprocess.Popen(
            command, stdin=theirs, stdout=theirs, stderr=theirs, start_new_session=True
        )  # (getpass asks on this terminal, as it has none of its own)

        def read(until: str) -> None:
            end, got = time.monotonic() + 10, ""
            while until not in got and time.monotonic() < end:
                if select.select([mine], [], [], 0.1)[0]:
                    got += os.read(mine, 65536).decode()
            shown.append(got)
            assert until in got, got

        for until, line in (("Password: ", PASSWORD), ("Play which", "1"), ("TNL: ", "say from a terminal")):
            read(until)
            time.sleep(0.3)
            os.write(mine, line.encode() + b"\n")
        read("You say, '")
        _cut_off(site)
        read("Trying to take the session up again")
        read("TNL: ")
        os.write(mine, b"say back again\n")
        read("You say, '")
        player.terminate()
        player.wait(10)

    site.serve(client)
    os.close(mine)
    os.close(theirs)
    everything = "".join(shown)
    assert PASSWORD not in everything and "User Menu" not in everything
    assert re.search(r"1\) Builder, level \d+", everything)

"""Taking a session up again (net/resume.py, PORT_HISTORY.md §6.4): over real sockets, with the accounts in a database.
A server that restarts or dies is harness/live.py's."""

from __future__ import annotations

import time

import httpx
import pytest
from serving import TelnetClient
from test_rest import PASSWORD, Site, bearer, log_in, site

from dbat.consts import Ban, ConnectionState
from dbat.entities import Character
from dbat.entities.extract import finish_extractions
from dbat.harness.web_client import WebClient
from dbat.net import protocol as p
from dbat.net import resume
from dbat.storage.players import save_player
from dbat.structs import BanEntry
from dbat.systems.rent import autosave, rent_out
from dbat.vnum import room_vnum

__all__ = ["site"]


def _port(c: httpx.Client) -> int:
    assert c.base_url.port is not None
    return c.base_url.port


def _player(c: httpx.Client, playing: bool = True) -> WebClient:
    """One in by a ticket: as Builder, or at the account's menu"""
    tokens = log_in(c).json()
    slots = c.get("/accounts/me/characters", headers=bearer(tokens)).json()
    body = {"character": slots[0]["id"] if playing else None}
    ticket = c.post("/sessions", json=body, headers=bearer(tokens)).json()["ticket"]
    player = WebClient(_port(c), ticket=ticket)
    if playing:
        player.say("say hello there", "hello there")
    else:
        player.text("Make your choice")
    return player


def _had(client: WebClient) -> str:
    return "".join(m.text for m in client.had if isinstance(m, p.Text))


def _refused(client: WebClient, why: str) -> None:
    bye = client.bye()
    assert bye.d.reason == "refused" and why in (bye.text or ""), bye


def _builder(site: Site) -> Character:
    (found,) = [ch for ch in site.served.g.each_character() if ch.display_name() == "Builder"]
    return found


def _lose(player: WebClient) -> str:
    """The client gone without a word: its token"""
    token = player.token()
    player.ws.close()
    time.sleep(0.4)
    return token


def test_a_lost_connection(site: Site) -> None:
    def client(c: httpx.Client) -> None:
        body = None
        token = _lose(_player(c))
        for _ in range(2):  # and again, with the new token
            body = body or _builder(site)
            assert body.desc is None
            player = WebClient(_port(c), resume=token)
            player.say("say back again", "back again")
            assert "User Menu" not in _had(player) and "Enter Username" not in _had(player)
            assert _builder(site) is body  # the same body, which never left
            _refused(WebClient(_port(c), resume=token), "can't be taken up again")
            token = _lose(player)
        assert len(site.rows("resume_tokens")) == 1

    site.serve(client)
    assert "Resume token from [127.0.0.1] refused" in site.served.log()


def test_the_server_hasnt_noticed(site: Site) -> None:
    def client(c: httpx.Client) -> None:
        player = _player(c)
        again = WebClient(_port(c), resume=player.token())
        assert not player.bye().d.resume
        again.say("say only one", "only one")
        assert "usurped" not in _had(player) and len(list(site.served.g.each_connection())) == 1

    site.serve(client)


def test_the_body_has_left_the_game(site: Site) -> None:
    """As after a restart: the character is loaded, where an autosave found it, with what it had"""
    g = site.served.g
    there = next(vnum for vnum in g.rooms.vnums() if vnum > room_vnum(300))
    proto = g.obj_proto(next(iter(g.object_prototypes.vnums())))
    assert proto is not None

    def client(c: httpx.Client) -> None:
        player = _player(c)
        body = _builder(site)
        body.inventory.add(proto.spawn())
        carried = [obj.item_number for obj in body.inventory]
        player.say(f"goto {there}")
        assert body.location.vnum == there
        g.mins_since_crashsave = 10**6
        autosave(g)
        token = _lose(player)
        rent_out(body, 0)
        save_player(body)
        body.extract()
        finish_extractions(g)  # (the game is asleep, with no one connected)
        player = WebClient(_port(c), resume=token)
        player.say("say back again", "back again")
        back = _builder(site)
        assert back is not body and back.location.vnum == there
        assert [obj.item_number for obj in back.inventory] == carried
        said = _had(player)
        assert "Welcome" not in said and "lost" not in said and "un-renting" not in said

    site.serve(client)


def test_at_the_accounts_menu(site: Site) -> None:
    def client(c: httpx.Client) -> None:
        player = WebClient(_port(c), resume=_lose(_player(c, playing=False)))
        assert "Probe" in player.text("Make your choice")
        player.put(p.Command(d=p.CommandData(line="Q")))
        token = player.token()
        assert not player.bye().d.resume
        _refused(WebClient(_port(c), resume=token), "can't be taken up again")  # it left

    site.serve(client)


def test_what_was_being_edited_is_lost(site: Site) -> None:
    def client(c: httpx.Client) -> None:
        player = _player(c)
        player.say("cedit", "Enter your choice")
        player = WebClient(_port(c), resume=_lose(player))
        player.text("Whatever you were editing has been lost.")
        player.say("say back again", "back again")
        _lose(player)

    site.serve(client)


def test_what_ends_a_token(site: Site, monkeypatch: pytest.MonkeyPatch) -> None:
    g = site.served.g

    def client(c: httpx.Client) -> None:
        port = _port(c)
        _refused(WebClient(port, resume="nonsense"), "can't be taken up again")

        token = _lose(_player(c))  # time
        g.pinned_time += resume.RESUME_TIME
        _refused(WebClient(port, resume=token), "can't be taken up again")

        token = _lose(_player(c))  # a new password
        probe = g.accounts.find("Probe")
        assert probe is not None
        g.accounts.set_password(probe, g.accounts.passwords.kept(PASSWORD))
        _refused(WebClient(port, resume=token), "can't be taken up again")

        token = _lose(_player(c))  # another login, over telnet
        telnet = TelnetClient(site.served.port)
        telnet.read(3, "Enter Username")
        for line in ("Probe", PASSWORD):
            telnet.say(line, 0.6)
        telnet.close()
        _refused(WebClient(port, resume=token), "can't be taken up again")

        player = _player(c)  # staff
        d = _builder(site).desc
        assert d is not None
        d.state = ConnectionState.DISCONNECT
        assert not player.bye().d.resume
        _refused(WebClient(port, resume=player.token()), "can't be taken up again")

        ban = BanEntry()
        ban.site, ban.type = "127.0.0.1", Ban.ALL
        token = _lose(_player(c))
        g.ban_list.append(ban)
        _refused(WebClient(port, resume=token), "")
        g.ban_list.remove(ban)

        token = _lose(_player(c))
        g.circle_restrict = 100
        _refused(WebClient(port, resume=token), "temporarily restricted")
        g.circle_restrict = 0
        assert site.rows("resume_tokens") == []

    site.serve(client)


@pytest.mark.parametrize("staying_down", [False, True])
def test_the_server_goes(site: Site, staying_down: bool) -> None:
    g = site.served.g
    players: list[WebClient] = []

    def client(c: httpx.Client) -> None:
        g.staying_down = staying_down
        players.append(_player(c))

    site.serve(client)
    bye = players[0].bye()
    assert bye.d.reason == "shutdown" and bye.d.resume is not staying_down
    rows = site.rows("resume_tokens")
    if staying_down:
        assert rows == []
        return
    assert rows[0][-1] is None  # no end to it until the server is back
    resume.start_resume_clock(g)
    assert site.rows("resume_tokens")[0][-1] == g.now() + resume.RESUME_TIME


def test_a_client_without_a_ticket_has_no_token(site: Site) -> None:
    def client(c: httpx.Client) -> None:
        player = WebClient(_port(c))
        player.text("Enter Username")
        welcome = player.had[0]
        assert isinstance(welcome, p.Welcome) and welcome.d.resume is None
        assert site.rows("resume_tokens") == []

    site.serve(client)
